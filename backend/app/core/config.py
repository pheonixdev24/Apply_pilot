from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="APPLYPILOT_", env_file=".env", extra="ignore")

    database_url: str = "sqlite:///./applypilot.db"
    storage_dir: Path = Path("../storage")
    max_upload_mb: int = 5
    cors_origins: str = "http://localhost:5173"

    @property
    def resumes_dir(self) -> Path:
        return self.storage_dir / "resumes"

    @property
    def generated_resumes_dir(self) -> Path:
        return self.storage_dir / "generated_resumes"

    @property
    def logs_dir(self) -> Path:
        return self.storage_dir / "logs"

    @property
    def browser_profile_dir(self) -> Path:
        return self.storage_dir / "browser_profile"

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_mb * 1024 * 1024

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


settings = Settings()
