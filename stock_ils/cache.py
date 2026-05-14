import yfinance as yf
from sqlmodel import Session, create_engine, select, SQLModel
from datetime import date, datetime, timedelta
from pathlib import Path
from .models import StockPrice, ExchangeRate

DB_PATH = Path.home() / ".cache" / "stock-ils" / "cache.db"
DB_PATH.parent.mkdir(parents=True, exist_ok=True)
engine = create_engine(f"sqlite:///{DB_PATH}")
SQLModel.metadata.create_all(engine)

STALE_HOURS = 1  # re-fetch today's data if cached more than 1h ago


def _is_stale(cached_at: datetime) -> bool:
    return (datetime.utcnow() - cached_at).total_seconds() > STALE_HOURS * 3600


def get_stock_prices(ticker: str, period: str = "1y") -> list[dict]:
    """Return list of {date, close_usd} for ticker, using cache."""
    with Session(engine) as session:
        cached = session.exec(
            select(StockPrice)
            .where(StockPrice.ticker == ticker.upper())
            .order_by(StockPrice.trade_date)
        ).all()

        # Check if we have data and if the latest entry is fresh enough
        needs_fetch = (
            not cached
            or _is_stale(cached[-1].cached_at)
        )

        if not needs_fetch:
            return [{"date": str(r.trade_date), "close_usd": r.close_usd} for r in cached]

        # Fetch from yfinance
        df = yf.download(ticker.upper(), period=period, auto_adjust=True, progress=False)
        if df.empty:
            return [{"date": str(r.trade_date), "close_usd": r.close_usd} for r in cached]

        # Clear old cache for this ticker and re-insert
        for old in cached:
            session.delete(old)
        session.flush()

        now = datetime.utcnow()
        results = []
        for idx, row in df.iterrows():
            d = idx.date() if hasattr(idx, "date") else idx
            close_val = float(row["Close"].iloc[0]) if hasattr(row["Close"], "iloc") else float(row["Close"])
            sp = StockPrice(ticker=ticker.upper(), trade_date=d, close_usd=close_val, cached_at=now)
            session.add(sp)
            results.append({"date": str(d), "close_usd": close_val})
        session.commit()
        return results


def get_exchange_rates(period: str = "1y") -> list[dict]:
    """Return list of {date, usd_ils} using cache."""
    with Session(engine) as session:
        cached = session.exec(
            select(ExchangeRate).order_by(ExchangeRate.trade_date)
        ).all()

        needs_fetch = not cached or _is_stale(cached[-1].cached_at)

        if not needs_fetch:
            return [{"date": str(r.trade_date), "usd_ils": r.usd_ils} for r in cached]

        df = yf.download("USDILS=X", period=period, auto_adjust=True, progress=False)
        if df.empty:
            return [{"date": str(r.trade_date), "usd_ils": r.usd_ils} for r in cached]

        for old in cached:
            session.delete(old)
        session.flush()

        now = datetime.utcnow()
        results = []
        for idx, row in df.iterrows():
            d = idx.date() if hasattr(idx, "date") else idx
            rate = float(row["Close"].iloc[0]) if hasattr(row["Close"], "iloc") else float(row["Close"])
            er = ExchangeRate(trade_date=d, usd_ils=rate, cached_at=now)
            session.add(er)
            results.append({"date": str(d), "usd_ils": rate})
        session.commit()
        return results
