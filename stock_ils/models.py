from sqlmodel import SQLModel, Field
import datetime as dt
from typing import Optional


class StockPrice(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    ticker: str = Field(index=True)
    trade_date: dt.date = Field(index=True)
    close_usd: float
    cached_at: dt.datetime = Field(default_factory=dt.datetime.utcnow)


class ExchangeRate(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    trade_date: dt.date = Field(index=True)
    usd_ils: float
    cached_at: dt.datetime = Field(default_factory=dt.datetime.utcnow)
