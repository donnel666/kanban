"""应用配置模块

支持多环境配置：
- .env.development - 开发环境
- .env.production - 生产环境
- .env - 本地覆盖（优先级最高）
"""

import os
from pathlib import Path
from typing import Literal

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


# 获取当前环境
ENV = os.getenv("ENV", "development")


def get_env_file() -> str | list[str]:
    """根据环境获取配置文件"""
    env_files = []
    # 基础环境配置
    if ENV == "production":
        env_files.append(".env.production")
    else:
        env_files.append(".env.development")
    # 本地覆盖配置（如果存在）
    if os.path.exists(".env"):
        env_files.append(".env")
    return env_files


class Settings(BaseSettings):
    """应用配置类"""

    model_config = SettingsConfigDict(
        env_file=get_env_file(),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # 应用基础配置
    APP_NAME: str = "Kanban API"
    APP_VERSION: str = "0.1.0"
    DEBUG: bool = True

    # 服务器配置
    HOST: str = "0.0.0.0"
    PORT: int = 8000

    # 数据库配置
    DATABASE_URL: str = "sqlite://data/kanban.db"

    # CORS 配置
    CORS_ORIGINS: list[str] = ["http://localhost:5173", "http://127.0.0.1:5173"]

    # JWT 配置
    SECRET_KEY: str = "kanban-secret-key-please-change-in-production"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 1440  # 24小时
    ACCESS_TOKEN_REMEMBER_MINUTES: int = 43200  # 30天，保持登录
    AVATAR_MAX_SIZE: int = 2 * 1024 * 1024  # 头像最大2MB

    # 团队配置
    MAX_TEAM_MEMBERS: int = 100
    USER_SEARCH_LIMIT: int = 20

    # 文件上传配置
    MAX_UPLOAD_FILE_SIZE: int = 10 * 1024 * 1024  # 最大上传文件大小（默认10MB）
    MAX_IMAGES_PER_TASK: int = 20  # 每个任务最多图片数
    MAX_ATTACHMENTS_PER_COMMENT: int = 10  # 每个评论最多附件数
    SIGNED_URL_EXPIRE_SECONDS: int = 8 * 3600  # 签名URL有效期（默认8小时）

    # 日志配置
    LOG_LEVEL: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "DEBUG"
    LOG_FORMAT: Literal["standard", "json"] = "standard"

    # 不安全的默认密钥列表（用于启动检查）
    _INSECURE_SECRET_KEYS: set[str] = {
        "kanban-secret-key-please-change-in-production",
        "dev-secret-key-not-for-production",
        "CHANGE_THIS_TO_A_STRONG_SECRET_KEY",
    }

    @model_validator(mode="after")
    def validate_secret_key_in_production(self) -> "Settings":
        """验证生产环境的密钥安全性"""
        if not self.DEBUG and self.SECRET_KEY in self._INSECURE_SECRET_KEYS:
            raise ValueError(
                "生产环境禁止使用默认的 SECRET_KEY！"
                "请设置环境变量 SECRET_KEY 为一个强随机密钥。"
            )
        return self


# 获取项目根目录
BASE_DIR = Path(__file__).resolve().parent.parent.parent

# 全局配置实例
settings = Settings()

# 静态资源目录
STATIC_DIR = BASE_DIR / "static"
AVATAR_DIR = STATIC_DIR / "avatars"

# Tortoise ORM 配置
TORTOISE_ORM = {
    "connections": {
        "default": f"sqlite://{BASE_DIR / 'data' / 'kanban.db'}"
    },
    "apps": {
        "models": {
            "models": ["app.models"],
            "default_connection": "default",
        },
    },
}
