from flask import Flask, jsonify
from flask_login import LoginManager
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from config import Config

db = SQLAlchemy()
login_manager = LoginManager()
login_manager.login_view = "auth.login"
login_manager.login_message_category = "warning"


def create_app(config_class=Config):
    app = Flask(__name__, template_folder="templates", static_folder="static")
    app.config.from_object(config_class)
    if not app.config.get("SECRET_KEY"):
        raise RuntimeError("SECRET_KEY is missing. Set it in the environment or project-root .env file.")
    if not app.config.get("SQLALCHEMY_DATABASE_URI"):
        raise RuntimeError("DATABASE_URL is missing. Copy .env.example to .env and add your Supabase PostgreSQL connection URI.")
    db.init_app(app)
    login_manager.init_app(app)

    from app.routes.auth import auth_bp
    from app.routes.donor import donor_bp
    from app.routes.ngo import ngo_bp
    from app.routes.admin import admin_bp
    app.register_blueprint(auth_bp)
    app.register_blueprint(donor_bp, url_prefix="/donor")
    app.register_blueprint(ngo_bp, url_prefix="/ngo")
    app.register_blueprint(admin_bp, url_prefix="/admin")

    from app import models  # noqa: F401

    @app.cli.command("init-db")
    def init_db_command():
        """Create any missing application tables in the configured database."""
        db.create_all()
        print("FoodSync database tables are ready.")

    @app.get("/health")
    def health():
        """Report healthy only when the app and database both respond."""
        try:
            db.session.execute(text("SELECT 1"))
            return jsonify(status="ok", database="connected"), 200
        except SQLAlchemyError:
            db.session.rollback()
            return jsonify(status="unavailable", database="disconnected"), 503

    @app.route("/")
    def index():
        from flask import render_template
        return render_template("index.html")

    @app.route("/about")
    def about():
        from flask import render_template
        return render_template("about.html")

    @app.errorhandler(404)
    def not_found(_error):
        from flask import render_template
        return render_template("message.html", title="Page not found", message="That page does not exist."), 404

    return app
