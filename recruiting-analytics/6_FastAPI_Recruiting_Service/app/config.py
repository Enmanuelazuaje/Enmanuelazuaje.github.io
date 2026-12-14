"""Typed configuration.

Settings are a Pydantic model rather than scattered os.getenv calls, so a
missing or malformed value fails at startup with a clear message instead of at
2am when the code path finally runs. Same instinct as a source freshness test
in a warehouse: break loudly and early.
"""

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "sqlite:///./recruiting.db"
    app_name: str = "Recruiting Service"
    # Vacancies below this many days to fill are considered "fast" by the
    # business. Configurable because the threshold is a business decision,
    # not a technical one.
    fast_fill_threshold_days: int = 14


settings = Settings()
