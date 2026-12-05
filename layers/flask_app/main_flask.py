"""Point d'entrée WSGI : gunicorn main_flask:app"""
import os

from yshops import create_app

app = create_app()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.getenv("FLASK_PORT", "8000")), debug=os.getenv("FLASK_DEBUG") == "1")
