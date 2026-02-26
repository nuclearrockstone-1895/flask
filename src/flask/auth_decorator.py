"""
自定义认证装饰器模块

提供 @auth 装饰器用于实现：
1. 用户名/密码登录验证
2. IP地址限流（N次失败后禁止M分钟）

使用示例:
    from flask.auth_decorator import auth

    @app.route('/api/protected')
    @auth(max_attempts=5, block_minutes=15)
    def protected_endpoint():
        return {'message': 'Access granted', 'user': g.user}
"""

import functools
import sqlite3
import time
from dataclasses import dataclass, field
from typing import Callable, Dict, Optional

from flask import g, jsonify, request
from werkzeug.security import check_password_hash


# ============================================================================
# IP限流管理器（内存实现）
# ============================================================================

@dataclass
class RateLimitEntry:
    """IP限流记录条目"""
    failure_count: int = 0
    last_attempt_time: float = field(default_factory=time.time)
    blocked_until: Optional[float] = None


class IPRateLimiter:
    """
    IP地址限流管理器

    使用内存字典实现，无需第三方库
    """

    def __init__(self):
        # 存储IP限流状态: {ip_address: RateLimitEntry}
        self._storage: Dict[str, RateLimitEntry] = {}

    def is_blocked(self, ip: str, block_minutes: int) -> tuple[bool, Optional[int]]:
        """
        检查IP是否被禁止访问

        Args:
            ip: IP地址
            block_minutes: 禁止时长（分钟）

        Returns:
            (是否被禁止, 剩余禁止秒数)
        """
        entry = self._storage.get(ip)
        if entry is None:
            return False, None

        current_time = time.time()

        # 检查是否处于禁止期
        if entry.blocked_until is not None:
            if current_time < entry.blocked_until:
                remaining = int(entry.blocked_until - current_time)
                return True, remaining
            else:
                # 禁止期已过，重置记录
                del self._storage[ip]
                return False, None

        return False, None

    def record_failure(self, ip: str, max_attempts: int, block_minutes: int) -> tuple[bool, Optional[int]]:
        """
        记录一次登录失败

        Args:
            ip: IP地址
            max_attempts: 最大尝试次数
            block_minutes: 禁止时长（分钟）

        Returns:
            (是否触发禁止, 禁止秒数)
        """
        current_time = time.time()

        if ip not in self._storage:
            self._storage[ip] = RateLimitEntry()

        entry = self._storage[ip]
        entry.failure_count += 1
        entry.last_attempt_time = current_time

        # 检查是否达到最大尝试次数
        if entry.failure_count >= max_attempts:
            block_seconds = block_minutes * 60
            entry.blocked_until = current_time + block_seconds
            return True, block_seconds

        return False, None

    def record_success(self, ip: str) -> None:
        """
        记录一次登录成功，清除该IP的失败记录

        Args:
            ip: IP地址
        """
        if ip in self._storage:
            del self._storage[ip]

    def get_remaining_attempts(self, ip: str, max_attempts: int) -> int:
        """
        获取剩余可尝试次数

        Args:
            ip: IP地址
            max_attempts: 最大尝试次数

        Returns:
            剩余尝试次数
        """
        entry = self._storage.get(ip)
        if entry is None:
            return max_attempts
        return max(0, max_attempts - entry.failure_count)


# 全局限流管理器实例
_rate_limiter = IPRateLimiter()


# ============================================================================
# 数据库操作
# ============================================================================

class AuthDB:
    """用户认证数据库操作类"""

    def __init__(self, db_path: str = "auth_demo.db"):
        self.db_path = db_path

    def get_connection(self) -> sqlite3.Connection:
        """获取数据库连接"""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def verify_user(self, username: str, password: str) -> tuple[bool, Optional[dict]]:
        """
        验证用户名和密码

        Args:
            username: 用户名
            password: 密码

        Returns:
            (验证是否成功, 用户信息字典)
        """
        conn = self.get_connection()
        try:
            cursor = conn.execute(
                "SELECT id, username, password FROM users WHERE username = ?",
                (username,)
            )
            user = cursor.fetchone()

            if user is None:
                return False, None

            if not check_password_hash(user["password"], password):
                return False, None

            return True, {
                "id": user["id"],
                "username": user["username"]
            }
        finally:
            conn.close()


# ============================================================================
# 认证装饰器
# ============================================================================

def auth(
    max_attempts: int = 5,
    block_minutes: int = 15,
    db_path: str = "auth_demo.db"
):
    """
    自定义认证装饰器

    功能：
    1. 验证HTTP Basic Auth用户名和密码
    2. 对同一IP进行限流：N次失败后禁止M分钟

    Args:
        max_attempts: 最大尝试次数N（默认5次）
        block_minutes: 禁止时长M分钟（默认15分钟）
        db_path: 数据库路径

    Usage:
        @app.route('/api/protected')
        @auth(max_attempts=3, block_minutes=10)
        def protected_route():
            return {'message': 'Access granted'}
    """

    def decorator(func: Callable) -> Callable:
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            # 获取客户端IP
            ip = request.headers.get('X-Forwarded-For', request.remote_addr)
            if ip and ',' in ip:
                ip = ip.split(',')[0].strip()

            # 检查IP是否被禁止
            is_blocked, remaining_seconds = _rate_limiter.is_blocked(ip, block_minutes)
            if is_blocked:
                remaining_minutes = remaining_seconds // 60 + 1
                return jsonify({
                    "error": "Access denied",
                    "message": f"Too many failed attempts. Please try again after {remaining_minutes} minutes.",
                    "retry_after": remaining_seconds
                }), 429

            # 获取Basic Auth凭据
            auth_header = request.headers.get('Authorization')
            if not auth_header:
                return jsonify({
                    "error": "Unauthorized",
                    "message": "Missing Authorization header"
                }), 401

            # 解析Basic Auth
            try:
                from base64 import b64decode
                auth_type, auth_string = auth_header.split(' ', 1)
                if auth_type.lower() != 'basic':
                    raise ValueError("Invalid auth type")
                decoded = b64decode(auth_string).decode('utf-8')
                username, password = decoded.split(':', 1)
            except Exception:
                return jsonify({
                    "error": "Unauthorized",
                    "message": "Invalid Authorization header format"
                }), 401

            # 验证用户名密码
            auth_db = AuthDB(db_path)
            is_valid, user_info = auth_db.verify_user(username, password)

            if not is_valid:
                # 记录失败
                blocked, block_secs = _rate_limiter.record_failure(ip, max_attempts, block_minutes)
                remaining = _rate_limiter.get_remaining_attempts(ip, max_attempts)

                if blocked:
                    return jsonify({
                        "error": "Access denied",
                        "message": f"Too many failed attempts. Account locked for {block_minutes} minutes.",
                        "retry_after": block_secs
                    }), 429

                return jsonify({
                    "error": "Unauthorized",
                    "message": "Invalid username or password",
                    "remaining_attempts": remaining
                }), 401

            # 登录成功，清除失败记录
            _rate_limiter.record_success(ip)

            # 将用户信息存入g对象
            g.user = user_info
            g.client_ip = ip

            return func(*args, **kwargs)

        return wrapper
    return decorator


# ============================================================================
# 辅助函数
# ============================================================================

def get_rate_limit_status(ip: str, max_attempts: int = 5) -> dict:
    """
    获取IP的限流状态

    Args:
        ip: IP地址
        max_attempts: 最大尝试次数

    Returns:
        限流状态信息
    """
    entry = _rate_limiter._storage.get(ip)
    if entry is None:
        return {
            "ip": ip,
            "failure_count": 0,
            "remaining_attempts": max_attempts,
            "is_blocked": False
        }

    current_time = time.time()
    is_blocked = entry.blocked_until is not None and current_time < entry.blocked_until

    return {
        "ip": ip,
        "failure_count": entry.failure_count,
        "remaining_attempts": max(0, max_attempts - entry.failure_count),
        "is_blocked": is_blocked,
        "blocked_until": entry.blocked_until if is_blocked else None
    }


def clear_rate_limit(ip: Optional[str] = None) -> None:
    """
    清除限流记录

    Args:
        ip: 指定IP，为None则清除所有
    """
    global _rate_limiter
    if ip is None:
        _rate_limiter._storage.clear()
    elif ip in _rate_limiter._storage:
        del _rate_limiter._storage[ip]
