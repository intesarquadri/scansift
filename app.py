"""
Scansift SaaS — Flask Application
Multi-tenant price scanning platform
"""
import os, sys
sys.path.insert(0, os.path.dirname(__file__))

from flask import Flask, jsonify, request, send_from_directory
from backend.models.database import init_db
from backend.routes.auth   import auth_bp
from backend.routes.items  import items_bp
from backend.routes.stores import store_bp
from backend.routes.admin  import admin_bp


def create_app():
    app = Flask(__name__, static_folder="frontend/dist", static_url_path="/")
    jwt_secret = os.environ.get("JWT_SECRET", "")
    if not jwt_secret:
        if os.environ.get("FLASK_ENV") == "production":
            raise RuntimeError("JWT_SECRET environment variable is required in production. Set it in .env")
        jwt_secret = "saas-dev-secret-DO-NOT-USE-IN-PROD"
    app.config["JWT_SECRET"] = jwt_secret
    app.config["MAX_CONTENT_LENGTH"]  = 10 * 1024 * 1024   # 10 MB

    # ── CORS ──────────────────────────────────────────────────────────────────
    @app.before_request
    def handle_preflight():
        if request.method == "OPTIONS":
            from flask import Response
            r = Response()
            r.headers["Access-Control-Allow-Origin"]  = _cors_origin()
            r.headers["Access-Control-Allow-Headers"] = "Content-Type, Authorization"
            r.headers["Access-Control-Allow-Methods"] = "GET, POST, PUT, PATCH, DELETE, OPTIONS"
            return r, 204

    @app.after_request
    def add_cors(response):
        response.headers["Access-Control-Allow-Origin"]  = _cors_origin()
        response.headers["Access-Control-Allow-Headers"] = "Content-Type, Authorization"
        response.headers["Access-Control-Allow-Methods"] = "GET, POST, PUT, PATCH, DELETE, OPTIONS"
        return response

    # ── Security headers ──────────────────────────────────────────────────────
    @app.after_request
    def add_security_headers(response):
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"]        = "DENY"
        response.headers["X-XSS-Protection"]       = "1; mode=block"
        response.headers["Referrer-Policy"]        = "strict-origin-when-cross-origin"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; "
            "script-src 'self' 'unsafe-inline'; "
            "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
            "font-src 'self' https://fonts.gstatic.com; "
            "img-src 'self' data:; connect-src 'self'; frame-ancestors 'none';"
        )
        return response

    # ── Blueprints ────────────────────────────────────────────────────────────
    app.register_blueprint(auth_bp,  url_prefix="/api/auth")
    app.register_blueprint(items_bp, url_prefix="/api/items")
    app.register_blueprint(store_bp, url_prefix="/api/store")
    app.register_blueprint(admin_bp, url_prefix="/api/admin")

    # ── Health ────────────────────────────────────────────────────────────────
    @app.get("/api/health")
    def health():
        return jsonify({"status": "ok", "service": "scansift-saas", "version": "2.0.0"}), 200

    # ── Error handlers ────────────────────────────────────────────────────────
    @app.errorhandler(404)
    def not_found(e):      return jsonify({"error": "Not found"}), 404
    @app.errorhandler(405)
    def method_na(e):      return jsonify({"error": "Method not allowed"}), 405
    @app.errorhandler(413)
    def too_large(e):      return jsonify({"error": "File too large (max 10MB)"}), 413
    @app.errorhandler(500)
    def server_err(e):     return jsonify({"error": "Internal server error"}), 500

    # ── Frontend (production) ─────────────────────────────────────────────────
    @app.get("/")
    @app.get("/<path:path>")
    def serve_frontend(path=""):
        dist = os.path.join(app.root_path, "frontend", "dist")
        if path and os.path.exists(os.path.join(dist, path)):
            return send_from_directory(dist, path)
        if os.path.exists(os.path.join(dist, "index.html")):
            return send_from_directory(dist, "index.html")
        return jsonify({"service": "Scansift SaaS API", "version": "2.0.0",
                        "docs": "/api/health"}), 200

    return app


def _cors_origin():
    allowed = [
        "http://localhost:5173", "http://localhost:3000",
        "http://127.0.0.1:5173",
        os.environ.get("FRONTEND_URL", ""),
    ]
    origin = request.headers.get("Origin", "")
    if origin in allowed or os.environ.get("FLASK_ENV") == "development":
        return origin
    return allowed[0]


if __name__ == "__main__":
    print("🗄️  Initialising SaaS database…")
    init_db()
    print("✅  Database ready → scansift_saas.db")
    app  = create_app()
    port = int(os.environ.get("PORT", 5000))
    debug_mode = os.environ.get("FLASK_ENV", "production") == "development"
    print(f"🚀  Scansift SaaS API → http://localhost:{port}/api/")
    print(f"🔑  Super-admin: admin@scansift.io / SuperAdmin123!")
    print(f"🏪  Demo store:  owner@demostore.com / Demo1234!")
    app.run(host="0.0.0.0", port=port, debug=debug_mode)
