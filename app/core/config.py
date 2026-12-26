"""Settings. Spring equivalent: @ConfigurationProperties.

Each field is read from an environment variable with the same name, then from .env,
then from the default below.
"""

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # .env may also hold values meant for other tools, so unknown names are ignored.
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+psycopg://clinic:clinic@localhost:5433/clinic"


settings = Settings()
