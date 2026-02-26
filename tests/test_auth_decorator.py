import os
import json
import time
import sqlite3
import unittest

import pytest
from flask import Flask, g, jsonify
from werkzeug.security import generate_password_hash, check_password_hash

from flask import auth, clear_all_blocks, get_block_status


TEST_DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'test_auth.db')


def get_db():
    if 'db' not in g:
        g.db = sqlite3.connect(TEST_DB_PATH)
        g.db.row_factory = sqlite3.Row
    return g.db


def close_db(e=None):
    db = g.pop('db', None)
    if db is not None:
        db.close()


@pytest.fixture
def auth_app():
    if os.path.exists(TEST_DB_PATH):
        os.remove(TEST_DB_PATH)
    
    db = sqlite3.connect(TEST_DB_PATH)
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
    ]
    
    for username, password in test_users:
        db.execute(
            'INSERT INTO user (username, password) VALUES (?, ?)',
            (username, password)
        )
    
    db.commit()
    db.close()
    
    app = Flask('auth_test', root_path=os.path.dirname(__file__))
    app.config.update(
        TESTING=True,
        SECRET_KEY='test-secret-key',
        DATABASE=TEST_DB_PATH
    )
    app.teardown_appcontext(close_db)
    
    @app.route('/api/protected')
    @auth(max_attempts=3, block_minutes=1)
    def protected():
        return jsonify({
            'message': f'欢迎, {g.current_user["username"]}!',
            'status': 'success'
        })
    
    @app.route('/api/admin')
    @auth(max_attempts=2, block_minutes=1)
    def admin():
        return jsonify({
            'message': '管理员区域',
            'status': 'success'
        })
    
    @app.route('/api/status')
    def status():
        return jsonify(get_block_status())
    
    @app.route('/api/clear')
    def clear():
        clear_all_blocks()
        return jsonify({'message': '已清除', 'status': 'success'})
    
    yield app
    
    if os.path.exists(TEST_DB_PATH):
        os.remove(TEST_DB_PATH)


@pytest.fixture
def auth_client(auth_app):
    clear_all_blocks()
    return auth_app.test_client()


class TestAuthDecorator:
    
    def test_missing_credentials(self, auth_client):
        response = auth_client.get('/api/protected')
        assert response.status_code == 401
        data = json.loads(response.data)
        assert '缺少认证信息' in data['error']
    
    def test_invalid_credentials(self, auth_client):
        response = auth_client.get(
            '/api/protected',
            headers={'X-Username': 'wronguser', 'X-Password': 'wrongpass'}
        )
        assert response.status_code == 401
        data = json.loads(response.data)
        assert '认证失败' in data['error']
    
    def test_valid_credentials(self, auth_client):
        response = auth_client.get(
            '/api/protected',
            headers={'X-Username': 'admin', 'X-Password': 'admin123'}
        )
        assert response.status_code == 200
        data = json.loads(response.data)
        assert '欢迎' in data['message']
    
    def test_rate_limiting(self, auth_client):
        for i in range(3):
            response = auth_client.get(
                '/api/protected',
                headers={'X-Username': 'admin', 'X-Password': 'wrongpass'}
            )
            if i < 2:
                assert response.status_code == 401
            else:
                assert response.status_code == 429
    
    def test_blocked_ip(self, auth_client):
        for _ in range(3):
            auth_client.get(
                '/api/protected',
                headers={'X-Username': 'admin', 'X-Password': 'wrongpass'}
            )
        
        response = auth_client.get(
            '/api/protected',
            headers={'X-Username': 'admin', 'X-Password': 'admin123'}
        )
        assert response.status_code == 429
        data = json.loads(response.data)
        assert 'IP已被暂时禁止访问' in data['error']
    
    def test_different_endpoints_different_limits(self, auth_client):
        clear_all_blocks()
        
        for i in range(2):
            response = auth_client.get(
                '/api/admin',
                headers={'X-Username': 'admin', 'X-Password': 'wrongpass'}
            )
            if i < 1:
                assert response.status_code == 401
            else:
                assert response.status_code == 429
    
    def test_remaining_attempts_count(self, auth_client):
        clear_all_blocks()
        
        response = auth_client.get(
            '/api/protected',
            headers={'X-Username': 'admin', 'X-Password': 'wrongpass'}
        )
        assert response.status_code == 401
        data = json.loads(response.data)
        assert '剩余尝试次数: 2' in data['message']
        
        response = auth_client.get(
            '/api/protected',
            headers={'X-Username': 'admin', 'X-Password': 'wrongpass'}
        )
        data = json.loads(response.data)
        assert '剩余尝试次数: 1' in data['message']
