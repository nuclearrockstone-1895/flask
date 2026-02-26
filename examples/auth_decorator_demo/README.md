# Flask @auth 装饰器 Demo

一个完整的 Flask 自定义认证装饰器实现，支持用户名/密码验证和 IP 限流功能。

## 功能特性

- **HTTP Basic Auth 认证**: 使用标准 HTTP Basic 认证机制
- **IP 限流**: 同一 IP N 次失败后禁止 M 分钟
- **内存存储**: 使用内存字典实现，无需第三方库或 Redis
- **灵活配置**: 支持自定义最大尝试次数和禁止时长
- **线程安全**: 使用 Flask g 对象存储用户信息

## 项目结构

```
auth_decorator_demo/
├── auth_decorator.py    # 核心装饰器实现
├── init_db.py           # 数据库初始化脚本
├── app.py               # Flask 应用 Demo
├── test_demo.py         # 功能测试脚本
└── README.md            # 项目说明
```

## 快速开始

### 1. 初始化数据库

```bash
python init_db.py
```

这将创建一个 SQLite 数据库并插入测试用户数据。

### 2. 启动 Flask 服务

```bash
python app.py
```

服务将在 `http://localhost:5000` 启动。

### 3. 测试 API

#### 公开接口（无需认证）

```bash
curl http://localhost:5000/api/public
```

#### 受保护接口（需要认证）

```bash
# 使用正确凭据
curl -u admin:admin123 http://localhost:5000/api/protected

# 使用错误凭据（会触发限流计数）
curl -u admin:wrong_password http://localhost:5000/api/protected
```

#### 查看限流状态

```bash
curl http://localhost:5000/api/admin/rate-limit-status
```

#### 清除限流记录

```bash
curl -X POST http://localhost:5000/api/admin/clear-rate-limit
```

### 4. 运行自动化测试

```bash
# 先确保 Flask 服务正在运行
python app.py

# 在另一个终端运行测试
python test_demo.py
```

## 装饰器使用说明

### 基本用法

```python
from flask import Flask
from auth_decorator import auth

app = Flask(__name__)

@app.route('/api/protected')
@auth(max_attempts=5, block_minutes=15)
def protected_endpoint():
    return {'message': 'Access granted'}
```

### 参数说明

| 参数 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `max_attempts` | int | 5 | 最大尝试次数 N |
| `block_minutes` | int | 15 | 禁止时长 M（分钟） |
| `db_path` | str | "auth_demo.db" | 数据库路径 |

### 获取当前用户信息

```python
from flask import g

@app.route('/api/user/profile')
@auth(max_attempts=5, block_minutes=15)
def user_profile():
    user = g.user  # 当前登录用户信息
    ip = g.client_ip  # 客户端 IP
    return {'user': user, 'ip': ip}
```

## 测试用户

| 用户名 | 密码 |
|--------|------|
| admin | admin123 |
| user1 | password1 |
| user2 | password2 |
| test | test123 |

## API 端点

| 端点 | 方法 | 认证 | 说明 |
|------|------|------|------|
| `/` | GET | 否 | API 文档 |
| `/api/public` | GET | 否 | 公开接口 |
| `/api/protected` | GET | 是 | 受保护接口（5次/15分钟） |
| `/api/strict` | GET | 是 | 严格保护接口（3次/10分钟） |
| `/api/user/profile` | GET | 是 | 获取当前用户信息 |
| `/api/admin/rate-limit-status` | GET | 否 | 查看 IP 限流状态 |
| `/api/admin/clear-rate-limit` | POST | 否 | 清除限流记录 |

## 实现原理

### IP 限流管理器

使用内存字典存储每个 IP 的限流状态：

```python
class RateLimitEntry:
    failure_count: int      # 失败次数
    last_attempt_time: float # 最后尝试时间
    blocked_until: float    # 禁止截止时间
```

### 认证流程

1. 检查 IP 是否被禁止
2. 解析 HTTP Basic Auth 头
3. 验证用户名和密码（数据库查询）
4. 失败：记录失败次数，检查是否触发限流
5. 成功：清除失败记录，存储用户信息到 g 对象

### 限流策略

- 每次失败增加计数
- 达到最大次数后设置禁止截止时间
- 禁止期内所有请求返回 429
- 禁止期后自动清除记录
- 登录成功自动清除失败记录

## 注意事项

1. **内存存储**: 重启服务后限流记录会丢失，生产环境建议使用 Redis
2. **Basic Auth**: 生产环境建议配合 HTTPS 使用
3. **IP 获取**: 支持 X-Forwarded-For 头，适用于反向代理环境
