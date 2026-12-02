from datetime import datetime
from sqlalchemy import Column, Integer, String, Boolean, DateTime, ForeignKey
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import declarative_base, sessionmaker, relationship

DATABASE_URL = "sqlite+aiosqlite:///./conditioners.db"

Base = declarative_base()


class ConditionerModel(Base):
    __tablename__ = "conditioner_models"

    id = Column(Integer, primary_key=True, index=True)
    sku = Column(String, unique=True, index=True)
    brand = Column(String, index=True)
    full_name = Column(String)
    btu = Column(Integer, nullable=True)
    area_sqm = Column(Integer, nullable=True)
    is_inverter = Column(Boolean, default=False)

    offers = relationship("PriceOffer", back_populates="model")


class PriceOffer(Base):
    __tablename__ = "price_offers"

    id = Column(Integer, primary_key=True, index=True)
    model_id = Column(Integer, ForeignKey("conditioner_models.id"))
    shop_name = Column(String, index=True)
    price = Column(Integer, index=True)
    url = Column(String, unique=True)
    in_stock = Column(Boolean, default=True)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    model = relationship("ConditionerModel", back_populates="offers")


engine = create_async_engine(DATABASE_URL, echo=False)
AsyncSessionLocal = sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


async def init_db():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)