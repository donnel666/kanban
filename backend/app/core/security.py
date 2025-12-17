"""安全相关工具：密码哈希和JWT"""

import base64
import hashlib
import hmac
import time
from datetime import datetime, timedelta, timezone

import bcrypt
from jose import JWTError, jwt

from app.core.config import settings


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """验证密码"""
    return bcrypt.checkpw(
        plain_password.encode("utf-8"),
        hashed_password.encode("utf-8")
    )


def get_password_hash(password: str) -> str:
    """生成密码哈希"""
    salt = bcrypt.gensalt()
    return bcrypt.hashpw(password.encode("utf-8"), salt).decode("utf-8")


def create_access_token(data: dict, expires_delta: timedelta | None = None) -> str:
    """创建JWT访问令牌"""
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.now(timezone.utc) + expires_delta
    else:
        expire = datetime.now(timezone.utc) + timedelta(
            minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES
        )
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(
        to_encode, settings.SECRET_KEY, algorithm=settings.ALGORITHM
    )
    return encoded_jwt


class TokenError(Exception):
    """Token错误基类"""
    pass


class TokenExpiredError(TokenError):
    """Token过期错误"""
    pass


class TokenInvalidError(TokenError):
    """Token无效错误"""
    pass


def decode_access_token(token: str) -> dict:
    """解码JWT令牌，返回payload或抛出TokenError"""
    try:
        payload = jwt.decode(
            token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM]
        )
        return payload
    except jwt.ExpiredSignatureError:
        raise TokenExpiredError("Token已过期")
    except JWTError:
        raise TokenInvalidError("无效的Token")


# ==================== 资源签名 URL ====================


def generate_signed_url_token(resource_type: str, resource_id: int, user_id: int) -> tuple[str, int]:
    """
    生成资源访问签名 token

    Args:
        resource_type: 资源类型 (image/attachment)
        resource_id: 资源 ID
        user_id: 用户 ID

    Returns:
        (签名 token 字符串, 过期时间戳)
    """
    expire_timestamp = int(time.time()) + settings.SIGNED_URL_EXPIRE_SECONDS
    # 构建签名数据（不包含密钥，密钥用于 HMAC）
    message = f"{resource_type}:{resource_id}:{user_id}:{expire_timestamp}"
    # 使用 HMAC-SHA256 生成签名（密码学最佳实践）
    signature = hmac.new(
        settings.SECRET_KEY.encode(),
        message.encode(),
        hashlib.sha256
    ).hexdigest()
    # Base64编码payload以隐藏user_id
    payload = base64.urlsafe_b64encode(f"{expire_timestamp}:{user_id}".encode()).decode()
    return f"{payload}.{signature}", expire_timestamp


def verify_signed_url_token(
    token: str, resource_type: str, resource_id: int
) -> int | None:
    """
    验证资源访问签名 token

    Args:
        token: 签名 token
        resource_type: 资源类型
        resource_id: 资源 ID

    Returns:
        验证成功返回 user_id，失败返回 None
    """
    try:
        parts = token.split(".")
        if len(parts) != 2:
            return None

        payload_b64, signature = parts
        # 解码Base64 payload
        payload = base64.urlsafe_b64decode(payload_b64.encode()).decode()
        payload_parts = payload.split(":")
        if len(payload_parts) != 2:
            return None

        expire_timestamp = int(payload_parts[0])
        user_id = int(payload_parts[1])

        # 检查是否过期（使用整数比较保证精度一致）
        if int(time.time()) > expire_timestamp:
            return None

        # 验证签名（使用 HMAC-SHA256 和常量时间比较防止时序攻击）
        message = f"{resource_type}:{resource_id}:{user_id}:{expire_timestamp}"
        expected_signature = hmac.new(
            settings.SECRET_KEY.encode(),
            message.encode(),
            hashlib.sha256
        ).hexdigest()

        if not hmac.compare_digest(signature, expected_signature):
            return None

        return user_id
    except (ValueError, IndexError, base64.binascii.Error):
        return None
