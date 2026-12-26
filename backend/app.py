from flask import Flask, jsonify
from flask_cors import CORS
from config import Config
from src.ai.provider_factory import get_ai_provider
from src.database import db
from src.routes.admin_routes import admin_bp
from src.routes.agent_assist_routes import agent_assist_bp
from src.routes.auth_routes import auth_bp
from src.routes.chat_routes import chat_bp
from src.routes.dashboard_routes import dashboard_bp
from src.routes.document_routes import documents_bp
from src.routes.ticket_routes import tickets_bp
from src.routes.workflow_routes import workflow_bp
from src.schema_migration import run_safe_migrations
from src.seed_data import seed_database
from src.services.embedding_service import embedding_service
from src.services.orchestrate_service import get_orchestrate_adapter
from src.utils.errors import register_error_handlers


def create_app(config_class=Config) -> Flask:
    app = Flask(__name__)
    app.config.from_object(config_class)

    # Configure CORS strictly for allowed origins
    CORS(
        app,
        resources={
            r"/api/*": {
                "origins": app.config.get("CORS_ORIGINS", ["http://localhost:5173"]),
                "allow_headers": ["Content-Type", "Authorization"],
                "methods": ["GET", "POST", "PUT", "DELETE", "OPTIONS"],
            }
        },
        supports_credentials=True,
    )

    # Initialize extensions
    db.init_app(app)

    # Register blueprints
    app.register_blueprint(auth_bp)
    app.register_blueprint(chat_bp)
    app.register_blueprint(documents_bp)
    app.register_blueprint(tickets_bp)
    app.register_blueprint(dashboard_bp)
    app.register_blueprint(agent_assist_bp)
    app.register_blueprint(workflow_bp)
    app.register_blueprint(admin_bp)

    # Error handlers
    register_error_handlers(app)

    @app.get("/api/health")
    def health_check():
        _, provider_status = get_ai_provider()
        _, orchestrate_status = get_orchestrate_adapter()
        embedding_status = embedding_service.get_status()
        return (
            jsonify(
                {
                    "status": "ok",
                    "service": "AI-Powered HR Support Assistant API",
                    "ai_provider": provider_status,
                    "orchestrate_status": orchestrate_status,
                    "embedding_status": embedding_status,
                }
            ),
            200,
        )

    @app.get("/api/docs")
    def api_docs():
        return (
            jsonify(
                {
                    "title": "AI-Powered HR Support Assistant API",
                    "version": "2.0.0",
                    "authentication": "Bearer JWT token via Authorization header",
                    "endpoints": {
                        "auth": [
                            "POST /api/auth/register",
                            "POST /api/auth/login",
                            "GET /api/auth/profile (auth)",
                        ],
                        "chat": [
                            "POST /api/chat/message (auth)",
                            "GET /api/chat/history (auth)",
                            "GET /api/chat/history/:id (auth)",
                            "DELETE /api/chat/history (auth)",
                            "DELETE /api/chat/history/:id (auth)",
                            "POST /api/chat/messages/:id/feedback (auth)",
                            "POST /api/chat/conversations/:id/summary (auth)",
                        ],
                        "documents": [
                            "POST /api/documents/upload (admin, PDF/TXT, SHA-256 dedup)",
                            "GET /api/documents (auth)",
                            "GET /api/documents/:id (auth)",
                            "DELETE /api/documents/:id (admin)",
                        ],
                        "tickets": [
                            "POST /api/tickets (auth)",
                            "GET /api/tickets (auth)",
                            "GET /api/tickets/:id (auth)",
                            "PUT /api/tickets/:id/status (admin)",
                            "PUT /api/tickets/:id/assign (admin)",
                        ],
                        "agent_assist": [
                            "POST /api/agent-assist/analyze (admin)",
                            "POST /api/agent-assist/suggestions/:id/decision (admin)",
                            "GET /api/agent-assist/logs (admin)",
                            "POST /api/agent-assist/conversations/:id/summary (admin)",
                        ],
                        "workflows": [
                            "GET /api/workflows/status (auth)",
                            "POST /api/workflows/hr-query (auth)",
                            "POST /api/workflows/escalate (auth)",
                            "GET /api/workflows/executions (auth)",
                            "GET /api/workflows/notifications (admin)",
                            "PUT /api/workflows/notifications/:id/read (admin)",
                        ],
                        "admin": [
                            "GET /api/admin/employees (admin)",
                            "PUT /api/admin/employees/:id/role (admin)",
                            "GET /api/admin/conversations (admin)",
                            "GET /api/admin/conversations/:id (admin)",
                            "GET /api/admin/analytics (admin)",
                        ],
                        "dashboard": [
                            "GET /api/dashboard/stats (auth)",
                        ],
                        "system": [
                            "GET /api/health",
                            "GET /api/docs",
                        ],
                    },
                }
            ),
            200,
        )

    with app.app_context():
        # Import models so SQLAlchemy registers all tables
        from src import models  # noqa: F401

        db.create_all()
        run_safe_migrations()
        seed_database(app)
        # Ensure existing KB chunks have dense semantic vectors persisted in SQLite
        embedding_service.rebuild_local_vectors(force=False)

    return app


app = create_app()

if __name__ == "__main__":
    import os

    host = os.getenv("HOST", "127.0.0.1")
    port = int(os.getenv("PORT", "5000"))
    app.run(host=host, port=port, debug=app.config.get("DEBUG", False))
