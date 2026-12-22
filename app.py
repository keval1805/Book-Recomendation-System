# app.py
# Main Flask application with model manager (restored original structure).

from flask import Flask
from config import Config
from extensions import db, bcrypt, login_manager
from utils.model_manager import ModelManager

# Initialize model manager (singleton)
model_manager = ModelManager()


def create_app():
    """Application factory pattern."""
    app = Flask(
        __name__,
        template_folder='templates',
        static_folder='public/static',
        static_url_path='/static',
    )
    app.config.from_object(Config)

    # Initialize extensions
    db.init_app(app)
    bcrypt.init_app(app)
    login_manager.init_app(app)

    login_manager.login_view = 'auth.login'
    login_manager.login_message = 'Please log in to access this page.'
    login_manager.login_message_category = 'info'

    # Import models, create tables
    with app.app_context():
        from models import User, Rating, Book

        @login_manager.user_loader
        def load_user(user_id):
            return db.session.get(User, int(user_id))

        db.create_all()

    # Load all ML models once at startup
    print("\n" + "=" * 50)
    print("   🚀 BOOKAI STARTUP")
    print("=" * 50)
    model_manager.load_all_models(verbose=True)

    # Make model_manager available to routes (current_app.model_manager)
    app.model_manager = model_manager

    # Register blueprints (NO url_prefix: routes already define full paths)
    from routes.api import api
    from routes.pages import pages
    from routes.books_routes import books_bp
    from routes.auth import auth

    app.register_blueprint(api)
    app.register_blueprint(pages)
    app.register_blueprint(books_bp)
    app.register_blueprint(auth)

    return app


# Create app instance
app = create_app()


if __name__ == '__main__':
    print("   📍 http://127.0.0.1:5000")
    print("   📡 API docs: http://127.0.0.1:5000/api/health")
    print("=" * 50 + "\n")

    app.run(debug=True, port=5000)
