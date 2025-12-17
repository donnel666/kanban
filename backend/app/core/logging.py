"""结构化日志配置模块

提供统一的日志配置和JSON格式输出支持。
"""

import json
import logging
import sys
from datetime import datetime, timezone
from typing import Any

from app.core.config import settings


class JsonFormatter(logging.Formatter):
    """JSON格式日志格式化器"""

    def format(self, record: logging.LogRecord) -> str:
        """将日志记录格式化为JSON字符串"""
        log_data: dict[str, Any] = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }

        # 添加位置信息
        if record.pathname:
            log_data["location"] = {
                "file": record.pathname,
                "line": record.lineno,
                "function": record.funcName,
            }

        # 添加异常信息
        if record.exc_info:
            log_data["exception"] = self.formatException(record.exc_info)

        # 添加额外字段
        if hasattr(record, "extra_fields"):
            log_data["extra"] = record.extra_fields

        return json.dumps(log_data, ensure_ascii=False, default=str)


class StandardFormatter(logging.Formatter):
    """标准格式日志格式化器"""

    def __init__(self):
        fmt = "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s"
        super().__init__(fmt, datefmt="%Y-%m-%d %H:%M:%S")


class StructuredLogger(logging.Logger):
    """支持结构化日志的Logger"""

    def _log_with_extra(
        self,
        level: int,
        msg: str,
        args: tuple[Any, ...] = (),
        exc_info: Any = None,
        extra: dict[str, Any] | None = None,
        **kwargs: Any,
    ) -> None:
        """带额外字段的日志记录"""
        if extra is None:
            extra = {}
        extra["extra_fields"] = kwargs
        super()._log(level, msg, args, exc_info=exc_info, extra=extra)

    def info_with(self, msg: str, **kwargs: Any) -> None:
        """带额外字段的INFO日志"""
        self._log_with_extra(logging.INFO, msg, **kwargs)

    def debug_with(self, msg: str, **kwargs: Any) -> None:
        """带额外字段的DEBUG日志"""
        self._log_with_extra(logging.DEBUG, msg, **kwargs)

    def warning_with(self, msg: str, **kwargs: Any) -> None:
        """带额外字段的WARNING日志"""
        self._log_with_extra(logging.WARNING, msg, **kwargs)

    def error_with(self, msg: str, **kwargs: Any) -> None:
        """带额外字段的ERROR日志"""
        self._log_with_extra(logging.ERROR, msg, **kwargs)


# 设置自定义Logger类
logging.setLoggerClass(StructuredLogger)


def setup_logging(
    json_format: bool | None = None,
    log_level: str | None = None,
) -> None:
    """配置应用日志
    
    Args:
        json_format: 是否使用JSON格式，None则根据DEBUG配置自动决定
        log_level: 日志级别，None则根据DEBUG配置自动决定
    """
    # 决定是否使用JSON格式（生产环境使用JSON，开发环境使用标准格式）
    if json_format is None:
        json_format = not settings.DEBUG

    # 决定日志级别
    if log_level is None:
        log_level = "DEBUG" if settings.DEBUG else "INFO"

    # 获取根日志器
    root_logger = logging.getLogger()
    root_logger.setLevel(getattr(logging, log_level.upper()))

    # 清除现有处理器
    root_logger.handlers.clear()

    # 创建控制台处理器
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(getattr(logging, log_level.upper()))

    # 设置格式化器
    if json_format:
        formatter = JsonFormatter()
    else:
        formatter = StandardFormatter()

    console_handler.setFormatter(formatter)
    root_logger.addHandler(console_handler)

    # 设置第三方库日志级别
    logging.getLogger("uvicorn").setLevel(logging.INFO)
    logging.getLogger("uvicorn.access").setLevel(logging.WARNING)
    logging.getLogger("tortoise").setLevel(logging.WARNING)


def get_logger(name: str) -> StructuredLogger:
    """获取结构化日志器
    
    Args:
        name: 日志器名称，通常使用 __name__
        
    Returns:
        结构化日志器实例
        
    Note:
        类型忽略是安全的，因为通过 logging.setLoggerClass(StructuredLogger)
        已将默认 Logger 类设置为 StructuredLogger
    """
    return logging.getLogger(name)  # type: ignore[return-value]
