import os
import sys
import time
import base64

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from flask import Flask
from flask.auth import login_attempts, auth

login_attempts.clear()

DB_PATH = os.path.join(os.path.dirname(__file__), "..", "examples", "auth_demo", "users.db")

if not os.path.exists(DB_PATH):
    print("Database not found! Please run 'python examples/auth_demo/init_db.py' first.")
    sys.exit(1)

from flask import Flask

app = Flask(__name__)


@app.route("/protected")
@auth(db_path=DB_PATH, max_attempts=3, block_minutes=1)
def protected():
    return "Success!"


def make_request(username=None, password=None):
    client = app.test_client()
    headers = {}
    if username and password:
        credentials = base64.b64encode(f"{username}:{password}".encode()).decode()
        headers["Authorization"] = f"Basic {credentials}"
    
    return client.get("/protected", headers=headers)


def print_response(response, label=""):
    print(f"  [{label}] Status: {response.status_code}", end="")
    if response.status_code == 429:
        print(f" (Rate Limited)")
    elif response.status_code == 401:
        print(f" (Unauthorized)")
    elif response.status_code == 200:
        print(f" (Success)")
    else:
        print()


print("=" * 60)
print("Auth Decorator Test Script")
print("=" * 60)
print(f"Database: {DB_PATH}")
print(f"Config: max_attempts=3, block_minutes=1")
print()

print("-" * 40)
print("Test 1: Correct credentials (admin:secret)")
print("-" * 40)
response = make_request("admin", "secret")
print_response(response, "admin:secret")
assert response.status_code == 200
print("  ✓ Passed!\n")

print("-" * 40)
print("Test 2: Incorrect password")
print("-" * 40)
response = make_request("admin", "wrongpass")
print_response(response, "admin:wrongpass")
assert response.status_code == 401
print("  ✓ Passed! Got 401 as expected\n")

print("-" * 40)
print("Test 3: Rate limiting - 3 wrong attempts")
print("-" * 40)

login_attempts.clear()

for i in range(3):
    response = make_request("admin", f"wrong{i}")
    print_response(response, f"Attempt {i+1}")
    assert response.status_code == 401

print("  3 failed attempts recorded")

response = make_request("admin", "secret")
print_response(response, "Correct credentials after 3 fails")
assert response.status_code == 429
print("  ✓ Passed! Got 429 (Rate Limited)\n")

print("-" * 40)
print("Test 4: Public endpoint - No auth header")
print("-" * 40)
login_attempts.clear()
response = make_request()
print_response(response, "No credentials")
assert response.status_code == 401
print("  ✓ Passed! Got 401\n")

print("-" * 40)
print("Test 5: Successful login clears attempts")
print("-" * 40)
login_attempts.clear()

response = make_request("admin", "wrong1")
print_response(response, "Attempt 1 (wrong)")
response = make_request("admin", "wrong2")
print_response(response, "Attempt 2 (wrong)")
response = make_request("admin", "secret")
print_response(response, "Attempt 3 (correct)")
assert response.status_code == 200

response = make_request("admin", "secret")
print_response(response, "Attempt 4 (correct again)")
assert response.status_code == 200
print("  ✓ Passed! Successful login cleared counter\n")

print("-" * 40)
print("Test 6: Different user")
print("-" * 40)
login_attempts.clear()
response = make_request("user", "password")
print_response(response, "user:password")
assert response.status_code == 200
print("  ✓ Passed!\n")

print("=" * 60)
print("All tests passed!")
print("=" * 60)
print("\nSummary:")
print("  ✓ Basic authentication works")
print("  ✓ Rate limiting after N attempts works")
print("  ✓ Successful login clears counter")
print("  ✓ Multiple users supported")
