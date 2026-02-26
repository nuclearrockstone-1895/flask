"""
测试脚本 - 验证@auth装饰器功能

测试内容：
1. 公开接口访问
2. 正确凭据访问受保护接口
3. 错误凭据访问（触发限流）
4. IP限流功能验证
5. 禁止期后自动解锁

运行方式:
    python test_auth_decorator.py
"""

import base64
import time
import requests
import sys
import os

# 添加src目录到Python路径
project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
src_path = os.path.join(project_root, 'src')
if src_path not in sys.path:
    sys.path.insert(0, src_path)

from requests.auth import HTTPBasicAuth


BASE_URL = "http://127.0.0.1:5000"


def clear_rate_limit():
    """清除限流记录"""
    try:
        requests.post(f"{BASE_URL}/api/admin/clear-rate-limit", timeout=2)
    except:
        pass


def get_auth_header(username: str, password: str) -> dict:
    """生成Basic Auth请求头"""
    credentials = base64.b64encode(f"{username}:{password}".encode()).decode()
    return {"Authorization": f"Basic {credentials}"}


class TestPublicEndpoints:
    """测试公开接口"""

    def test_public_endpoint(self):
        """测试公开接口无需认证"""
        response = requests.get(f"{BASE_URL}/api/public")
        assert response.status_code == 200, f"Expected 200, got {response.status_code}"
        data = response.json()
        assert data["message"] == "This is a public endpoint"
        assert "client_ip" in data
        print("✓ test_public_endpoint passed")

    def test_index_page(self):
        """测试首页返回交互式界面"""
        response = requests.get(f"{BASE_URL}/")
        assert response.status_code == 200, f"Expected 200, got {response.status_code}"
        # 首页现在返回HTML页面
        assert "text/html" in response.headers.get("Content-Type", "")
        assert "Flask @auth" in response.text
        print("✓ test_index_page passed")


class TestAuthentication:
    """测试认证功能"""

    def setup_method(self):
        """每个测试前清除限流记录"""
        clear_rate_limit()

    def test_protected_with_valid_credentials(self):
        """测试使用正确凭据访问受保护接口"""
        response = requests.get(
            f"{BASE_URL}/api/protected",
            auth=HTTPBasicAuth("admin", "admin123")
        )
        assert response.status_code == 200, f"Expected 200, got {response.status_code}"
        data = response.json()
        assert data["user"]["username"] == "admin"
        assert "client_ip" in data
        print("✓ test_protected_with_valid_credentials passed")

    def test_protected_with_invalid_credentials(self):
        """测试使用错误凭据访问受保护接口"""
        response = requests.get(
            f"{BASE_URL}/api/protected",
            auth=HTTPBasicAuth("admin", "wrong_password")
        )
        assert response.status_code == 401, f"Expected 401, got {response.status_code}"
        data = response.json()
        assert "remaining_attempts" in data
        assert data["remaining_attempts"] == 4
        print("✓ test_protected_with_invalid_credentials passed")

    def test_missing_auth_header(self):
        """测试缺少认证头"""
        response = requests.get(f"{BASE_URL}/api/protected")
        assert response.status_code == 401, f"Expected 401, got {response.status_code}"
        data = response.json()
        assert "Missing Authorization header" in data["message"]
        print("✓ test_missing_auth_header passed")

    def test_different_users(self):
        """测试不同用户凭据"""
        users = [
            ("user1", "password1"),
            ("user2", "password2"),
            ("test", "test123")
        ]

        for username, password in users:
            response = requests.get(
                f"{BASE_URL}/api/user/profile",
                auth=HTTPBasicAuth(username, password)
            )
            assert response.status_code == 200, f"User {username} should be able to login, got {response.status_code}"
            data = response.json()
            assert data["profile"]["username"] == username
        print("✓ test_different_users passed")


class TestRateLimiting:
    """测试限流功能"""

    def setup_method(self):
        """每个测试前清除限流记录"""
        clear_rate_limit()

    def test_rate_limiting_triggered(self):
        """测试IP限流功能被触发"""
        blocked_triggered = False

        # 连续5次使用错误密码
        for i in range(1, 6):
            response = requests.get(
                f"{BASE_URL}/api/protected",
                auth=HTTPBasicAuth("admin", "wrong_password")
            )

            if response.status_code == 429:
                blocked_triggered = True
                break

        assert blocked_triggered, "Rate limiting should be triggered after max attempts"
        print("✓ test_rate_limiting_triggered passed")

    def test_blocked_ip_rejects_valid_credentials(self):
        """测试被禁止的IP即使凭据正确也无法访问"""
        # 先触发限流
        for i in range(5):
            requests.get(
                f"{BASE_URL}/api/protected",
                auth=HTTPBasicAuth("admin", "wrong_password")
            )

        # 使用正确凭据访问
        response = requests.get(
            f"{BASE_URL}/api/protected",
            auth=HTTPBasicAuth("admin", "admin123")
        )
        assert response.status_code == 429, f"Expected 429, got {response.status_code}"
        data = response.json()
        assert "retry_after" in data
        print("✓ test_blocked_ip_rejects_valid_credentials passed")

    def test_strict_endpoint_rate_limiting(self):
        """测试严格限流接口（3次失败/10分钟）"""
        blocked_triggered = False

        # 连续3次使用错误密码
        for i in range(1, 4):
            response = requests.get(
                f"{BASE_URL}/api/strict",
                auth=HTTPBasicAuth("user1", "wrong_password")
            )

            if response.status_code == 429:
                blocked_triggered = True
                break

        assert blocked_triggered, "Strict rate limiting should trigger after 3 attempts"
        print("✓ test_strict_endpoint_rate_limiting passed")

    def test_clear_rate_limit(self):
        """测试清除限流记录后恢复正常访问"""
        # 先触发限流
        for i in range(5):
            requests.get(
                f"{BASE_URL}/api/protected",
                auth=HTTPBasicAuth("admin", "wrong_password")
            )

        # 清除限流记录
        response = requests.post(f"{BASE_URL}/api/admin/clear-rate-limit")
        assert response.status_code == 200, f"Expected 200, got {response.status_code}"

        # 现在应该可以正常访问
        response = requests.get(
            f"{BASE_URL}/api/protected",
            auth=HTTPBasicAuth("admin", "admin123")
        )
        assert response.status_code == 200, f"Expected 200 after clearing rate limit, got {response.status_code}"
        print("✓ test_clear_rate_limit passed")

    def test_rate_limit_status(self):
        """测试限流状态查询"""
        # 先触发几次失败
        for i in range(3):
            requests.get(
                f"{BASE_URL}/api/protected",
                auth=HTTPBasicAuth("admin", "wrong_password")
            )

        response = requests.get(f"{BASE_URL}/api/admin/rate-limit-status")
        assert response.status_code == 200, f"Expected 200, got {response.status_code}"
        data = response.json()
        assert "status" in data
        assert data["status"]["failure_count"] == 3
        assert data["status"]["remaining_attempts"] == 2
        print("✓ test_rate_limit_status passed")


class TestUserProfile:
    """测试用户资料接口"""

    def setup_method(self):
        """每个测试前清除限流记录"""
        clear_rate_limit()

    def test_user_profile(self):
        """测试获取当前登录用户信息"""
        response = requests.get(
            f"{BASE_URL}/api/user/profile",
            auth=HTTPBasicAuth("admin", "admin123")
        )
        assert response.status_code == 200, f"Expected 200, got {response.status_code}"
        data = response.json()
        assert data["profile"]["username"] == "admin"
        assert "id" in data["profile"]
        assert "client_ip" in data["profile"]
        print("✓ test_user_profile passed")


def run_all_tests():
    """运行所有测试"""
    print("\n" + "=" * 60)
    print("STARTING AUTH DECORATOR TESTS")
    print("=" * 60)
    print(f"Base URL: {BASE_URL}")
    
    test_classes = [
        TestPublicEndpoints(),
        TestAuthentication(),
        TestRateLimiting(),
        TestUserProfile(),
    ]
    
    total_tests = 0
    passed_tests = 0
    
    for test_class in test_classes:
        print(f"\n--- {test_class.__class__.__name__} ---")
        for method_name in dir(test_class):
            if method_name.startswith('test_'):
                total_tests += 1
                try:
                    # 调用setup_method
                    if hasattr(test_class, 'setup_method'):
                        test_class.setup_method()
                    
                    # 运行测试
                    getattr(test_class, method_name)()
                    passed_tests += 1
                except AssertionError as e:
                    print(f"✗ {method_name} FAILED: {e}")
                except Exception as e:
                    print(f"✗ {method_name} ERROR: {e}")
    
    print("\n" + "=" * 60)
    print("TEST SUMMARY")
    print("=" * 60)
    print(f"Total: {total_tests}")
    print(f"Passed: {passed_tests}")
    print(f"Failed: {total_tests - passed_tests}")
    print("=" * 60)
    
    return total_tests == passed_tests


if __name__ == "__main__":
    # 检查服务器是否运行
    try:
        requests.get(f"{BASE_URL}/", timeout=2)
    except requests.exceptions.ConnectionError:
        print("ERROR: Cannot connect to Flask server!")
        print("Please start the server first: python examples/auth_decorator_demo/app.py")
        sys.exit(1)
    except Exception as e:
        print(f"Warning: {e}")
    
    success = run_all_tests()
    sys.exit(0 if success else 1)
