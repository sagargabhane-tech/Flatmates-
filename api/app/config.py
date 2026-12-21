from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    env: str = "dev"  # dev | prod
    database_url: str = "postgresql://postgres:postgres@localhost:5432/flatmate"
    jwt_secret: str = "change-me-in-production"
    jwt_days: int = 30
    cors_origins: str = "http://localhost:3000"

    # Login: "dev" prints the OTP to the API log (and accepts 123456);
    # "firebase" verifies Firebase phone-auth ID tokens.
    auth_mode: str = "dev"
    firebase_project_id: str | None = None

    free_unlocks_per_month: int = 3
    listing_days: int = 30
    max_photos: int = 6

    # Payments: "mock" activates plans instantly (for local testing);
    # "razorpay" creates real orders/subscriptions.
    payments_mode: str = "mock"
    razorpay_key_id: str | None = None
    razorpay_key_secret: str | None = None
    razorpay_webhook_secret: str | None = None

    # Photos: "local" saves to ./uploads; "gcs" uses a Cloud Storage bucket.
    storage_mode: str = "local"
    upload_dir: str = "uploads"
    gcs_bucket: str | None = None
    public_base_url: str = "http://localhost:8000"

    @property
    def cors_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
