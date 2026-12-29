"""Settings. Spring equivalent: @ConfigurationProperties.

Each field is read from an environment variable with the same name, then from .env,
then from the default below. A field without a default is required.
"""

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # .env may also hold values meant for other tools, so unknown names are ignored.
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+psycopg://clinic:clinic@localhost:5433/clinic"

    # Signs login tokens. Required, so the app can't start with a known secret.
    jwt_secret: str = Field(min_length=32)
    access_token_minutes: int = 30

    # Websites whose pages may call this API from a browser, written as a JSON list.
    # The default is where Vite, the frontend's development server, runs.
    cors_origins: list[str] = ["http://localhost:5173"]

    # The defaults send to Mailpit, which runs in Docker Compose.
    smtp_host: str = "localhost"
    smtp_port: int = 1025
    email_from: str = "clinic@example.com"
    # Real providers need a login. Mailpit doesn't, so this is empty by default.
    smtp_user: str = ""
    smtp_password: str = ""


settings = Settings()
