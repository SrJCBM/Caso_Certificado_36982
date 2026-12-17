"""Punto de entrada de la aplicación de titulación."""

import os
from pathlib import Path

from flask import Flask

from . import db
from .routes import acceso, consulta, emision, expedientes, ui
from .routes.home import bp as home_bp
from .services import crypto_provider


def create_app(test_config=None):
    app = Flask(__name__, instance_relative_config=True)
    data_dir = Path(os.environ.get("CASE36982_DATA_DIR", app.instance_path))
    app.config.from_mapping(DATABASE=data_dir / "caso.sqlite3")
    if test_config is not None:
        app.config.update(test_config)

    db.init_app(app)
    crypto_provider.init_app(app)
    app.register_blueprint(home_bp)
    acceso.init_app(app)
    expedientes.init_app(app)
    consulta.init_app(app)
    emision.init_app(app)
    ui.init_app(app)
    with app.app_context():
        db.init_schema()

    return app
