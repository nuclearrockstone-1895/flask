import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "src"))

from flask import Flask, jsonify, auth, render_template

app = Flask(__name__)

DB_PATH = os.path.join(os.path.dirname(__file__), "users.db")


@app.route("/")
def index():
    return render_template("login.html")


@app.route("/api")
def api_index():
    return jsonify({
        "message": "Auth Demo API",
        "endpoints": {
            "login_page": "/ - Interactive login form",
            "public": "/public - No auth required",
            "protected": "/protected - Requires authentication (3 attempts, 1 min block)",
            "strict": "/strict - Strict protection (2 attempts, 2 min block)"
        }
    })


@app.route("/public")
def public():
    return jsonify({"message": "This is a public endpoint, no auth needed"})


@app.route("/protected")
@auth(db_path=DB_PATH, max_attempts=3, block_minutes=1)
def protected():
    return jsonify({
        "message": "Welcome! This is a protected endpoint.",
        "user": "Authenticated successfully"
    })


@app.route("/strict")
@auth(db_path=DB_PATH, max_attempts=2, block_minutes=2, realm="Strict Area")
def strict():
    return jsonify({
        "message": "Welcome! This is a strictly protected endpoint.",
        "note": "Only 2 attempts allowed, blocked for 2 minutes after failure"
    })


if __name__ == "__main__":
    print("=" * 60)
    print("Auth Demo Server")
    print("=" * 60)
    print(f"Database: {DB_PATH}")
    print("\nTest users (username:password):")
    print("  - admin:secret")
    print("  - user:password")
    print("  - test:test123")
    print("\nEndpoints:")
    print("  - http://localhost:5000/           - Interactive login form")
    print("  - http://localhost:5000/api        - API info")
    print("  - http://localhost:5000/public     - Public endpoint")
    print("  - http://localhost:5000/protected  - Protected (3 attempts, 1 min block)")
    print("  - http://localhost:5000/strict     - Strict (2 attempts, 2 min block)")
    print("\n💡  Open http://localhost:5000/ for interactive login form")
    print("\nPress Ctrl+C to exit")
    print("=" * 60)
    app.run(debug=True, host="localhost", port=5000)
