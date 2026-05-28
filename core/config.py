from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")

    openai_api_key: str = ""
    anthropic_api_key: str = ""
    default_model: str = "gpt-4o-mini"

    # Retry config
    max_retries: int = 3
    retry_base_delay_s: float = 1.0

    # State persistence
    state_backend: str = "memory"  # "memory" | "redis" | "sqlite"
    redis_url: str = "redis://localhost:6379"
    sqlite_path: str = "/tmp/agent_state.db"

    # Execution limits
    max_parallel_agents: int = 5
    agent_timeout_s: float = 60.0

    log_level: str = "INFO"
    log_format: str = "json"


settings = Settings()
