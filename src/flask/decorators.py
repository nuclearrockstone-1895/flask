from __future__ import annotations

import functools
import time
import typing as t

from .globals import g
from .globals import request
from .globals import session
from .json import jsonify

if t.TYPE_CHECKING:
    from .wrappers import Response


_login_attempts: dict[str, dict[str, float]] = {}
_block_list: dict[str, dict[str, float]] = {}


def auth(max_attempts: int = 5, block_minutes: int = 15) -> t.Callable:
    """
    自定义路由装饰器，用于实现请求鉴权
    
    参数:
        max_attempts: 同一IP地址最大尝试次数，默认5次
        block_minutes: 超过最大尝试次数后禁止登录的分钟数，默认15分钟
    
    使用方式:
        @app.route('/protected')
        @auth(max_attempts=3, block_minutes=10)
        def protected():
            return "认证成功"
    
    请求头需要包含:
        X-Username: 用户名
        X-Password: 密码
    """
    def decorator(view: t.Callable) -> t.Callable:
        @functools.wraps(view)
        def wrapped_view(*args: t.Any, **kwargs: t.Any) -> Response:
            client_ip = _get_client_ip()
            
            if _is_blocked(client_ip):
                remaining_time = _get_remaining_block_time(client_ip)
                return jsonify({
                    'error': 'IP已被暂时禁止访问',
                    'message': f'请在 {remaining_time:.0f} 秒后重试',
                    'code': 429
                }), 429
            
            username = request.headers.get('X-Username')
            password = request.headers.get('X-Password')
            
            if not username or not password:
                return jsonify({
                    'error': '缺少认证信息',
                    'message': '请在请求头中提供 X-Username 和 X-Password',
                    'code': 401
                }), 401
            
            user = _authenticate_user(username, password)
            
            if user is None:
                _record_failed_attempt(client_ip)
                current_attempts = _get_attempt_count(client_ip)
                remaining_attempts = max_attempts - current_attempts
                
                if remaining_attempts <= 0:
                    _block_ip(client_ip, block_minutes)
                    return jsonify({
                        'error': '登录尝试次数过多',
                        'message': f'IP已被禁止访问 {block_minutes} 分钟',
                        'code': 429
                    }), 429
                
                return jsonify({
                    'error': '认证失败',
                    'message': f'用户名或密码错误，剩余尝试次数: {remaining_attempts}',
                    'code': 401
                }), 401
            
            _clear_attempts(client_ip)
            g.current_user = user
            session['user_id'] = user['id']
            
            return view(*args, **kwargs)
        
        return wrapped_view
    return decorator


def _get_client_ip() -> str:
    """获取客户端IP地址"""
    if request.headers.get('X-Forwarded-For'):
        return request.headers.get('X-Forwarded-For').split(',')[0].strip()
    return request.remote_addr or '127.0.0.1'


def _is_blocked(ip: str) -> bool:
    """检查IP是否被封禁"""
    if ip not in _block_list:
        return False
    
    block_info = _block_list[ip]
    current_time = time.time()
    
    if current_time > block_info['until']:
        del _block_list[ip]
        return False
    
    return True


def _get_remaining_block_time(ip: str) -> float:
    """获取IP剩余封禁时间（秒）"""
    if ip not in _block_list:
        return 0
    
    block_info = _block_list[ip]
    remaining = block_info['until'] - time.time()
    return max(0, remaining)


def _block_ip(ip: str, minutes: int) -> None:
    """封禁IP地址"""
    _block_list[ip] = {
        'until': time.time() + (minutes * 60),
        'blocked_at': time.time()
    }
    
    if ip in _login_attempts:
        del _login_attempts[ip]


def _record_failed_attempt(ip: str) -> None:
    """记录失败的登录尝试"""
    current_time = time.time()
    
    if ip not in _login_attempts:
        _login_attempts[ip] = {
            'count': 0,
            'first_attempt': current_time,
            'last_attempt': current_time
        }
    
    _login_attempts[ip]['count'] += 1
    _login_attempts[ip]['last_attempt'] = current_time


def _get_attempt_count(ip: str) -> int:
    """获取IP的尝试次数"""
    if ip not in _login_attempts:
        return 0
    return int(_login_attempts[ip]['count'])


def _clear_attempts(ip: str) -> None:
    """清除IP的尝试记录"""
    if ip in _login_attempts:
        del _login_attempts[ip]


def _authenticate_user(username: str, password: str) -> dict[str, t.Any] | None:
    """
    验证用户身份
    从数据库中查询用户并验证密码
    需要在应用中配置数据库连接
    """
    from werkzeug.security import check_password_hash
    
    try:
        db = _get_db()
        if db is None:
            return None
        user = db.execute(
            'SELECT * FROM user WHERE username = ?', (username,)
        ).fetchone()
        
        if user is None:
            return None
        
        if check_password_hash(user['password'], password):
            return dict(user)
        
        return None
    except Exception:
        return None


def _get_db() -> t.Any:
    """获取数据库连接，需要应用配置"""
    try:
        from .globals import current_app
        if 'db' not in g:
            if 'DATABASE' not in current_app.config:
                return None
            import sqlite3
            g.db = sqlite3.connect(
                current_app.config['DATABASE'],
                detect_types=sqlite3.PARSE_DECLTYPES
            )
            g.db.row_factory = sqlite3.Row
        return g.db
    except Exception:
        return None


def get_block_status() -> dict[str, t.Any]:
    """获取当前封禁状态（用于调试）"""
    return {
        'blocked_ips': list(_block_list.keys()),
        'login_attempts': {
            ip: int(info['count']) for ip, info in _login_attempts.items()
        }
    }


def clear_all_blocks() -> None:
    """清除所有封禁和尝试记录（用于测试）"""
    global _login_attempts, _block_list
    _login_attempts = {}
    _block_list = {}


def set_auth_db_getter(getter_func: t.Callable[[], t.Any]) -> None:
    """
    设置自定义的数据库获取函数
    
    使用方式:
        def my_get_db():
            return get_database_connection()
        
        set_auth_db_getter(my_get_db)
    """
    global _get_db
    _get_db = getter_func
