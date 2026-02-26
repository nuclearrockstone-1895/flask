"""
数据库初始化脚本

创建用户表并插入测试数据
"""

import sqlite3
import os
from werkzeug.security import generate_password_hash


def init_database(db_path: str = "auth_demo.db") -> None:
    """
    初始化认证数据库
    
    Args:
        db_path: 数据库文件路径
    """
    # 如果数据库已存在，先删除
    if os.path.exists(db_path):
        os.remove(db_path)
        print(f"Removed existing database: {db_path}")
    
    # 创建数据库连接
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    # 创建用户表
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    
    # 插入测试用户数据
    test_users = [
        ("admin", generate_password_hash("admin123")),
        ("user1", generate_password_hash("password1")),
        ("user2", generate_password_hash("password2")),
        ("test", generate_password_hash("test123")),
    ]
    
    cursor.executemany(
        "INSERT INTO users (username, password) VALUES (?, ?)",
        test_users
    )
    
    conn.commit()
    conn.close()
    
    print(f"Database initialized successfully: {db_path}")
    print("\nTest users created:")
    print("-" * 40)
    print(f"{'Username':<15} {'Password':<15}")
    print("-" * 40)
    for username, _ in test_users:
        password = {
            "admin": "admin123",
            "user1": "password1",
            "user2": "password2",
            "test": "test123"
        }[username]
        print(f"{username:<15} {password:<15}")
    print("-" * 40)


if __name__ == "__main__":
    init_database()
