"""Entry point: python main.py"""
from app import create_app
from app.config import ENV_FILE

app = create_app()

if __name__ == "__main__":
    # extra_files: in debug mode, editing .env restarts the server so new values
    # (e.g. a changed AI_API_KEY) are picked up without a manual restart.
    app.run(debug=app.config["DEBUG"], port=app.config["PORT"], extra_files=[ENV_FILE])
