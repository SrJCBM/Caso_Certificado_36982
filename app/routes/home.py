"""Página de inicio y comprobación de disponibilidad."""

from flask import Blueprint, render_template

from ..db import get_db
from ..services import acceso, expedientes, progreso
from .ui import mostrar_progreso

bp = Blueprint("home", __name__)


@bp.get("/")
def index():
    usuario = acceso.usuario_actual()
    pendientes = []
    if usuario is not None and usuario["rol"] == acceso.GRADUADO:
        mostrar_progreso(progreso.expediente_del_titular(usuario["ref"]))
    else:
        actor = expedientes.actor_actual()
        if actor is not None and actor.roles:
            pendientes = expedientes.bandeja(actor)
    return render_template("index.html", pendientes=pendientes)


@bp.get("/salud")
def health():
    get_db().execute("SELECT 1").fetchone()
    return {"estado": "disponible", "entorno": "prototipo"}
