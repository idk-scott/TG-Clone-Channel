import os
from dataclasses import dataclass, field


@dataclass
class TelegramConfig:
    api_id: int = 0
    api_hash: str = ""
    phone_number: str = ""
    session_name: str = "bot_cloner_session"


@dataclass
class CopyConfig:
    order: str = "oldest_first"
    delay_between_messages: float = 2.0
    max_messages: int = 0
    copy_media: bool = True
    copy_text: bool = True
    preserve_formatting: bool = True


@dataclass
class DatabaseConfig:
    db_path: str = "copied_messages.db"


@dataclass
class AppConfig:
    telegram: TelegramConfig = field(default_factory=TelegramConfig)
    copy: CopyConfig = field(default_factory=CopyConfig)
    database: DatabaseConfig = field(default_factory=DatabaseConfig)

    @classmethod
    def from_env(cls) -> "AppConfig":
        config = cls()
        if os.getenv("API_ID"):
            config.telegram.api_id = int(os.getenv("API_ID", "0"))
        if os.getenv("API_HASH"):
            config.telegram.api_hash = os.getenv("API_HASH", "")
        if os.getenv("PHONE_NUMBER"):
            config.telegram.phone_number = os.getenv("PHONE_NUMBER", "")
        return config


config = AppConfig()

