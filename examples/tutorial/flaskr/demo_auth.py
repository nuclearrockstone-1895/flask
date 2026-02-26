import os
import sqlite3

from flask import Flask, g, jsonify, render_template_string
from werkzeug.security import generate_password_hash

from flask import auth, clear_all_blocks, get_block_status


DEMO_DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'demo_auth.db')


def get_db():
    if 'db' not in g:
        g.db = sqlite3.connect(DEMO_DB_PATH)
        g.db.row_factory = sqlite3.Row
    return g.db


def close_db(e=None):
    db = g.pop('db', None)
    if db is not None:
        db.close()


def init_db():
    if os.path.exists(DEMO_DB_PATH):
        os.remove(DEMO_DB_PATH)
    
    db = sqlite3.connect(DEMO_DB_PATH)
    db.executescript('''
        CREATE TABLE user (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL
        );
    ''')
    
    test_users = [
        ('admin', generate_password_hash('admin123')),
        ('user1', generate_password_hash('password1')),
        ('user2', generate_password_hash('password2')),
    ]
    
    for username, password in test_users:
        db.execute(
            'INSERT INTO user (username, password) VALUES (?, ?)',
            (username, password)
        )
    
    db.commit()
    db.close()
    print(f"数据库已初始化: {DEMO_DB_PATH}")
    print("测试用户:")
    print("  - admin / admin123")
    print("  - user1 / password1")
    print("  - user2 / password2")


HTML_TEMPLATE = '''
<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Flask @auth 装饰器 Demo</title>
    <style>
        * {
            margin: 0;
            padding: 0;
            box-sizing: border-box;
        }
        body {
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, 'Helvetica Neue', Arial, sans-serif;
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
            margin-bottom: 30px;
            text-shadow: 2px 2px 4px rgba(0,0,0,0.2);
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
            margin-bottom: 20px;
            padding-bottom: 10px;
            border-bottom: 2px solid #667eea;
        }
        .form-group {
            margin-bottom: 15px;
        }
        label {
            display: block;
            margin-bottom: 5px;
            color: #555;
            font-weight: 500;
        }
        input[type="text"],
        input[type="password"] {
            width: 100%;
            padding: 12px;
            border: 2px solid #e0e0e0;
            border-radius: 8px;
            font-size: 16px;
            transition: border-color 0.3s;
        }
        input[type="text"]:focus,
        input[type="password"]:focus {
            outline: none;
            border-color: #667eea;
        }
        .btn-group {
            display: flex;
            gap: 10px;
            flex-wrap: wrap;
        }
        button {
            padding: 12px 24px;
            border: none;
            border-radius: 8px;
            font-size: 16px;
            cursor: pointer;
            transition: all 0.3s;
            font-weight: 500;
        }
        .btn-primary {
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
        }
        .btn-primary:hover {
            transform: translateY(-2px);
            box-shadow: 0 5px 20px rgba(102, 126, 234, 0.4);
        }
        .btn-secondary {
            background: #f0f0f0;
            color: #333;
        }
        .btn-secondary:hover {
            background: #e0e0e0;
        }
        .btn-danger {
            background: #e74c3c;
            color: white;
        }
        .btn-danger:hover {
            background: #c0392b;
        }
        .endpoint-selector {
            display: flex;
            gap: 10px;
            margin-bottom: 15px;
        }
        .endpoint-btn {
            flex: 1;
            padding: 10px;
            border: 2px solid #e0e0e0;
            background: white;
            border-radius: 8px;
            cursor: pointer;
            transition: all 0.3s;
        }
        .endpoint-btn.active {
            border-color: #667eea;
            background: #f8f9ff;
        }
        .endpoint-btn:hover {
            border-color: #667eea;
        }
        .endpoint-btn .name {
            font-weight: 600;
            color: #333;
        }
        .endpoint-btn .limit {
            font-size: 12px;
            color: #888;
            margin-top: 4px;
        }
        .result {
            margin-top: 20px;
            padding: 15px;
            border-radius: 8px;
            font-family: 'Courier New', monospace;
            white-space: pre-wrap;
            word-break: break-all;
        }
        .result.success {
            background: #d4edda;
            color: #155724;
            border: 1px solid #c3e6cb;
        }
        .result.error {
            background: #f8d7da;
            color: #721c24;
            border: 1px solid #f5c6cb;
        }
        .result.info {
            background: #d1ecf1;
            color: #0c5460;
            border: 1px solid #bee5eb;
        }
        .status-grid {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
            gap: 15px;
        }
        .status-item {
            background: #f8f9fa;
            padding: 15px;
            border-radius: 8px;
            text-align: center;
        }
        .status-item .value {
            font-size: 24px;
            font-weight: bold;
            color: #667eea;
        }
        .status-item .label {
            color: #666;
            font-size: 14px;
            margin-top: 5px;
        }
        .api-list {
            list-style: none;
        }
        .api-list li {
            padding: 10px;
            background: #f8f9fa;
            margin-bottom: 8px;
            border-radius: 6px;
            font-family: monospace;
        }
        .api-list li code {
            background: #667eea;
            color: white;
            padding: 2px 8px;
            border-radius: 4px;
            margin-right: 10px;
        }
    </style>
</head>
<body>
    <div class="container">
        <h1>🔐 Flask @auth 装饰器 Demo</h1>
        
        <div class="card">
            <h2>📝 登录测试</h2>
            
            <div class="form-group">
                <label>选择API端点:</label>
                <div class="endpoint-selector">
                    <div class="endpoint-btn active" onclick="selectEndpoint('/api/protected', 3, 1)">
                        <div class="name">受保护接口</div>
                        <div class="limit">3次/1分钟</div>
                    </div>
                    <div class="endpoint-btn" onclick="selectEndpoint('/api/admin', 2, 2)">
                        <div class="name">管理员接口</div>
                        <div class="limit">2次/2分钟</div>
                    </div>
                </div>
            </div>
            
            <div class="form-group">
                <label for="username">用户名:</label>
                <input type="text" id="username" placeholder="输入用户名 (如: admin)">
            </div>
            
            <div class="form-group">
                <label for="password">密码:</label>
                <input type="password" id="password" placeholder="输入密码 (如: admin123)">
            </div>
            
            <div class="btn-group">
                <button class="btn-primary" onclick="testAuth()">🚀 测试认证</button>
                <button class="btn-secondary" onclick="testPublic()">📖 测试公开接口</button>
                <button class="btn-danger" onclick="clearBlocks()">🗑️ 清除封禁状态</button>
            </div>
            
            <div id="result" class="result info" style="display: none;"></div>
        </div>
        
        <div class="card">
            <h2>📊 当前状态</h2>
            <div class="status-grid">
                <div class="status-item">
                    <div class="value" id="blocked-count">0</div>
                    <div class="label">被封禁IP数</div>
                </div>
                <div class="status-item">
                    <div class="value" id="attempts-count">0</div>
                    <div class="label">有尝试记录的IP数</div>
                </div>
            </div>
            <div style="margin-top: 15px;">
                <button class="btn-secondary" onclick="refreshStatus()">🔄 刷新状态</button>
            </div>
            <div id="status-detail" class="result info" style="display: none; margin-top: 15px;"></div>
        </div>
        
        <div class="card">
            <h2>📚 API 说明</h2>
            <ul class="api-list">
                <li><code>GET</code> /api/public - 公开接口，无需认证</li>
                <li><code>GET</code> /api/protected - 受保护接口 (max_attempts=3, block_minutes=1)</li>
                <li><code>GET</code> /api/admin - 管理员接口 (max_attempts=2, block_minutes=2)</li>
                <li><code>GET</code> /api/status - 查看封禁状态</li>
                <li><code>GET</code> /api/clear - 清除封禁状态</li>
            </ul>
        </div>
        
        <div class="card">
            <h2>👥 测试用户</h2>
            <ul class="api-list">
                <li><code>admin</code> / admin123</li>
                <li><code>user1</code> / password1</li>
                <li><code>user2</code> / password2</li>
            </ul>
        </div>
    </div>
    
    <script>
        let currentEndpoint = '/api/protected';
        
        function selectEndpoint(endpoint, maxAttempts, blockMinutes) {
            currentEndpoint = endpoint;
            document.querySelectorAll('.endpoint-btn').forEach(btn => {
                btn.classList.remove('active');
            });
            event.currentTarget.classList.add('active');
        }
        
        function showResult(message, type) {
            const result = document.getElementById('result');
            result.textContent = message;
            result.className = 'result ' + type;
            result.style.display = 'block';
        }
        
        async function testAuth() {
            const username = document.getElementById('username').value;
            const password = document.getElementById('password').value;
            
            if (!username || !password) {
                showResult('请输入用户名和密码', 'error');
                return;
            }
            
            try {
                const response = await fetch(currentEndpoint, {
                    method: 'GET',
                    headers: {
                        'X-Username': username,
                        'X-Password': password
                    }
                });
                
                const data = await response.json();
                
                if (response.ok) {
                    showResult('✅ 认证成功!\\n\\n' + JSON.stringify(data, null, 2), 'success');
                } else {
                    showResult('❌ 认证失败\\n\\n' + JSON.stringify(data, null, 2), 'error');
                }
                
                refreshStatus();
            } catch (error) {
                showResult('请求错误: ' + error.message, 'error');
            }
        }
        
        async function testPublic() {
            try {
                const response = await fetch('/api/public');
                const data = await response.json();
                showResult('📖 公开接口响应:\\n\\n' + JSON.stringify(data, null, 2), 'info');
            } catch (error) {
                showResult('请求错误: ' + error.message, 'error');
            }
        }
        
        async function clearBlocks() {
            try {
                const response = await fetch('/api/clear');
                const data = await response.json();
                showResult('🗑️ ' + data.message, 'success');
                refreshStatus();
            } catch (error) {
                showResult('请求错误: ' + error.message, 'error');
            }
        }
        
        async function refreshStatus() {
            try {
                const response = await fetch('/api/status');
                const data = await response.json();
                
                document.getElementById('blocked-count').textContent = data.blocked_ips.length;
                document.getElementById('attempts-count').textContent = Object.keys(data.login_attempts).length;
                
                const detail = document.getElementById('status-detail');
                if (data.blocked_ips.length > 0 || Object.keys(data.login_attempts).length > 0) {
                    detail.textContent = '详细状态:\\n' + JSON.stringify(data, null, 2);
                    detail.style.display = 'block';
                } else {
                    detail.style.display = 'none';
                }
            } catch (error) {
                console.error('获取状态失败:', error);
            }
        }
        
        refreshStatus();
    </script>
</body>
</html>
'''


def create_app():
    init_db()
    
    app = Flask('auth_demo', root_path=os.path.dirname(__file__))
    app.config.update(
        SECRET_KEY='demo-secret-key',
        DATABASE=DEMO_DB_PATH
    )
    app.teardown_appcontext(close_db)
    
    @app.route('/')
    def index():
        return render_template_string(HTML_TEMPLATE)
    
    @app.route('/api/public')
    def public():
        return jsonify({
            'message': '这是一个公开接口，无需认证',
            'status': 'success'
        })
    
    @app.route('/api/protected')
    @auth(max_attempts=3, block_minutes=1)
    def protected():
        return jsonify({
            'message': f'欢迎, {g.current_user["username"]}! 你已成功通过认证',
            'user_id': g.current_user['id'],
            'status': 'success'
        })
    
    @app.route('/api/admin')
    @auth(max_attempts=2, block_minutes=2)
    def admin():
        return jsonify({
            'message': f'管理员区域 - 欢迎 {g.current_user["username"]}',
            'user_id': g.current_user['id'],
            'status': 'success'
        })
    
    @app.route('/api/status')
    def status():
        return jsonify(get_block_status())
    
    @app.route('/api/clear')
    def clear():
        clear_all_blocks()
        return jsonify({
            'message': '所有封禁状态已清除',
            'status': 'success'
        })
    
    return app


def main():
    print("=" * 60)
    print("Flask @auth 装饰器 Demo")
    print("=" * 60)
    print()
    print("启动服务器后，请在浏览器中访问: http://127.0.0.1:5001")
    print()
    
    app = create_app()
    app.run(host='127.0.0.1', port=5001, debug=True)


if __name__ == '__main__':
    main()
