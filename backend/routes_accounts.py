from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from db import get_session
from models import MT5Account, MT5Trade
from crypto import encrypt
import connector_client
from connector_client import ConnectorError
from sync_service import sync_account

router = APIRouter(prefix="/accounts", tags=["accounts"])

class CreateAccount(BaseModel):
    login: int
    investor_password: str = Field(..., min_length=1)
    server: str
    label: str

@router.post("/mt5")
def create_mt5_account(payload: CreateAccount, db: Session = Depends(get_session)):
    try:
        acct_info = connector_client.connect(payload.login, payload.investor_password, payload.server)
    except ConnectorError as e:
        raise HTTPException(status_code=400, detail={"code": e.code, "message": e.message})

    acc = MT5Account(
        label=payload.label,
        login=payload.login,
        server=payload.server,
        password_enc=encrypt(payload.investor_password),
        broker_name=acct_info.get("broker"),
        currency=acct_info.get("currency"),
        leverage=acct_info.get("leverage"),
    )
    db.add(acc)
    try:
        db.commit()
    except Exception:
        db.rollback()
        raise HTTPException(status_code=409, detail={"code": "DUPLICATE_ACCOUNT",
                                                     "message": "This login/server is already added"})
    db.refresh(acc)

    try:
        sync_account(db, acc)
    except Exception:
        pass

    return _serialize_account(acc)

@router.get("")
def list_accounts(db: Session = Depends(get_session)):
    accs = db.execute(select(MT5Account).order_by(MT5Account.created_at)).scalars().all()
    return [_serialize_account(a) for a in accs]

@router.post("/{account_id}/sync")
def trigger_sync(account_id: int, db: Session = Depends(get_session)):
    acc = db.get(MT5Account, account_id)
    if not acc:
        raise HTTPException(404, {"code": "ACCOUNT_NOT_FOUND", "message": "Account not found"})
    result = sync_account(db, acc)
    if not result["ok"]:
        raise HTTPException(400, detail={"code": result["error_code"], "message": result["error_message"]})
    return {"ok": True, "synced": result["synced"]}

@router.get("/{account_id}/trades")
def list_trades(account_id: int, status: str | None = None, db: Session = Depends(get_session)):
    acc = db.get(MT5Account, account_id)
    if not acc:
        raise HTTPException(404, {"code": "ACCOUNT_NOT_FOUND"})
    stmt = select(MT5Trade).where(MT5Trade.account_id == account_id).order_by(MT5Trade.close_time.desc().nullslast())
    if status in ("open", "closed"):
        stmt = stmt.where(MT5Trade.status == status)
    return [_serialize_trade(t) for t in db.execute(stmt).scalars()]

@router.delete("/{account_id}")
def delete_account(account_id: int, db: Session = Depends(get_session)):
    acc = db.get(MT5Account, account_id)
    if not acc:
        raise HTTPException(404, {"code": "ACCOUNT_NOT_FOUND"})
    db.delete(acc)
    db.commit()
    return {"ok": True}

def _serialize_account(a: MT5Account) -> dict:
    return {
        "id": a.id,
        "label": a.label,
        "login": a.login,
        "server": a.server,
        "broker_name": a.broker_name,
        "currency": a.currency,
        "leverage": a.leverage,
        "last_synced_at": a.last_synced_at.isoformat() if a.last_synced_at else None,
        "last_sync_ok": a.last_sync_ok,
        "last_sync_error": a.last_sync_error,
    }

def _serialize_trade(t: MT5Trade) -> dict:
    return {
        "broker_trade_id": t.broker_trade_id,
        "symbol": t.symbol,
        "direction": t.direction,
        "volume": float(t.volume),
        "open_price": float(t.open_price) if t.open_price is not None else None,
        "close_price": float(t.close_price) if t.close_price is not None else None,
        "open_time": t.open_time.isoformat() if t.open_time else None,
        "close_time": t.close_time.isoformat() if t.close_time else None,
        "pnl": float(t.pnl or 0),
        "gross_pnl": float(t.gross_pnl or 0),
        "commission": float(t.commission or 0),
        "swap": float(t.swap or 0),
        "status": t.status,
    }
