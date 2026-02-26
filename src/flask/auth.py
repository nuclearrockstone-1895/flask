import functools
import hashlib
import json
import time
import sqlite3
from threading import Lock
from typing import Callable, Optional

from .globals import request
from .helpers import make_response


login_attempts: dict[str, dict] = {}
lock = Lock()


def hash_password(password: str) -> str:
    return hashlib.sha256(password.encode("utf-8")).hexdigest()


def check_password(stored_password: str, provided_password: str) -> bool:
    return stored_password == hash_password(provided_password)


def is_ip_blocked(ip: str, max_attempts: int, block_minutes: int) -> tuple[bool, int]:
    with lock:
        if ip not in login_attempts:
            return False, 0

        data = login_attempts[ip]
        now = time.time()
        window_start = now - block_minutes * 60

        attempts = [t for t in data["attempts"] if t > window_start]
        data["attempts"] = attempts

        if len(attempts) >= max_attempts:
            remaining = int((attempts[0] + block_minutes * 60) - now)
            if remaining > 0:
                return True, remaining
            else:
                data["attempts"] = []
                return False, 0

        return False, 0


def record_attempt(ip: str) -> None:
    with lock:
        if ip not in login_attempts:
            login_attempts[ip] = {"attempts": []}

        login_attempts[ip]["attempts"].append(time.time())


def clear_attempts(ip: str) -> None:
    with lock:
        if ip in login_attempts:
            del login_attempts[ip]


def verify_credentials(db_path: str, username: str, password: str) -> bool:
    try:
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        cursor.execute(
            "SELECT password FROM users WHERE username = ?", (username,)
        )
        result = cursor.fetchone()
        conn.close()

        if result is None:
            return False

        stored_password = result[0]
        return check_password(stored_password, password)
    except Exception:
        return False


def _make_json_response(data: dict, status_code: int, headers: dict = None):
    response = make_response(
        (json.dumps(data), status_code, {"Content-Type": "application/json"})
    )
    if headers:
        for key, value in headers.items():
            response.headers[key] = value
    return response


def auth(
    db_path: str,
    max_attempts: int = 5,
    block_minutes: int = 15,
    realm: str = "Protected Area",
) -> Callable:
    def decorator(f: Callable) -> Callable:
        @functools.wraps(f)
        def decorated_function(*args, **kwargs):
            ip = request.remote_addr

            blocked, remaining = is_ip_blocked(ip, max_attempts, block_minutes)
            if blocked:
                record_attempt(ip)
                return _make_json_response(
                    {
                        "error": "rate_limited",
                        "message": f"Too many attempts. Please try again in {remaining // 60 + 1} minutes.",
                        "retry_after": remaining
                    },
                    429
                )

            auth_header = request.authorization
            if not auth_header or not auth_header.username or not auth_header.password:
                record_attempt(ip)
                return _make_json_response(
                    {
                        "error": "auth_required",
                        "message": "Authentication required"
                    },
                    401,
                    {"WWW-Authenticate": f'Basic realm="{realm}"'}
                )

            username = auth_header.username
            password = auth_header.password

            if verify_credentials(db_path, username, password):
                clear_attempts(ip)
                return f(*args, **kwargs)
            else:
                record_attempt(ip)
                return _make_json_response(
                    {
                        "error": "invalid_credentials",
                        "message": "Invalid username or password"
                    },
                    401,
                    {"WWW-Authenticate": f'Basic realm="{realm}"'}
                )

        return decorated_function

    return decorator
