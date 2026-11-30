import logging
from datetime import datetime, timezone
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from models import MT5Account, MT5Trade
from crypto import decrypt
import connector_client
from connector_client import ConnectorError

log = logging.getLogger("sync")

def _upsert_trade(session: Session, account_id: int, rec: dict) -> None:
    values = dict(
        account_id=account_id,
        broker_trade_id=rec["broker_trade_id"],
        symbol=rec["symbol"],
        direction=rec["direction"],
        volume=rec["volume"],
        open_price=rec.get("open_price"),
        close_price=rec.get("close_price"),
        open_time=rec.get("open_time"),
        close_time=rec.get("close_time"),
        pnl=rec.get("pnl", 0),
        gross_pnl=rec.get("gross_pnl", 0),
        commission=rec.get("commission", 0),
        swap=rec.get("swap", 0),
        status=rec["status"],
        updated_at=datetime.now(timezone.utc),
    )
    stmt = pg_insert(MT5Trade).values(**values)
    stmt = stmt.on_conflict_do_update(
        constraint="uq_mt5_trade_account_position",
        set_={
            "symbol": stmt.excluded.symbol,
            "direction": stmt.excluded.direction,
            "volume": stmt.excluded.volume,
            "open_price": stmt.excluded.open_price,
            "close_price": stmt.excluded.close_price,
            "open_time": stmt.excluded.open_time,
            "close_time": stmt.excluded.close_time,
            "pnl": stmt.excluded.pnl,
            "gross_pnl": stmt.excluded.gross_pnl,
            "commission": stmt.excluded.commission,
            "swap": stmt.excluded.swap,
            "status": stmt.excluded.status,
            "updated_at": stmt.excluded.updated_at,
        },
        where=(MT5Trade.status != "closed") | (stmt.excluded.status == "closed"),
    )
    session.execute(stmt)

def _fail(session: Session, account: MT5Account, code: str, msg: str) -> dict:
    log.warning("sync failed acct=%s code=%s", account.id, code)
    account.last_synced_at = datetime.now(timezone.utc)
    account.last_sync_ok = False
    account.last_sync_error = f"{code}: {msg}"
    session.commit()
    return {"ok": False, "error_code": code, "error_message": msg}

def sync_account(session: Session, account: MT5Account) -> dict:
    try:
        password = decrypt(account.password_enc)
    except Exception:
        return _fail(session, account, "DECRYPT_FAILED", "Stored password could not be decrypted")

    try:
        body = connector_client.sync(account.login, password, account.server)
    except ConnectorError as e:
        return _fail(session, account, e.code, e.message)

    n = 0
    for rec in body["closed"] + body["open"]:
        _upsert_trade(session, account.id, rec)
        n += 1

    acct = body["account"]
    account.broker_name = acct.get("broker") or account.broker_name
    account.currency = acct.get("currency") or account.currency
    account.leverage = acct.get("leverage") or account.leverage
    account.last_synced_at = datetime.now(timezone.utc)
    account.last_sync_ok = True
    account.last_sync_error = None
    session.commit()
    return {"ok": True, "synced": n}

def sync_all_accounts(session: Session) -> None:
    accounts = session.execute(select(MT5Account)).scalars().all()
    for acc in accounts:
        try:
            res = sync_account(session, acc)
            log.info("scheduled sync acct=%s ok=%s", acc.id, res.get("ok"))
        except Exception:
            log.exception("scheduled sync acct=%s crashed", acc.id)
