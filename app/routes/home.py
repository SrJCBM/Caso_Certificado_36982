"""Página de inicio y comprobación de disponibilidad."""

from flask import Blueprint, render_template

from ..db import get_db

bp = Blueprint("home", __name__)


@bp.get("/")
def index():
    return render_template("index.html")


@bp.get("/salud")
def health():
    get_db().execute("SELECT 1").fetchone()
    return {"estado": "disponible", "entorno": "prototipo"}
