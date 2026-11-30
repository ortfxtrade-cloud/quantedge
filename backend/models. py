from datetime import datetime, timezone
from sqlalchemy import (
    BigInteger, Boolean, Column, DateTime, Integer,
    Numeric, String, Text, UniqueConstraint, Index
)
from sqlalchemy.dialects.postgresql import BYTEA
from sqlalchemy.orm import declarative_base

Base = declarative_base()

class MT5Account(Base):
    __tablename__ = "mt5_accounts"
    id = Column(BigInteger, primary_key=True)
    label = Column(Text, nullable=False)
    login = Column(BigInteger, nullable=False)
    server = Column(Text, nullable=False)
    password_enc = Column(BYTEA, nullable=False)
    broker_name = Column(Text)
    currency = Column(Text)
    leverage = Column(Integer)
    last_synced_at = Column(DateTime(timezone=True))
    last_sync_ok = Column(Boolean)
    last_sync_error = Column(Text)
    created_at = Column(DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))
    __table_args__ = (UniqueConstraint("login", "server", name="uq_mt5_account_login_server"),)

class MT5Trade(Base):
    __tablename__ = "mt5_trades"
    id = Column(BigInteger, primary_key=True)
    account_id = Column(BigInteger, nullable=False, index=True)
    broker_trade_id = Column(BigInteger, nullable=False)
    symbol = Column(Text, nullable=False)
    direction = Column(Text, nullable=False)
    volume = Column(Numeric(18, 8), nullable=False)
    open_price = Column(Numeric(18, 8))
    close_price = Column(Numeric(18, 8))
    open_time = Column(DateTime(timezone=True))
    close_time = Column(DateTime(timezone=True))
    pnl = Column(Numeric(18, 8), default=0)
    gross_pnl = Column(Numeric(18, 8), default=0)
    commission = Column(Numeric(18, 8), default=0)
    swap = Column(Numeric(18, 8), default=0)
    status = Column(String(16), nullable=False)
    updated_at = Column(DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))
    __table_args__ = (
        UniqueConstraint("account_id", "broker_trade_id", name="uq_mt5_trade_account_position"),
        Index("idx_trades_account_close_orm", "account_id", "close_time"),
    )
