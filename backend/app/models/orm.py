from datetime import datetime, timezone

from sqlalchemy import DateTime, Float, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class EvidenceRow(Base):
    __tablename__ = "signal_evidence"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    body: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class AlertDigestRow(Base):
    __tablename__ = "alert_digests"

    id: Mapped[str] = mapped_column(String(24), primary_key=True)
    body: Mapped[str] = mapped_column(Text)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)


class BriefSessionRow(Base):
    __tablename__ = "brief_sessions"

    slot_id: Mapped[str] = mapped_column(String(24), primary_key=True)
    label: Mapped[str] = mapped_column(String(32))
    evidence_id: Mapped[str] = mapped_column(String(64))
    brief_json: Mapped[str] = mapped_column(Text)
    comparison_json: Mapped[str | None] = mapped_column(Text)
    frozen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)


class BriefPublicationNoteRow(Base):
    __tablename__ = "brief_publication_notes"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    slot_id: Mapped[str] = mapped_column(String(24), index=True)
    kind: Mapped[str] = mapped_column(String(16))
    body: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class VerifiedLiquidationRow(Base):
    __tablename__ = "verified_liquidations"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    wallet: Mapped[str] = mapped_column(String(64), index=True)
    asset: Mapped[str] = mapped_column(String(32), index=True)
    side: Mapped[str] = mapped_column(String(16))
    size_usd: Mapped[float] = mapped_column(Float)
    price: Mapped[float] = mapped_column(Float)
    event_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    received_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    raw_json: Mapped[str] = mapped_column(Text)


class LiquidationPositionExitRow(Base):
    __tablename__ = "liquidation_position_exits"
    __table_args__ = (Index("ix_liq_exit_wallet_asset_time", "wallet", "asset", "event_at"),)

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    wallet: Mapped[str] = mapped_column(String(64))
    asset: Mapped[str] = mapped_column(String(32))
    side: Mapped[str] = mapped_column(String(16))
    event_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)


class LiquidationQuarantineRow(Base):
    __tablename__ = "liquidation_quarantine"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    wallet: Mapped[str] = mapped_column(String(64))
    raw_json: Mapped[str] = mapped_column(Text)
    reason: Mapped[str] = mapped_column(String(64), default="ambiguous_liquidation")
    received_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class LiquidationCoverageRow(Base):
    __tablename__ = "liquidation_coverage"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    roster_json: Mapped[str] = mapped_column(Text)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    last_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    reason: Mapped[str] = mapped_column(String(64), default="connected")


class TraderRow(Base):
    __tablename__ = "traders"

    address: Mapped[str] = mapped_column(String(64), primary_key=True)
    alias: Mapped[str] = mapped_column(String(128))
    rank: Mapped[int] = mapped_column(Integer, default=0)
    pnl_usd: Mapped[float] = mapped_column(Float, default=0.0)
    pnl_change_pct: Mapped[float] = mapped_column(Float, default=0.0)
    account_value_usd: Mapped[float] = mapped_column(Float, default=0.0)
    volume_usd: Mapped[float] = mapped_column(Float, default=0.0)
    win_rate: Mapped[float] = mapped_column(Float, default=0.0)
    avg_hold_hours: Mapped[float] = mapped_column(Float, default=0.0)
    total_trades: Mapped[int] = mapped_column(Integer, default=0)
    preferred_assets: Mapped[str] = mapped_column(Text, default="[]")
    strategy_tags: Mapped[str] = mapped_column(Text, default="[]")
    risk_score: Mapped[float] = mapped_column(Float, default=0.0)
    sparkline: Mapped[str] = mapped_column(Text, default="[]")
    pnl_windows_json: Mapped[str | None] = mapped_column(Text)
    smart_money_score: Mapped[float] = mapped_column(Float, default=0.0)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class PositionRow(Base):
    __tablename__ = "positions"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    trader_address: Mapped[str] = mapped_column(String(64), index=True)
    asset: Mapped[str] = mapped_column(String(32))
    side: Mapped[str] = mapped_column(String(16))
    entry_price: Mapped[float | None] = mapped_column(Float, nullable=True)
    exit_price: Mapped[float | None] = mapped_column(Float, nullable=True)
    leverage: Mapped[float] = mapped_column(Float, default=1.0)
    size_usd: Mapped[float] = mapped_column(Float, default=0.0)
    status: Mapped[str] = mapped_column(String(16), default="open")
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class LiquidationRow(Base):
    __tablename__ = "liquidations"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    asset: Mapped[str] = mapped_column(String(32), index=True)
    side: Mapped[str] = mapped_column(String(16))
    size_usd: Mapped[float] = mapped_column(Float, default=0.0)
    price: Mapped[float] = mapped_column(Float, default=0.0)
    tx_hash: Mapped[str | None] = mapped_column(String(80), nullable=True)
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class MarketSnapshotRow(Base):
    __tablename__ = "market_snapshots"
    __table_args__ = (
        Index("ix_market_snapshots_asset_timestamp", "asset", "timestamp"),
        Index("ix_market_snapshots_timestamp", "timestamp"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    asset: Mapped[str] = mapped_column(String(32), index=True)
    mark_price: Mapped[float] = mapped_column(Float)
    open_interest: Mapped[float] = mapped_column(Float, default=0.0)
    funding_rate: Mapped[float] = mapped_column(Float, default=0.0)
    day_volume_usd: Mapped[float] = mapped_column(Float, default=0.0)
    prev_day_price: Mapped[float | None] = mapped_column(Float, nullable=True)
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class InferenceRow(Base):
    __tablename__ = "inference_results"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    trader_address: Mapped[str] = mapped_column(String(64), index=True)
    strategy: Mapped[str] = mapped_column(String(128))
    trading_style: Mapped[str] = mapped_column(String(128))
    risk_profile: Mapped[str] = mapped_column(String(64))
    confidence: Mapped[float] = mapped_column(Float, default=0.0)
    rationale: Mapped[str] = mapped_column(Text, default="")
    provider: Mapped[str] = mapped_column(String(32), default="heuristic")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class AlertRow(Base):
    __tablename__ = "alerts"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    evidence_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    channel: Mapped[str] = mapped_column(String(32), default="telegram")
    event_type: Mapped[str] = mapped_column(String(64))
    title: Mapped[str] = mapped_column(String(256))
    message: Mapped[str] = mapped_column(Text)
    payload: Mapped[str] = mapped_column(Text, default="{}")
    dedupe_key: Mapped[str | None] = mapped_column(String(160), nullable=True, index=True)
    status: Mapped[str] = mapped_column(String(32), default="queued")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class MarketBriefRow(Base):
    """Single latest desk brief (overwrite id='latest')."""

    __tablename__ = "market_briefs"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default="latest")
    evidence_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    headline: Mapped[str] = mapped_column(String(512), default="")
    market_status: Mapped[str] = mapped_column(Text, default="")
    stance: Mapped[str] = mapped_column(String(32), default="wait")
    suggestions: Mapped[str] = mapped_column(Text, default="[]")
    risks: Mapped[str] = mapped_column(Text, default="[]")
    evidence_refs: Mapped[str] = mapped_column(Text, default="[]")
    provider: Mapped[str] = mapped_column(String(32), default="template")
    source: Mapped[str] = mapped_column(String(16), default="template")
    snapshot_hash: Mapped[str] = mapped_column(String(64), default="")
    tldr_json: Mapped[str] = mapped_column(Text, default="{}")
    digest_json: Mapped[str] = mapped_column(Text, default="{}")
    asset: Mapped[str | None] = mapped_column(String(32), nullable=True)
    stale: Mapped[int] = mapped_column(Integer, default=0)
    tab_assets: Mapped[str] = mapped_column(Text, default="[]")
    as_of: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class PulseSignalRow(Base):
    """Immutable short-horizon direction log (emit-time snapshot)."""

    __tablename__ = "pulse_signals"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    asset: Mapped[str] = mapped_column(String(32), index=True)
    horizon_sec: Mapped[int] = mapped_column(Integer, default=900)
    direction: Mapped[str] = mapped_column(String(16))  # up | down | wait
    p_up: Mapped[float] = mapped_column(Float, default=0.0)
    p_down: Mapped[float] = mapped_column(Float, default=0.0)
    p_wait: Mapped[float] = mapped_column(Float, default=0.0)
    mark_at_emit: Mapped[float] = mapped_column(Float)
    vote_json: Mapped[str] = mapped_column(Text, default="[]")
    engine: Mapped[str] = mapped_column(String(32), default="rules_v1")
    evidence_id: Mapped[str | None] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)


class PulseResultRow(Base):
    """One-shot resolution after horizon (or expiry)."""

    __tablename__ = "pulse_results"

    signal_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    mark_at_resolve: Mapped[float | None] = mapped_column(Float, nullable=True)
    outcome: Mapped[str] = mapped_column(String(16))  # up | down | flat | expired
    return_bps: Mapped[float | None] = mapped_column(Float, nullable=True)
    hit: Mapped[int | None] = mapped_column(Integer, nullable=True)  # 1/0/null
    resolved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    observed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class BetaVisitRow(Base):
    __tablename__ = "beta_visits"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    visitor: Mapped[str] = mapped_column(String(36))
    event: Mapped[str] = mapped_column(String(24))
    subject: Mapped[str] = mapped_column(String(64))
    day: Mapped[str] = mapped_column(String(10), index=True)
    visited_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class PaperStrategyRow(Base):
    """Mutable account state for one immutable paper-strategy version."""

    __tablename__ = "paper_strategies"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    version: Mapped[str] = mapped_column(String(64))
    config_json: Mapped[str] = mapped_column(Text, default="{}")
    config_hash: Mapped[str] = mapped_column(String(64))
    status: Mapped[str] = mapped_column(String(16), default="shadow")
    initial_cash: Mapped[float] = mapped_column(Float, default=1000.0)
    cash: Mapped[float] = mapped_column(Float, default=1000.0)
    realized_pnl: Mapped[float] = mapped_column(Float, default=0.0)
    cumulative_fees: Mapped[float] = mapped_column(Float, default=0.0)
    cumulative_slippage: Mapped[float] = mapped_column(Float, default=0.0)
    cumulative_funding: Mapped[float] = mapped_column(Float, default=0.0)
    benchmark_start_price: Mapped[float | None] = mapped_column(Float, nullable=True)
    peak_nav: Mapped[float] = mapped_column(Float, default=1000.0)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class PaperRunStateRow(Base):
    __tablename__ = "paper_run_states"
    strategy_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    funding_through: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    checked_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    pause_reason: Mapped[str | None] = mapped_column(String(256), nullable=True)


class PaperOrderRow(Base):
    __tablename__ = "paper_orders"
    id: Mapped[str] = mapped_column(String(128), primary_key=True)
    strategy_id: Mapped[str] = mapped_column(String(64), index=True)
    bucket: Mapped[str] = mapped_column(String(32))
    status: Mapped[str] = mapped_column(String(16), default="pending")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    executed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    execution_json: Mapped[str] = mapped_column(Text, default="{}")


class PaperFundingRateRow(Base):
    __tablename__ = "paper_funding_rates"
    id: Mapped[str] = mapped_column(String(96), primary_key=True)
    asset: Mapped[str] = mapped_column(String(32), index=True)
    funded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    rate: Mapped[float] = mapped_column(Float)
    received_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class PaperFundingPaymentRow(Base):
    __tablename__ = "paper_funding_payments"
    id: Mapped[str] = mapped_column(String(160), primary_key=True)
    strategy_id: Mapped[str] = mapped_column(String(64), index=True)
    asset: Mapped[str] = mapped_column(String(32))
    funded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    rate: Mapped[float] = mapped_column(Float)
    quantity: Mapped[float] = mapped_column(Float)
    mark_price: Mapped[float] = mapped_column(Float)
    amount: Mapped[float] = mapped_column(Float)


class PaperRosterRow(Base):
    """Daily frozen Top-5 Smart Money roster used by decisions."""

    __tablename__ = "paper_rosters"

    id: Mapped[str] = mapped_column(String(96), primary_key=True)
    strategy_id: Mapped[str] = mapped_column(String(64), index=True)
    roster_date: Mapped[str] = mapped_column(String(10), index=True)
    members_json: Mapped[str] = mapped_column(Text, default="[]")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class WhaleFlowRow(Base):
    """Signed position-notional delta from consecutive collector snapshots."""

    __tablename__ = "whale_flows"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    trader_address: Mapped[str] = mapped_column(String(64), index=True)
    asset: Mapped[str] = mapped_column(String(32), index=True)
    delta_usd: Mapped[float] = mapped_column(Float)
    previous_usd: Mapped[float] = mapped_column(Float, default=0.0)
    previous_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    current_usd: Mapped[float] = mapped_column(Float, default=0.0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)


class PaperDecisionRow(Base):
    """Immutable hourly evidence and desired/effective portfolio action."""

    __tablename__ = "paper_decisions"

    id: Mapped[str] = mapped_column(String(128), primary_key=True)
    strategy_id: Mapped[str] = mapped_column(String(64), index=True)
    bucket: Mapped[str] = mapped_column(String(32), index=True)
    asset: Mapped[str] = mapped_column(String(32), index=True)
    roster_json: Mapped[str] = mapped_column(Text, default="[]")
    position_signal: Mapped[str] = mapped_column(String(24), default="mixed")
    position_long_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    flow_signal: Mapped[str] = mapped_column(String(24), default="unavailable")
    flow_long_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    trend: Mapped[str] = mapped_column(String(16), default="mixed")
    return_1h_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    return_4h_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    raw_action: Mapped[str] = mapped_column(String(16), default="wait")
    action: Mapped[str] = mapped_column(String(16), default="wait")
    target_weight: Mapped[float] = mapped_column(Float, default=0.0)
    risk_json: Mapped[str] = mapped_column(Text, default="{}")
    reason: Mapped[str] = mapped_column(Text, default="")
    mark_price: Mapped[float | None] = mapped_column(Float, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)


class PaperTradeRow(Base):
    __tablename__ = "paper_trades"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    strategy_id: Mapped[str] = mapped_column(String(64), index=True)
    decision_id: Mapped[str] = mapped_column(String(128), index=True)
    asset: Mapped[str] = mapped_column(String(32), index=True)
    side: Mapped[str] = mapped_column(String(8))
    action: Mapped[str] = mapped_column(String(16))
    quantity: Mapped[float] = mapped_column(Float)
    mark_price: Mapped[float] = mapped_column(Float)
    fill_price: Mapped[float] = mapped_column(Float)
    notional_usd: Mapped[float] = mapped_column(Float)
    fee_usd: Mapped[float] = mapped_column(Float, default=0.0)
    slippage_usd: Mapped[float] = mapped_column(Float, default=0.0)
    realized_pnl_usd: Mapped[float] = mapped_column(Float, default=0.0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)


class PaperPositionRow(Base):
    __tablename__ = "paper_positions"

    id: Mapped[str] = mapped_column(String(96), primary_key=True)
    strategy_id: Mapped[str] = mapped_column(String(64), index=True)
    asset: Mapped[str] = mapped_column(String(32), index=True)
    direction: Mapped[str] = mapped_column(String(8))
    quantity: Mapped[float] = mapped_column(Float)
    average_entry: Mapped[float] = mapped_column(Float)
    opened_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class PaperEquityRow(Base):
    __tablename__ = "paper_equity_snapshots"

    id: Mapped[str] = mapped_column(String(128), primary_key=True)
    strategy_id: Mapped[str] = mapped_column(String(64), index=True)
    bucket: Mapped[str] = mapped_column(String(32), index=True)
    cash: Mapped[float] = mapped_column(Float)
    gross_exposure_usd: Mapped[float] = mapped_column(Float, default=0.0)
    unrealized_pnl_usd: Mapped[float] = mapped_column(Float, default=0.0)
    realized_pnl_usd: Mapped[float] = mapped_column(Float, default=0.0)
    nav: Mapped[float] = mapped_column(Float)
    return_pct: Mapped[float] = mapped_column(Float, default=0.0)
    benchmark_nav: Mapped[float | None] = mapped_column(Float, nullable=True)
    drawdown_pct: Mapped[float] = mapped_column(Float, default=0.0)
    cumulative_fees: Mapped[float] = mapped_column(Float, default=0.0)
    cumulative_slippage: Mapped[float] = mapped_column(Float, default=0.0)
    cumulative_funding: Mapped[float] = mapped_column(Float, default=0.0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
