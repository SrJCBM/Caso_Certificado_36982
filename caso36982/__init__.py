"""Punto de entrada de la aplicación de titulación."""

import os
from pathlib import Path

from flask import Flask, render_template

from . import db


def create_app(test_config=None):
    app = Flask(__name__, instance_relative_config=True)
    data_dir = Path(os.environ.get("CASE36982_DATA_DIR", app.instance_path))
    app.config.from_mapping(DATABASE=data_dir / "caso.sqlite3")
    if test_config is not None:
        app.config.update(test_config)

    db.init_app(app)
    with app.app_context():
        db.init_schema()

    @app.get("/")
    def index():
        return render_template("index.html")

    @app.get("/salud")
    def health():
        db.get_db().execute("SELECT 1").fetchone()
        return {"estado": "disponible", "entorno": "prototipo"}

    return app
