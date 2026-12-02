from typing import AsyncGenerator
from fastapi import FastAPI, Depends, Query, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from sqlalchemy import select, func, asc, desc
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from database import AsyncSessionLocal, ConditionerModel, PriceOffer, init_db
from schemas import ConditionerCatalogItem, ConditionerDetailOut, OfferOut
from scraper import run_all_scrapers

app = FastAPI(title="ClimaRadar API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    async with AsyncSessionLocal() as session:
        yield session


@app.on_event("startup")
async def on_startup():
    await init_db()


@app.get("/")
async def serve_frontend():
    return FileResponse("index.html")


@app.post("/api/scrape")
async def trigger_scraping():
    """Запускает парсер и наполняет базу свежими ценами."""
    count = await run_all_scrapers()
    return {"status": "ok", "parsed_count": count}


@app.get("/api/conditioners", response_model=list[ConditionerCatalogItem])
async def get_conditioners(
    min_area: int | None = Query(None, ge=10),
    max_area: int | None = Query(None, le=200),
    brand: str | None = Query(None),
    is_inverter: bool | None = Query(None),
    max_price: int | None = Query(None, gt=0),
    sort_by: str = Query("price_asc", pattern="^(price_asc|price_desc)$"),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: AsyncSession = Depends(get_db)
):
    min_price_subq = (
        select(
            PriceOffer.model_id,
            func.min(PriceOffer.price).label("min_price"),
            func.count(PriceOffer.id).label("offers_count")
        )
        .where(PriceOffer.in_stock == True)
        .group_by(PriceOffer.model_id)
        .subquery()
    )

    stmt = (
        select(
            ConditionerModel,
            min_price_subq.c.min_price,
            min_price_subq.c.offers_count
        )
        .join(min_price_subq, ConditionerModel.id == min_price_subq.c.model_id)
    )

    if min_area is not None:
        stmt = stmt.where(ConditionerModel.area_sqm >= min_area)
    if max_area is not None:
        stmt = stmt.where(ConditionerModel.area_sqm <= max_area)
    if brand:
        stmt = stmt.where(func.lower(ConditionerModel.brand) == brand.lower().strip())
    if is_inverter is not None:
        stmt = stmt.where(ConditionerModel.is_inverter == is_inverter)
    if max_price is not None:
        stmt = stmt.where(min_price_subq.c.min_price <= max_price)

    stmt = stmt.order_by(asc(min_price_subq.c.min_price) if sort_by == "price_asc" else desc(min_price_subq.c.min_price))
    stmt = stmt.limit(limit).offset(offset)

    rows = (await db.execute(stmt)).all()
    response_items = []

    for model, min_price, offers_count in rows:
        best_shop_stmt = (
            select(PriceOffer.shop_name)
            .where(PriceOffer.model_id == model.id, PriceOffer.price == min_price, PriceOffer.in_stock == True)
            .limit(1)
        )
        best_shop = (await db.execute(best_shop_stmt)).scalar_one_or_none() or "Магазин"

        response_items.append(
            ConditionerCatalogItem(
                id=model.id,
                sku=model.sku,
                brand=model.brand,
                full_name=model.full_name,
                btu=model.btu,
                area_sqm=model.area_sqm,
                is_inverter=model.is_inverter,
                min_price=min_price,
                best_shop=best_shop,
                offers_count=offers_count
            )
        )

    return response_items


@app.get("/api/conditioners/{conditioner_id}", response_model=ConditionerDetailOut)
async def get_conditioner_detail(conditioner_id: int, db: AsyncSession = Depends(get_db)):
    stmt = select(ConditionerModel).options(selectinload(ConditionerModel.offers)).where(ConditionerModel.id == conditioner_id)
    model = (await db.execute(stmt)).scalar_one_or_none()
    if not model:
        raise HTTPException(status_code=404, detail="Кондиционер не найден")

    sorted_offers = sorted([o for o in model.offers if o.in_stock], key=lambda x: x.price)
    return ConditionerDetailOut(
        id=model.id,
        sku=model.sku,
        brand=model.brand,
        full_name=model.full_name,
        btu=model.btu,
        area_sqm=model.area_sqm,
        is_inverter=model.is_inverter,
        offers=[OfferOut.model_validate(o) for o in sorted_offers]
    )


@app.get("/api/brands", response_model=list[str])
async def get_available_brands(db: AsyncSession = Depends(get_db)):
    stmt = select(ConditionerModel.brand).distinct().order_by(ConditionerModel.brand)
    result = await db.execute(stmt)
    return [row[0] for row in result.all() if row[0]]