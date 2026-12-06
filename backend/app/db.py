from collections.abc import Generator

from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import settings


connect_args = {}
if settings.database_url.startswith("sqlite"):
    connect_args = {"check_same_thread": False}

engine = create_engine(settings.database_url, connect_args=connect_args)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


class Base(DeclarativeBase):
    pass


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db() -> None:
    from app.models import orm  # noqa: F401

    Base.metadata.create_all(bind=engine)
    with engine.begin() as conn:
        if "pnl_windows_json" not in {c["name"] for c in inspect(conn).get_columns("traders")}:
            conn.execute(text("ALTER TABLE traders ADD COLUMN pnl_windows_json TEXT"))
        if "comparison_json" not in {c["name"] for c in inspect(conn).get_columns("brief_sessions")}:
            conn.execute(text("ALTER TABLE brief_sessions ADD COLUMN comparison_json TEXT"))
        if "evidence_id" not in {c["name"] for c in inspect(conn).get_columns("pulse_signals")}:
            conn.execute(text("ALTER TABLE pulse_signals ADD COLUMN evidence_id VARCHAR(64)"))
        if "observed_at" not in {c["name"] for c in inspect(conn).get_columns("pulse_results")}:
            conn.execute(text("ALTER TABLE pulse_results ADD COLUMN observed_at TIMESTAMP"))
        for table in ("alerts", "market_briefs"):
            if "evidence_id" not in {c["name"] for c in inspect(conn).get_columns(table)}:
                conn.execute(text(f"ALTER TABLE {table} ADD COLUMN evidence_id VARCHAR(64)"))
        if "previous_at" not in {c["name"] for c in inspect(conn).get_columns("whale_flows")}:
            conn.execute(text("ALTER TABLE whale_flows ADD COLUMN previous_at TIMESTAMP"))
    _migrate_sqlite()


def _migrate_sqlite() -> None:
    if not settings.database_url.startswith("sqlite"):
        return
    with engine.begin() as conn:
        liq_columns = conn.execute(text("PRAGMA table_info(liquidations)")).fetchall()
        liq_names = {row[1] for row in liq_columns}
        if "tx_hash" not in liq_names:
            conn.execute(text("ALTER TABLE liquidations ADD COLUMN tx_hash VARCHAR(80)"))

        trader_columns = conn.execute(text("PRAGMA table_info(traders)")).fetchall()
        trader_names = {row[1] for row in trader_columns}
        if "account_value_usd" not in trader_names:
            conn.execute(text("ALTER TABLE traders ADD COLUMN account_value_usd FLOAT DEFAULT 0"))
        if "volume_usd" not in trader_names:
            conn.execute(text("ALTER TABLE traders ADD COLUMN volume_usd FLOAT DEFAULT 0"))

        snap_columns = conn.execute(text("PRAGMA table_info(market_snapshots)")).fetchall()
        snap_names = {row[1] for row in snap_columns}
        if snap_names:
            conn.execute(text(
                "CREATE INDEX IF NOT EXISTS ix_market_snapshots_asset_timestamp "
                "ON market_snapshots (asset, timestamp)"
            ))
            conn.execute(text(
                "CREATE INDEX IF NOT EXISTS ix_market_snapshots_timestamp "
                "ON market_snapshots (timestamp)"
            ))
        if "day_volume_usd" not in snap_names:
            conn.execute(text("ALTER TABLE market_snapshots ADD COLUMN day_volume_usd FLOAT DEFAULT 0"))
        if "prev_day_price" not in snap_names:
            conn.execute(text("ALTER TABLE market_snapshots ADD COLUMN prev_day_price FLOAT"))

        brief_columns = conn.execute(text("PRAGMA table_info(market_briefs)")).fetchall()
        brief_names = {row[1] for row in brief_columns}
        if brief_names:
            if "tldr_json" not in brief_names:
                conn.execute(text("ALTER TABLE market_briefs ADD COLUMN tldr_json TEXT DEFAULT '{}'"))
            if "asset" not in brief_names:
                conn.execute(text("ALTER TABLE market_briefs ADD COLUMN asset VARCHAR(32)"))
            if "stale" not in brief_names:
                conn.execute(text("ALTER TABLE market_briefs ADD COLUMN stale INTEGER DEFAULT 0"))
            if "tab_assets" not in brief_names:
                conn.execute(text("ALTER TABLE market_briefs ADD COLUMN tab_assets TEXT DEFAULT '[]'"))
            if "digest_json" not in brief_names:
                conn.execute(text("ALTER TABLE market_briefs ADD COLUMN digest_json TEXT DEFAULT '{}'"))

        alert_columns = conn.execute(text("PRAGMA table_info(alerts)")).fetchall()
        alert_names = {row[1] for row in alert_columns}
        if alert_names and "dedupe_key" not in alert_names:
            conn.execute(text("ALTER TABLE alerts ADD COLUMN dedupe_key VARCHAR(160)"))
            conn.execute(text("CREATE INDEX IF NOT EXISTS ix_alerts_dedupe_key ON alerts (dedupe_key)"))
