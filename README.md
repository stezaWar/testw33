# ClimaRadar

Веб-приложение для сравнения цен на кондиционеры в магазинах Казахстана.

## Возможности

- Поиск и фильтрация моделей по площади, бренду, типу инвертора и цене.
- Сортировка по минимальной цене.
- Просмотр предложения для конкретной модели.
- Обновление данных из магазинов с помощью Playwright.

## Быстрый запуск

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python -m playwright install chromium
python -m uvicorn main:app --reload
```

Откройте `http://127.0.0.1:8000`.

Подробное описание архитектуры и API находится в [docs/TECHNICAL_DOCUMENTATION.md](docs/TECHNICAL_DOCUMENTATION.md).
