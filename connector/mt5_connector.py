"""
MT5 Connector Microservice
==========================
Windows-only unless MT5_MOCK=1.

    pip install -r requirements.txt
    uvicorn mt5_connector:app --host 0.0.0.0 --port 8001
"""
from __future__ import annotations

import os
import random
import logging
from datetime import datetime, timedelta, timezone
from typing import Optional, List, Dict, Any

from dotenv import load_dotenv
from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel, Field

load_dotenv()
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("mt5-connector")

MOCK = os.getenv("MT5_MOCK", "1") == "1"
CONNECTOR_TOKEN = os.getenv("CONNECTOR_TOKEN", "")

if not MOCK:
    import MetaTrader5 as mt5

app = FastAPI(title="MT5 Connector", version="1.0.0")

class ConnectRequest(BaseModel):
    login: int
    password: str
    server: str

class AccountInfo(BaseModel):
    login: int
    server: str
    broker: Optional[str] = None
    currency: Optional[str] = None
    leverage: Optional[int] = None
    balance: float = 0
    equity: float = 0
    margin_free: float = 0

class TradeRecord(BaseModel):
    broker_trade_id: int
    symbol: str
    direction: str
    volume: float
    open_price: Optional[float]
    close_price: Optional[float]
    open_time: Optional[str]
    close_time: Optional[str]
    gross_pnl: float = 0
    commission: float = 0
    swap: float = 0
    pnl: float = 0
    status: str

class ConnectResponse(BaseModel):
    ok: bool
    account: Optional[AccountInfo] = None
    error_code: Optional[str] = None
    error_message: Optional[str] = None

class SyncResponse(BaseModel):
    ok: bool
    account: AccountInfo
    closed: List[TradeRecord]
    open: List[TradeRecord]
    error_code: Optional[str] = None
    error_message: Optional[str] = None

def _guard(token: Optional[str]):
    if CONNECTOR_TOKEN and token != CONNECTOR_TOKEN:
        raise HTTPException(status_code=401, detail="invalid connector token")

def _classify_init_error(last_error) -> tuple[str, str]:
    if not last_error:
        return "UNKNOWN", "Unknown MT5 initialization failure"
    code, desc = last_error
    d = (desc or "").lower()
    if "authorization" in d or "invalid account" in d or "login" in d:
        return "INVALID_CREDENTIALS", "Login or investor password rejected by broker"
    if "server" in d:
        return "WRONG_SERVER", "Server name is incorrect or unreachable"
    if "ipc" in d or "timeout" in d or "terminal" in d:
        return "TERMINAL_OFFLINE", "MT5 terminal is not running or not reachable"
    if "investor" in d or "read only" in d:
        return "INVESTOR_NOT_ALLOWED", "Broker rejected investor (read-only) login"
    return f"MT5_ERROR_{code}", desc or "Unspecified MT5 error"

def _iso_utc(ts) -> Optional[str]:
    if ts is None:
        return None
    return datetime.fromtimestamp(int(ts), tz=timezone.utc).isoformat()

def _connect_real(login: int, password: str, server: str):
    if not mt5.initialize(login=login, password=password, server=server):
        return None, _classify_init_error(mt5.last_error())
    return True, None

def _fetch_real(lookback_days: int = 730):
    acc = mt5.account_info()
    if acc is None:
        raise RuntimeError("account_info() returned None after successful init")

    account = AccountInfo(
        login=int(acc.login), server=str(acc.server), broker=str(acc.company),
        currency=str(acc.currency), leverage=int(acc.leverage),
        balance=float(acc.balance), equity=float(acc.equity),
        margin_free=float(acc.margin_free),
    )

    to_date = datetime.now(timezone.utc)
    from_date = to_date - timedelta(days=lookback_days)
    deals = mt5.history_deals_get(from_date, to_date) or []

    by_pos: Dict[int, List[Any]] = {}
    for d in deals:
        if d.entry in (mt5.DEAL_ENTRY_IN, mt5.DEAL_ENTRY_OUT, mt5.DEAL_ENTRY_OUT_BY):
            by_pos.setdefault(int(d.position_id), []).append(d)

    closed: List[TradeRecord] = []
    for pos_id, ds in by_pos.items():
        ins = [x for x in ds if x.entry == mt5.DEAL_ENTRY_IN]
        outs = [x for x in ds if x.entry in (mt5.DEAL_ENTRY_OUT, mt5.DEAL_ENTRY_OUT_BY)]
        if not ins or not outs:
            continue
        open_deal, close_deal = ins[0], outs[-1]
        gross = sum(float(x.profit) for x in ds)
        comm = sum(float(x.commission) for x in ds)
        swap = sum(float(x.swap) for x in ds)
        closed.append(TradeRecord(
            broker_trade_id=pos_id,
            symbol=open_deal.symbol,
            direction="buy" if open_deal.type == mt5.DEAL_TYPE_BUY else "sell",
            volume=float(open_deal.volume),
            open_price=float(open_deal.price),
            close_price=float(close_deal.price),
            open_time=_iso_utc(open_deal.time),
            close_time=_iso_utc(close_deal.time),
            gross_pnl=gross, commission=comm, swap=swap,
            pnl=round(gross + comm + swap, 8),
            status="closed",
        ))

    open_trades: List[TradeRecord] = []
    for p in mt5.positions_get() or []:
        open_trades.append(TradeRecord(
            broker_trade_id=int(p.ticket),
            symbol=p.symbol,
            direction="buy" if p.type == mt5.POSITION_TYPE_BUY else "sell",
            volume=float(p.volume),
            open_price=float(p.price_open),
            close_price=None,
            open_time=_iso_utc(p.time),
            close_time=None,
            gross_pnl=float(p.profit),
            commission=0.0,
            swap=float(p.swap),
            pnl=round(float(p.profit) + float(p.swap), 8),
            status="open",
        ))
    return account, closed, open_trades

_MOCK_SYMBOLS = ["EURUSD", "GBPUSD", "XAUUSD", "NQ", "ES", "BTCUSD"]
_MOCK_STATE: Dict[int, Dict[str, Any]] = {}

def _mock_state_for(login: int) -> Dict[str, Any]:
    if login not in _MOCK_STATE:
        rng = random.Random(login)
        base = datetime.now(timezone.utc) - timedelta(days=60)
        closed = []
        for i in range(40):
            direction = rng.choice(["buy", "sell"])
            gross = round(rng.choice([-1, 1]) * rng.uniform(50, 400), 2)
            comm = -round(rng.uniform(1, 5), 2)
            swap = round(rng.uniform(-2, 1), 2)
            t_open = base + timedelta(days=i, hours=rng.randint(0, 8))
            t_close = t_open + timedelta(hours=rng.randint(1, 12))
            closed.append(TradeRecord(
                broker_trade_id=100000 + i,
                symbol=rng.choice(_MOCK_SYMBOLS),
                direction=direction,
                volume=round(rng.uniform(0.1, 2.0), 2),
                open_price=round(rng.uniform(1.0, 2000.0), 4),
                close_price=round(rng.uniform(1.0, 2000.0), 4),
                open_time=t_open.isoformat(),
                close_time=t_close.isoformat(),
                gross_pnl=gross, commission=comm, swap=swap,
                pnl=round(gross + comm + swap, 8),
                status="closed",
            ))
        open_trades = [TradeRecord(
            broker_trade_id=200000 + j,
            symbol=rng.choice(_MOCK_SYMBOLS),
            direction=rng.choice(["buy", "sell"]),
            volume=round(rng.uniform(0.1, 1.0), 2),
            open_price=round(rng.uniform(1.0, 2000.0), 4),
            close_price=None,
            open_time=(datetime.now(timezone.utc) - timedelta(hours=j)).isoformat(),
            close_time=None, gross_pnl=round(rng.uniform(-100, 100), 2),
            commission=0, swap=0, pnl=0, status="open",
        ) for j in range(3)]
        _MOCK_STATE[login] = {
            "account": AccountInfo(
                login=login, server="MockBroker-Demo", broker="MockBroker Ltd",
                currency="USD", leverage=100, balance=25000.0,
                equity=25000.0 + sum(t.gross_pnl for t in closed),
                margin_free=20000.0,
            ),
            "closed": closed,
            "open": open_trades,
        }
    return _MOCK_STATE[login]

@app.get("/health")
def health():
    return {"ok": True, "mock": MOCK}

@app.post("/connect", response_model=ConnectResponse)
def connect(req: ConnectRequest, x_connector_token: Optional[str] = Header(default=None)):
    _guard(x_connector_token)
    if MOCK:
        return ConnectResponse(ok=True, account=_mock_state_for(req.login)["account"])

    ok, err = _connect_real(req.login, req.password, req.server)
    try:
        if not ok:
            code, msg = err
            return ConnectResponse(ok=False, error_code=code, error_message=msg)
        acc = mt5.account_info()
        if acc is None:
            return ConnectResponse(ok=False, error_code="NO_ACCOUNT_INFO",
                                   error_message="Connected but account_info() returned None")
        return ConnectResponse(ok=True, account=AccountInfo(
            login=int(acc.login), server=str(acc.server), broker=str(acc.company),
            currency=str(acc.currency), leverage=int(acc.leverage),
            balance=float(acc.balance), equity=float(acc.equity),
            margin_free=float(acc.margin_free),
        ))
    finally:
        mt5.shutdown()

@app.post("/sync", response_model=SyncResponse)
def sync(req: ConnectRequest, x_connector_token: Optional[str] = Header(default=None)):
    _guard(x_connector_token)
    if MOCK:
        st = _mock_state_for(req.login)
        return SyncResponse(ok=True, account=st["account"], closed=st["closed"], open=st["open"])

    ok, err = _connect_real(req.login, req.password, req.server)
    try:
        if not ok:
            code, msg = err
            placeholder = AccountInfo(login=req.login, server=req.server, balance=0, equity=0, margin_free=0)
            return SyncResponse(ok=False, account=placeholder, closed=[], open=[],
                                error_code=code, error_message=msg)
        account, closed, open_trades = _fetch_real()
        return SyncResponse(ok=True, account=account, closed=closed, open=open_trades)
    finally:
        mt5.shutdown()
