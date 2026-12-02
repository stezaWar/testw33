import asyncio
import random
import re
from playwright.async_api import async_playwright
from fake_useragent import UserAgent
from sqlalchemy import select

from database import AsyncSessionLocal, ConditionerModel, PriceOffer, init_db
from normalizer import parse_specs

ua = UserAgent()


class ConditionerScraper:
    async def _extract_smart(self, page, shop_name: str, domain: str) -> list[dict]:
        items = await page.evaluate("""(domain) => {
            const results = [];
            const seenUrls = new Set();
            const links = document.querySelectorAll('a[href]');
            
            for (const link of links) {
                const title = link.innerText.trim();
                if (title.length < 15 || !/(кондиционер|сплит|gree|lg|samsung|midea|haier|tcl|bosch|beko)/i.test(title)) {
                    continue;
                }
                
                let card = link.parentElement;
                let priceText = "";
                for (let i = 0; i < 6 && card; i++) {
                    const text = card.innerText || "";
                    const priceMatch = text.match(/(\\d[\\d\\s]{4,8})\\s*(?:₸|тг)/i);
                    if (priceMatch) {
                        priceText = priceMatch[1];
                        break;
                    }
                    card = card.parentElement;
                }

                if (!priceText) continue;
                const price = parseInt(priceText.replace(/\\D/g, ''), 10);
                if (!price || price < 50000 || price > 3000000) continue;

                let href = link.getAttribute('href');
                if (href.startsWith('/')) href = domain + href;
                if (seenUrls.has(href)) continue;
                seenUrls.add(href);

                results.push({ title: title.split('\\n')[0], price, url: href });
            }
            return results;
        }""", domain)

        for item in items:
            item["shop"] = shop_name
        return items

    async def scrape_all(self) -> int:
        shops = [
            {
                "name": "Белый Ветер (shop.kz)",
                "url": "https://shop.kz/konditsionery/filter/almaty-is-v_nalichii-or-ojidaem/apply/",
                "domain": "https://shop.kz"
            },
            {
                "name": "Alser.kz",
                "url": "https://alser.kz/c/kondicionery",
                "domain": "https://alser.kz"
            },
            {
                "name": "Мечта (mechta.kz)",
                "url": "https://www.mechta.kz/section/kondicionery/",
                "domain": "https://www.mechta.kz"
            }
        ]

        all_collected = []

        async with async_playwright() as p:
            browser = await p.chromium.launch(
                headless=True,
                args=["--disable-blink-features=AutomationControlled", "--no-sandbox"]
            )
            context = await browser.new_context(
                user_agent=ua.random,
                viewport={"width": 1366, "height": 900},
                locale="ru-RU",
                timezone_id="Asia/Almaty"
            )
            page = await context.new_page()

            for shop in shops:
                print(f"[{shop['name']}] Открываю {shop['url']}...")
                try:
                    await page.goto(shop["url"], wait_until="networkidle", timeout=40000)
                    await asyncio.sleep(3)

                    for _ in range(4):
                        await page.mouse.wheel(0, 700)
                        await asyncio.sleep(0.8)

                    found = await self._extract_smart(page, shop["name"], shop["domain"])
                    print(f"[{shop['name']}] Найдено товаров: {len(found)}")
                    all_collected.extend(found)
                except Exception as e:
                    print(f"[{shop['name']}] Ошибка загрузки: {e}")

            await browser.close()

        if all_collected:
            await self._save_to_db(all_collected)
        return len(all_collected)

    async def _save_to_db(self, items: list[dict]):
        async with AsyncSessionLocal() as session:
            for item in items:
                specs = parse_specs(item["title"])

                stmt = select(ConditionerModel).where(ConditionerModel.sku == specs["sku"])
                model = (await session.execute(stmt)).scalar_one_or_none()

                if not model:
                    model = ConditionerModel(
                        sku=specs["sku"],
                        brand=specs["brand"],
                        full_name=item["title"],
                        btu=specs["btu"],
                        area_sqm=specs["area_sqm"],
                        is_inverter=specs["is_inverter"]
                    )
                    session.add(model)
                    await session.flush()

                offer_stmt = select(PriceOffer).where(PriceOffer.url == item["url"])
                offer = (await session.execute(offer_stmt)).scalar_one_or_none()

                if offer:
                    offer.price = item["price"]
                    offer.in_stock = True
                else:
                    session.add(PriceOffer(
                        model_id=model.id,
                        shop_name=item["shop"],
                        price=item["price"],
                        url=item["url"]
                    ))

            await session.commit()


def _run_in_proactor_loop() -> int:
    if hasattr(asyncio, "WindowsProactorEventLoopPolicy"):
        asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy())
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    try:
        loop.run_until_complete(init_db())
        scraper = ConditionerScraper()
        return loop.run_until_complete(scraper.scrape_all())
    finally:
        loop.close()


async def run_all_scrapers() -> int:
    return await asyncio.to_thread(_run_in_proactor_loop)


if __name__ == "__main__":
    count = _run_in_proactor_loop()
    print(f"Всего сохранено кондиционеров: {count}")