from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """集中管理运行配置，优先从环境变量读取。"""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    model_api_url: str = Field(
        default="https://api.siliconflow.cn/v1/chat/completions",
        alias="MODEL_API_URL",
    )
    model_api_key: str = Field(default="", alias="MODEL_API_KEY")
    model_name: str = Field(default="Qwen/Qwen3.5-4B", alias="MODEL_NAME")
    video_base_url: str = Field(default="https://mydomain.com/videos/", alias="VIDEO_BASE_URL")
    video_storage_path: Path = Field(default=Path("/data/videos"), alias="VIDEO_STORAGE_PATH")
    request_timeout: float = Field(default=120.0, alias="REQUEST_TIMEOUT")
    max_tokens: int = Field(default=1024, alias="MAX_TOKENS")
    video_detail: str = Field(default="high", alias="VIDEO_DETAIL")
    video_max_frames: int = Field(default=16, alias="VIDEO_MAX_FRAMES")
    video_fps: float = Field(default=1.0, alias="VIDEO_FPS")
    app_name: str = Field(default="AI Video Understanding Tool", alias="APP_NAME")
    debug: bool = Field(default=False, alias="DEBUG")

    @property
    def normalized_video_base_url(self) -> str:
        """确保视频基地址始终以斜杠结尾，便于安全拼接。"""

        return self.video_base_url.rstrip("/") + "/"


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """缓存配置对象，避免重复读取环境变量。"""

    return Settings()
