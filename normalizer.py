import re

BTU_TO_AREA = {
    7: 20,
    9: 25,
    12: 35,
    18: 50,
    24: 70,
}


def parse_specs(title: str) -> dict:
    title_upper = title.upper()
    is_inverter = any(word in title_upper for word in ["INVERTER", "ИНВЕРТОР", "INV"])

    btu = None
    btu_match = re.search(r'(?:^|\D)(07|09|12|18|24)(?:\D|$)', title_upper)
    if btu_match:
        btu = int(btu_match.group(1))

    area_sqm = BTU_TO_AREA.get(btu)

    cleaned = re.sub(r'(?i)(кондиционер|сплит-система|настенный|инверторный)', '', title).strip()
    brand_match = re.search(r'([A-Za-z0-9\-]+)', cleaned)
    brand = brand_match.group(1).capitalize() if brand_match else "Unknown"

    sku_match = re.search(r'\b([A-Z]{2,5}[-/]?\d{2,4}[A-Z0-9\-]*)\b', title_upper)
    sku = sku_match.group(1) if sku_match else re.sub(r'\W+', '_', title_upper)[:40]

    return {
        "sku": sku,
        "brand": brand,
        "btu": btu,
        "area_sqm": area_sqm,
        "is_inverter": is_inverter,
    }