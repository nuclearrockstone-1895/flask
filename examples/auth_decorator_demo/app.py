"""
Flask应用Demo - 展示@auth装饰器功能

运行方式:
    1. 初始化数据库: python init_db.py
    2. 启动服务: python app.py
    3. 访问 http://localhost:5000 进行测试
"""

import os
import sys

# 添加src目录到Python路径
project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
src_path = os.path.join(project_root, 'src')
if src_path not in sys.path:
    sys.path.insert(0, src_path)

from flask import Flask, g, jsonify, request, render_template_string
from flask.auth_decorator import auth, get_rate_limit_status, clear_rate_limit

app = Flask(__name__)
app.config['JSON_AS_ASCII'] = False

# 数据库路径
DB_PATH = os.path.join(os.path.dirname(__file__), 'auth_demo.db')

# ============================================================================
# HTML模板
# ============================================================================

INDEX_TEMPLATE = """
<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Flask @auth 装饰器演示</title>
    <style>
        * {
            margin: 0;
            padding: 0;
            box-sizing: border-box;
        }
        body {
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Oxygen, Ubuntu, Cantarell, sans-serif;
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            min-height: 100vh;
            padding: 20px;
        }
        .container {
            max-width: 900px;
            margin: 0 auto;
        }
        h1 {
            color: white;
            text-align: center;
            margin-bottom: 10px;
            font-size: 2.5em;
        }
        .subtitle {
            color: rgba(255,255,255,0.9);
            text-align: center;
            margin-bottom: 30px;
        }
        .card {
            background: white;
            border-radius: 12px;
            padding: 25px;
            margin-bottom: 20px;
            box-shadow: 0 10px 40px rgba(0,0,0,0.2);
        }
        .card h2 {
            color: #333;
            margin-bottom: 15px;
            font-size: 1.3em;
        }
        .test-users {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
            gap: 10px;
            margin-top: 15px;
        }
        .user-card {
            background: #f8f9fa;
            padding: 12px;
            border-radius: 8px;
            border-left: 4px solid #667eea;
        }
        .user-card strong {
            color: #667eea;
        }
        .endpoints {
            display: grid;
            gap: 10px;
        }
        .endpoint {
            display: flex;
            align-items: center;
            padding: 12px;
            background: #f8f9fa;
            border-radius: 8px;
            transition: all 0.3s;
        }
        .endpoint:hover {
            background: #e9ecef;
            transform: translateX(5px);
        }
        .method {
            display: inline-block;
            padding: 4px 10px;
            border-radius: 4px;
            font-size: 0.8em;
            font-weight: bold;
            margin-right: 12px;
            min-width: 60px;
            text-align: center;
        }
        .method.get { background: #28a745; color: white; }
        .method.post { background: #007bff; color: white; }
        .path {
            font-family: monospace;
            color: #333;
            font-weight: 500;
        }
        .auth-badge {
            margin-left: auto;
            padding: 4px 10px;
            border-radius: 12px;
            font-size: 0.75em;
            font-weight: bold;
        }
        .auth-badge.public { background: #d4edda; color: #155724; }
        .auth-badge.protected { background: #f8d7da; color: #721c24; }
        .btn {
            display: inline-block;
            padding: 12px 24px;
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
            text-decoration: none;
            border-radius: 8px;
            border: none;
            cursor: pointer;
            font-size: 1em;
            transition: transform 0.2s, box-shadow 0.2s;
        }
        .btn:hover {
            transform: translateY(-2px);
            box-shadow: 0 5px 20px rgba(102, 126, 234, 0.4);
        }
        .btn-secondary {
            background: #6c757d;
        }
        .btn-danger {
            background: #dc3545;
        }
        .test-area {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(250px, 1fr));
            gap: 15px;
            margin-top: 20px;
        }
        .result-box {
            margin-top: 15px;
            padding: 15px;
            border-radius: 8px;
            font-family: monospace;
            font-size: 0.9em;
            white-space: pre-wrap;
            word-break: break-all;
            display: none;
        }
        .result-box.success {
            background: #d4edda;
            color: #155724;
            border: 1px solid #c3e6cb;
            display: block;
        }
        .result-box.error {
            background: #f8d7da;
            color: #721c24;
            border: 1px solid #f5c6cb;
            display: block;
        }
        .result-box.rate-limited {
            background: #fff3cd;
            color: #856404;
            border: 1px solid #ffeaa7;
            display: block;
        }
        .modal {
            display: none;
            position: fixed;
            top: 0;
            left: 0;
            width: 100%;
            height: 100%;
            background: rgba(0,0,0,0.5);
            z-index: 1000;
            justify-content: center;
            align-items: center;
        }
        .modal.show {
            display: flex;
        }
        .modal-content {
            background: white;
            padding: 30px;
            border-radius: 12px;
            width: 90%;
            max-width: 400px;
            animation: slideIn 0.3s ease;
        }
        @keyframes slideIn {
            from {
                opacity: 0;
                transform: translateY(-50px);
            }
            to {
                opacity: 1;
                transform: translateY(0);
            }
        }
        .modal h3 {
            margin-bottom: 20px;
            color: #333;
        }
        .form-group {
            margin-bottom: 15px;
        }
        .form-group label {
            display: block;
            margin-bottom: 5px;
            color: #555;
            font-weight: 500;
        }
        .form-group input {
            width: 100%;
            padding: 10px;
            border: 2px solid #e0e0e0;
            border-radius: 6px;
            font-size: 1em;
            transition: border-color 0.3s;
        }
        .form-group input:focus {
            outline: none;
            border-color: #667eea;
        }
        .modal-buttons {
            display: flex;
            gap: 10px;
            margin-top: 20px;
        }
        .modal-buttons .btn {
            flex: 1;
        }
        .status-bar {
            display: flex;
            gap: 15px;
            flex-wrap: wrap;
            margin-bottom: 15px;
        }
        .status-item {
            padding: 8px 15px;
            background: #e9ecef;
            border-radius: 20px;
            font-size: 0.85em;
            color: #495057;
        }
        .status-item.active {
            background: #d4edda;
            color: #155724;
        }
        .status-item.blocked {
            background: #f8d7da;
            color: #721c24;
        }
    </style>
</head>
<body>
    <div class="container">
        <h1>🔐 Flask @auth 装饰器演示</h1>
        <p class="subtitle">自定义认证装饰器，支持Basic Auth和IP限流</p>

        <div class="card">
            <h2>📊 当前状态</h2>
            <div class="status-bar">
                <span class="status-item" id="auth-status">未登录</span>
                <span class="status-item" id="rate-status">限流状态: 正常</span>
                <span class="status-item" id="user-display"></span>
            </div>
            <button class="btn btn-secondary" onclick="checkStatus()">🔄 刷新状态</button>
            <button class="btn btn-danger" onclick="clearRateLimit()">🗑️ 清除限流</button>
            <button class="btn" onclick="logout()">🚪 退出登录</button>
        </div>

        <div class="card">
            <h2>🧪 测试接口</h2>
            <div class="test-area">
                <button class="btn" onclick="testPublic()">测试公开接口</button>
                <button class="btn" onclick="openLoginModal('protected')">测试受保护接口</button>
                <button class="btn" onclick="openLoginModal('strict')">测试严格限流接口</button>
                <button class="btn" onclick="openLoginModal('profile')">获取用户信息</button>
            </div>
            <div id="result" class="result-box"></div>
        </div>

        <div class="card">
            <h2>🔑 测试账号</h2>
            <div class="test-users">
                <div class="user-card">
                    <strong>admin</strong><br>
                    密码: admin123
                </div>
                <div class="user-card">
                    <strong>user1</strong><br>
                    密码: password1
                </div>
                <div class="user-card">
                    <strong>user2</strong><br>
                    密码: password2
                </div>
                <div class="user-card">
                    <strong>test</strong><br>
                    密码: test123
                </div>
            </div>
        </div>

        <div class="card">
            <h2>📡 API端点</h2>
            <div class="endpoints">
                <div class="endpoint">
                    <span class="method get">GET</span>
                    <span class="path">/api/public</span>
                    <span class="auth-badge public">公开</span>
                </div>
                <div class="endpoint">
                    <span class="method get">GET</span>
                    <span class="path">/api/protected</span>
                    <span class="auth-badge protected">需认证 (5次/15分)</span>
                </div>
                <div class="endpoint">
                    <span class="method get">GET</span>
                    <span class="path">/api/strict</span>
                    <span class="auth-badge protected">需认证 (3次/10分)</span>
                </div>
                <div class="endpoint">
                    <span class="method get">GET</span>
                    <span class="path">/api/user/profile</span>
                    <span class="auth-badge protected">需认证</span>
                </div>
            </div>
        </div>
    </div>

    <!-- 登录弹窗 -->
    <div id="loginModal" class="modal">
        <div class="modal-content">
            <h3>🔐 请输入账号密码</h3>
            <div class="form-group">
                <label>用户名</label>
                <input type="text" id="username" placeholder="例如: admin" value="admin">
            </div>
            <div class="form-group">
                <label>密码</label>
                <input type="password" id="password" placeholder="例如: admin123" value="admin123">
            </div>
            <div class="modal-buttons">
                <button class="btn" onclick="submitLogin()">登录</button>
                <button class="btn btn-secondary" onclick="closeLoginModal()">取消</button>
            </div>
        </div>
    </div>

    <script>
        let currentEndpoint = '';
        let authHeader = '';

        function openLoginModal(endpoint) {
            currentEndpoint = endpoint;
            document.getElementById('loginModal').classList.add('show');
            document.getElementById('username').focus();
        }

        function closeLoginModal() {
            document.getElementById('loginModal').classList.remove('show');
        }

        function submitLogin() {
            const username = document.getElementById('username').value;
            const password = document.getElementById('password').value;
            
            // 生成Basic Auth头
            authHeader = 'Basic ' + btoa(username + ':' + password);
            
            closeLoginModal();
            
            // 根据端点类型调用不同接口
            switch(currentEndpoint) {
                case 'protected':
                    testProtected();
                    break;
                case 'strict':
                    testStrict();
                    break;
                case 'profile':
                    testProfile();
                    break;
            }
        }

        function showResult(data, type = 'success') {
            const resultBox = document.getElementById('result');
            resultBox.className = 'result-box ' + type;
            resultBox.textContent = JSON.stringify(data, null, 2);
        }

        function showError(message) {
            showResult({ error: message }, 'error');
        }

        async function testPublic() {
            try {
                const response = await fetch('/api/public');
                const data = await response.json();
                showResult(data, 'success');
            } catch (err) {
                showError(err.message);
            }
        }

        async function testProtected() {
            try {
                const response = await fetch('/api/protected', {
                    headers: {
                        'Authorization': authHeader
                    }
                });
                const data = await response.json();
                
                if (response.status === 200) {
                    showResult(data, 'success');
                    updateAuthStatus(true, data.user);
                } else if (response.status === 429) {
                    showResult(data, 'rate-limited');
                    updateRateStatus(true, data.retry_after);
                } else {
                    showResult(data, 'error');
                    updateAuthStatus(false);
                }
            } catch (err) {
                showError(err.message);
            }
        }

        async function testStrict() {
            try {
                const response = await fetch('/api/strict', {
                    headers: {
                        'Authorization': authHeader
                    }
                });
                const data = await response.json();
                
                if (response.status === 200) {
                    showResult(data, 'success');
                    updateAuthStatus(true, data.user);
                } else if (response.status === 429) {
                    showResult(data, 'rate-limited');
                    updateRateStatus(true, data.retry_after);
                } else {
                    showResult(data, 'error');
                    updateAuthStatus(false);
                }
            } catch (err) {
                showError(err.message);
            }
        }

        async function testProfile() {
            try {
                const response = await fetch('/api/user/profile', {
                    headers: {
                        'Authorization': authHeader
                    }
                });
                const data = await response.json();
                
                if (response.status === 200) {
                    showResult(data, 'success');
                    updateAuthStatus(true, data.profile);
                } else if (response.status === 429) {
                    showResult(data, 'rate-limited');
                    updateRateStatus(true, data.retry_after);
                } else {
                    showResult(data, 'error');
                    updateAuthStatus(false);
                }
            } catch (err) {
                showError(err.message);
            }
        }

        async function checkStatus() {
            try {
                const response = await fetch('/api/admin/rate-limit-status');
                const data = await response.json();
                
                if (data.status.is_blocked) {
                    updateRateStatus(true, data.status.blocked_until);
                } else {
                    updateRateStatus(false, null, data.status.remaining_attempts);
                }
                
                showResult(data, 'success');
            } catch (err) {
                showError(err.message);
            }
        }

        async function clearRateLimit() {
            try {
                const response = await fetch('/api/admin/clear-rate-limit', {
                    method: 'POST'
                });
                const data = await response.json();
                showResult(data, 'success');
                updateRateStatus(false, null, 5);
            } catch (err) {
                showError(err.message);
            }
        }

        function updateAuthStatus(isLoggedIn, user = null) {
            const authStatus = document.getElementById('auth-status');
            const userDisplay = document.getElementById('user-display');
            
            if (isLoggedIn && user) {
                authStatus.textContent = '✅ 已登录';
                authStatus.classList.add('active');
                userDisplay.textContent = '用户: ' + user.username;
                userDisplay.style.display = 'inline-block';
            } else {
                authStatus.textContent = '❌ 未登录';
                authStatus.classList.remove('active');
                userDisplay.style.display = 'none';
            }
        }

        function updateRateStatus(isBlocked, retryAfter = null, remaining = null) {
            const rateStatus = document.getElementById('rate-status');
            
            if (isBlocked) {
                rateStatus.textContent = '⛔ 已限流';
                rateStatus.classList.add('blocked');
            } else if (remaining !== null) {
                rateStatus.textContent = `限流状态: 正常 (剩余${remaining}次)`;
                rateStatus.classList.remove('blocked');
            } else {
                rateStatus.textContent = '限流状态: 正常';
                rateStatus.classList.remove('blocked');
            }
        }

        function logout() {
            authHeader = '';
            updateAuthStatus(false);
            showResult({ message: '已退出登录' }, 'success');
        }

        // 监听回车键
        document.getElementById('password').addEventListener('keypress', function(e) {
            if (e.key === 'Enter') {
                submitLogin();
            }
        });

        // 页面加载时检查状态
        checkStatus();
    </script>
</body>
</html>
"""


# ============================================================================
# 路由定义
# ============================================================================

@app.route('/')
def index():
    """首页 - 提供交互式测试界面"""
    return render_template_string(INDEX_TEMPLATE)


@app.route('/api/public')
def public_endpoint():
    """公开接口 - 无需认证"""
    return jsonify({
        "message": "This is a public endpoint",
        "client_ip": request.remote_addr
    })


@app.route('/api/protected')
@auth(max_attempts=5, block_minutes=15, db_path=DB_PATH)
def protected_endpoint():
    """
    受保护接口
    认证方式: HTTP Basic Auth
    限流策略: 5次失败后禁止15分钟
    """
    return jsonify({
        "message": "Access granted to protected resource",
        "user": g.user,
        "client_ip": g.client_ip
    })


@app.route('/api/strict')
@auth(max_attempts=3, block_minutes=10, db_path=DB_PATH)
def strict_protected_endpoint():
    """
    严格保护接口
    认证方式: HTTP Basic Auth
    限流策略: 3次失败后禁止10分钟
    """
    return jsonify({
        "message": "Access granted to strictly protected resource",
        "user": g.user,
        "client_ip": g.client_ip,
        "note": "This endpoint has stricter rate limiting (3 attempts, 10 min block)"
    })


@app.route('/api/user/profile')
@auth(max_attempts=5, block_minutes=15, db_path=DB_PATH)
def user_profile():
    """
    获取当前登录用户信息
    认证方式: HTTP Basic Auth
    """
    return jsonify({
        "message": "User profile retrieved successfully",
        "profile": {
            "id": g.user["id"],
            "username": g.user["username"],
            "client_ip": g.client_ip
        }
    })


@app.route('/api/admin/rate-limit-status')
def rate_limit_status():
    """查看当前IP的限流状态"""
    ip = request.args.get('ip') or request.remote_addr
    status = get_rate_limit_status(ip, max_attempts=5)
    return jsonify({
        "message": "Rate limit status",
        "status": status
    })


@app.route('/api/admin/clear-rate-limit', methods=['POST'])
def clear_rate_limit_endpoint():
    """清除限流记录"""
    ip = None
    if request.is_json and request.json:
        ip = request.json.get('ip')
    clear_rate_limit(ip)

    if ip:
        return jsonify({
            "message": f"Rate limit cleared for IP: {ip}"
        })
    else:
        return jsonify({
            "message": "All rate limit records cleared"
        })


# ============================================================================
# 错误处理
# ============================================================================

@app.errorhandler(404)
def not_found(error):
    return jsonify({
        "error": "Not Found",
        "message": "The requested resource was not found"
    }), 404


@app.errorhandler(500)
def internal_error(error):
    return jsonify({
        "error": "Internal Server Error",
        "message": "An unexpected error occurred"
    }), 500


# ============================================================================
# 启动应用
# ============================================================================

if __name__ == '__main__':
    print("=" * 60)
    print("Flask @auth Decorator Demo")
    print("=" * 60)
    print("\nOpen your browser and navigate to:")
    print("  http://localhost:5000")
    print("\nTest credentials:")
    print("  admin / admin123")
    print("  user1 / password1")
    print("  user2 / password2")
    print("  test  / test123")
    print("=" * 60)

    app.run(debug=True, host='0.0.0.0', port=5000)
