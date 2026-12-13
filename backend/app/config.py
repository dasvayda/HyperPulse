from pathlib import Path
from typing import Literal
from urllib.parse import urlsplit

from pydantic_settings import BaseSettings

ROOT_DIR = Path(__file__).resolve().parents[2]
BACKEND_DIR = Path(__file__).resolve().parents[1]


class Settings(BaseSettings):
    environment: str = "development"
    database_url: str = "sqlite:///./hyperpulse.db"
    redis_url: str = "redis://localhost:6379/0"
    cache_backend: Literal["redis", "memory"] = "redis"
    beta_access_enabled: bool = False
    beta_metrics_enabled: bool = False
    beta_api_token: str = ""
    cors_origins: str = "http://localhost:3100"
    api_host: str = "0.0.0.0"
    api_port: int = 8100
    api_docs_enabled: bool = True
    cors_allow_credentials: bool = False
    pipeline_run_token: str = ""
    public_app_url: str = ""

    # Hyperliquid
    hyperliquid_api_url: str = "https://api.hyperliquid.xyz"
    hyperliquid_ws_url: str = "wss://api.hyperliquid.xyz/ws"
    verified_liquidations_enabled: bool = False
    liquidation_watch_addresses: str = ""
    liquidation_other_ws_users: int = 0
    liquidation_followup_slots: int = 0
    evidence_access_token: str = ""
    hyperliquid_stats_url: str = "https://stats-data.hyperliquid.xyz/Mainnet"
    # Telegram explorer links. Keep the two execution domains explicit: HyperCore
    # transactions use Hyperliquid's explorer, while HyperEVM transactions use
    # its EVM-native explorer.
    hypercore_explorer_url: str = "https://app.hyperliquid.xyz/explorer"
    hyperevm_explorer_url: str = "https://hyperevmscan.io"
    hypurrscan_url: str = "https://hypurrscan.io"
    collector_enabled: bool = True
    collector_interval_seconds: int = 60
    tracked_trader_limit: int = 100
    whale_fetch_concurrency: int = 20
    # Bounded, event-only fill reconciliation for qualifying whale alerts.
    # This is not a sweep of the tracked wallet universe.
    alert_execution_lookups_per_cycle: int = 3
    # The leaderboard stats payload is tens of MB (all Hyperliquid traders), so
    # it is refreshed on its own slower cadence instead of every collector tick.
    trader_refresh_interval_seconds: int = 900

    # Data source
    use_mock_data: bool = False
    paper_portfolio_enabled: bool = True

    # AI
    openai_api_key: str = ""
    openai_base_url: str = "https://api.openai.com/v1"
    openai_model: str = "gpt-4o-mini"
    deepseek_api_key: str = ""
    deepseek_base_url: str = "https://api.deepseek.com/v1"
    deepseek_model: str = "deepseek-chat"
    langgraph_url: str = ""
    inference_interval_seconds: int = 120
    inference_trader_limit: int = 20
    market_brief_cooldown_seconds: int = 1200
    ai_provider: str = "auto"  # auto | openai | deepseek | heuristic

    # Telegram
    telegram_bot_token: str = ""
    telegram_chat_id: str = ""
    telegram_digest_pilot_enabled: bool = False
    telegram_digest_session: Literal["asia", "us"] = "asia"
    telegram_digest_retention_days: int = 7
    telegram_priority_pilot_enabled: bool = False
    telegram_priority_assets: str = "BTC,HYPE"
    telegram_priority_min_move_usd: float = 2_000_000
    telegram_priority_market_move_enabled: bool = False
    telegram_priority_brief_session: Literal["both", "asia", "us", "off"] = "both"

    telegram_send_attempts: int = 3
    telegram_retry_delay_seconds: float = 1.0
    alerts_enabled: bool = True
    alert_min_confidence: float = 70.0
    alert_min_size_usd: float = 500_000.0
    # Global ceiling across all types (hard stop).
    alert_max_per_hour: int = 8
    # Per-type caps — tighter on noisier streams.
    # big_trade fires most often (size-based); consensus least (mood change only).
    alert_limit_big_trade_per_hour: int = 2
    alert_limit_whale_move_per_hour: int = 3
    alert_limit_consensus_per_hour: int = 2
    alert_limit_market_brief_per_hour: int = 1
    alert_limit_squeeze_per_hour: int = 1
    # Allows one WATCH plus an immediate DANGER escalation in the same hour.
    alert_limit_liq_proximity_per_hour: int = 2
    alert_limit_style_per_hour: int = 1
    # Max events of one type in a single process_alert_triggers cycle.
    alert_big_trade_per_cycle: int = 1
    alert_whale_move_per_cycle: int = 1

    # Ranking
    ranking_interval_seconds: int = 90

    # Bounded maintenance, independent of collectors. Minimum seven-day hot history.
    retention_enabled: bool = True
    retention_days: int = 7
    retention_pulse_days: int = 30
    retention_interval_seconds: int = 3600
    retention_batch_size: int = 500
    retention_max_batches: int = 20
    # Refuse oversized new evidence instead of exhausting the database.
    evidence_max_stored_bytes: int = 262_144

    # CoinMarketCap (optional — keyless public API works without this)
    cmc_api_key: str = ""

    class Config:
        env_file = (str(BACKEND_DIR / ".env"), str(ROOT_DIR / ".env"))
        extra = "ignore"

    @property
    def cors_origin_list(self) -> list[str]:
        origins = list(dict.fromkeys(origin.strip().rstrip("/")
                                     for origin in self.cors_origins.split(",") if origin.strip()))
        if self.is_production and not origins:
            raise ValueError("Production CORS requires explicit HTTPS frontend origins")
        for origin in origins:
            if origin == "*" and not self.is_production and not self.cors_allow_credentials:
                continue
            try:
                parsed = urlsplit(origin)
                valid_port = parsed.port is None or 0 < parsed.port <= 65535
                valid = (parsed.scheme in {"http", "https"} and bool(parsed.hostname)
                         and not parsed.username and not parsed.password and not parsed.path
                         and not parsed.query and not parsed.fragment and "*" not in origin
                         and not any(char.isspace() for char in origin) and valid_port)
            except ValueError:
                valid = False
            if not valid or (self.is_production and parsed.scheme != "https"):
                # Do not echo the configured value: a mistyped URL may contain credentials.
                raise ValueError("CORS origins must be exact HTTP(S) origins; production requires HTTPS")
        return origins

    @property
    def is_production(self) -> bool:
        return self.environment.strip().lower() in {"production", "prod", "staging"}

    @property
    def telegram_configured(self) -> bool:
        return bool(self.telegram_bot_token and self.telegram_chat_id)

    @property
    def telegram_pilot_assets(self) -> set[str]:
        return {"BTC", "HYPE"} & {
            asset.strip().upper() for asset in self.telegram_priority_assets.split(",")
        }

    @property
    def has_openai(self) -> bool:
        return bool(self.openai_api_key)

    @property
    def has_deepseek(self) -> bool:
        return bool(self.deepseek_api_key)


settings = Settings()
