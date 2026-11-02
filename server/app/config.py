"""Cấu hình server, đọc từ biến môi trường hoặc file server/.env."""
from functools import lru_cache

from cryptography.fernet import Fernet
from pydantic import Field, ValidationError, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import make_url


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    database_url: str = Field(min_length=1)
    jwt_secret_key: str = Field(min_length=32)
    jwt_expire_minutes: int = Field(default=480, gt=0)
    cccd_fernet_key: str
    cccd_hmac_key: str = Field(min_length=32)
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    # Để trống MQTT_HOST thì server chạy không có MQTT
    mqtt_host: str = ""
    mqtt_port: int = 1883
    mqtt_user: str = ""
    mqtt_password: str = ""
    # Trên broker dùng chung, chỉ xử lý thiết bị có DEVICE_ID bắt đầu bằng tiền tố này,
    # để không trả lời nhầm thiết bị của người khác. Để trống thì xử lý mọi thiết bị.
    mqtt_device_id_prefix: str = ""

    @field_validator("database_url")
    @classmethod
    def use_psycopg_driver(cls, value: str) -> str:
        url = make_url(value)
        if url.drivername == "postgresql":
            url = url.set(drivername="postgresql+psycopg")
        return url.render_as_string(hide_password=False)

    @field_validator("cccd_fernet_key")
    @classmethod
    def must_be_valid_fernet_key(cls, value: str) -> str:
        Fernet(value)
        return value

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    """Trả về cấu hình, dừng server với thông báo rõ ràng nếu cấu hình sai.

    Chỉ in tên biến, không in giá trị, để bí mật không lọt vào log.
    """
    try:
        return Settings()
    except ValidationError as exc:
        names = sorted({str(error["loc"][0]).upper() for error in exc.errors()})
        raise SystemExit(
            "Thieu hoac sai cau hinh: " + ", ".join(names) + ". Xem server/.env.example."
        ) from None
