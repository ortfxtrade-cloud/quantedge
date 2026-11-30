CREATE TABLE IF NOT EXISTS mt5_accounts (
    id              BIGSERIAL PRIMARY KEY,
    label           TEXT NOT NULL,
    login           BIGINT NOT NULL,
    server          TEXT NOT NULL,
    password_enc    BYTEA NOT NULL,
    broker_name     TEXT,
    currency        TEXT,
    leverage        INTEGER,
    last_synced_at  TIMESTAMPTZ,
    last_sync_ok    BOOLEAN,
    last_sync_error TEXT,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (login, server)
);

CREATE TABLE IF NOT EXISTS mt5_trades (
    id              BIGSERIAL PRIMARY KEY,
    account_id      BIGINT NOT NULL REFERENCES mt5_accounts(id) ON DELETE CASCADE,
    broker_trade_id BIGINT NOT NULL,
    symbol          TEXT NOT NULL,
    direction       TEXT NOT NULL CHECK (direction IN ('buy','sell')),
    volume          NUMERIC(18, 8) NOT NULL,
    open_price      NUMERIC(18, 8),
    close_price     NUMERIC(18, 8),
    open_time       TIMESTAMPTZ,
    close_time      TIMESTAMPTZ,
    pnl             NUMERIC(18, 8) DEFAULT 0,
    gross_pnl       NUMERIC(18, 8) DEFAULT 0,
    commission      NUMERIC(18, 8) DEFAULT 0,
    swap            NUMERIC(18, 8) DEFAULT 0,
    status          TEXT NOT NULL CHECK (status IN ('open','closed')),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (account_id, broker_trade_id)
);

CREATE INDEX IF NOT EXISTS idx_trades_account_close ON mt5_trades (account_id, close_time DESC);
CREATE INDEX IF NOT EXISTS idx_trades_status ON mt5_trades (status);
