"""Bandejas del personal: informe de Carrera, conformación, revisión y constancia."""

from datetime import datetime
from functools import wraps
import hmac
import os
import secrets

from flask import (
    Blueprint, abort, current_app, flash, g, redirect, render_template, request, session,
    url_for,
)

from ..services import expedientes, expedientes_demo
from ..services.expedientes import OperacionDenegada, Respaldo
from .ui import mostrar_progreso

bp = Blueprint("expedientes", __name__, url_prefix="/expedientes")

LIMITE_SOLICITUD_BYTES = (expedientes.MAXIMO_RESPALDOS + 1) * expedientes.LIMITE_RESPALDO_BYTES


def init_app(app):
    app.config.setdefault(
        "EXPEDIENTES_DEMO", os.environ.get("CASE36982_EXPEDIENTES_DEMO") == "1"
    )
    expedientes_demo.instalar(app)
    # Implementación real del contrato del módulo QR: reemplaza la respuesta de prueba.
    app.extensions.setdefault("consulta.proveedores", {})["constancia"] = (
        expedientes.proveedor_constancia
    )
    # Contrato con emisión: reemplaza los respaldos de prueba de su modo demo.
    app.extensions["emision.expediente_aprobado"] = expedientes.expediente_para_emision
    app.extensions["emision.caducar_constancia"] = expedientes.caducar_constancia_por_titulo
    app.register_blueprint(bp)


@bp.before_request
def limitar_solicitud():
    # Antes de leer el formulario: acota el tamaño total de los respaldos enviados.
    request.max_content_length = LIMITE_SOLICITUD_BYTES


@bp.after_request
def cabeceras_seguras(response):
    response.headers["Cache-Control"] = "no-store"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; img-src 'self' data:; frame-ancestors 'none'; "
        "form-action 'self'; base-uri 'none'"
    )
    return response


@bp.app_template_filter("fecha_local")
def fecha_local(iso):
    if not iso:
        return ""
    momento = datetime.fromisoformat(iso.replace("Z", "+00:00"))
    return momento.astimezone(expedientes.ECUADOR).strftime("%d/%m/%Y %H:%M (UTC−5)")


@bp.app_context_processor
def utilidades():
    return {
        "roles_personal": expedientes.ROLES,
        "estados_expediente": expedientes.ESTADOS,
        "expedientes_demo": current_app.config["EXPEDIENTES_DEMO"],
    }


def _csrf_token():
    if "expedientes_csrf" not in session:
        session["expedientes_csrf"] = secrets.token_urlsafe(32)
    return session["expedientes_csrf"]


bp.add_app_template_global(_csrf_token, "expedientes_csrf")


def _verificar_csrf():
    esperado = session.get("expedientes_csrf", "")
    if not esperado or not hmac.compare_digest(esperado, request.form.get("csrf", "")):
        abort(400)


def requiere_personal(vista):
    @wraps(vista)
    def envoltura(*args, **kwargs):
        actor = expedientes.actor_actual()
        if actor is None:
            if current_app.config["EXPEDIENTES_DEMO"]:
                return redirect(url_for("expedientes.demo_entrar"))
            abort(401)
        if not set(actor.roles) & set(expedientes.ROLES):
            abort(403)
        g.actor = actor
        if request.method == "POST":
            _verificar_csrf()
        return vista(*args, **kwargs)
    return envoltura


def _expediente_visible(expediente_id):
    if expedientes.expediente(expediente_id) is None:
        abort(404)
    if not expedientes.puede_ver(g.actor, expediente_id):
        abort(403)


def _marcados(opciones):
    return {clave: request.form.get(clave) == "si" for clave in opciones}


def _volver(expediente_id):
    return redirect(url_for("expedientes.detalle", expediente_id=expediente_id))


# --- Bandeja y detalle -----------------------------------------------------------------


@bp.get("/")
@requiere_personal
def bandeja():
    return render_template("expedientes/bandeja.html", filas=expedientes.bandeja(g.actor))


@bp.get("/<expediente_id>")
@requiere_personal
def detalle(expediente_id):
    _expediente_visible(expediente_id)
    mostrar_progreso(expediente_id)
    versiones = expedientes.historial(expediente_id)
    estado = versiones[0].estado if versiones else "sin_informe"
    return render_template(
        "expedientes/detalle.html",
        expediente=expedientes.expediente(expediente_id),
        versiones=versiones,
        vigente=versiones[0] if versiones else None,
        estado=estado,
        constancias=expedientes.constancias(expediente_id),
        requisitos_administrativos=expedientes.REQUISITOS_ADMINISTRATIVOS,
    )


# --- Carrera ---------------------------------------------------------------------------


@bp.route("/<expediente_id>/informe", methods=["GET", "POST"])
@requiere_personal
def informe(expediente_id):
    _expediente_visible(expediente_id)
    mostrar_progreso(expediente_id)
    if "carrera" not in g.actor.roles:
        abort(403)
    versiones = expedientes.historial(expediente_id)
    vigente = versiones[0] if versiones else None
    datos = dict(vigente.contenido) if vigente and vigente.contenido else {}
    error = None

    if request.method == "POST":
        base = request.form.get("version_base", "")
        try:
            numero = expedientes.registrar_informe(
                g.actor, expediente_id,
                nombre_titular=request.form.get("nombre_titular"),
                programa=request.form.get("programa"),
                requisitos=_marcados(expedientes.REQUISITOS_ACADEMICOS),
                respaldos=[
                    Respaldo(archivo.filename, archivo.read(expedientes.LIMITE_RESPALDO_BYTES + 1))
                    for archivo in request.files.getlist("respaldos") if archivo.filename
                ],
                conservar=request.form.getlist("conservar"),
                motivo=request.form.get("motivo"),
                version_base=int(base) if base.isdigit() else None,
            )
        except OperacionDenegada as denegada:
            error = str(denegada)
            datos.update(nombre_titular=request.form.get("nombre_titular", ""),
                         programa=request.form.get("programa", ""))
        else:
            flash(f"Versión {numero} registrada y firmada por Carrera.")
            return _volver(expediente_id)

    return render_template(
        "expedientes/informe.html",
        expediente=expedientes.expediente(expediente_id),
        vigente=vigente,
        datos=datos,
        error=error,
        requisitos=expedientes.REQUISITOS_ACADEMICOS,
        limite_mb=expedientes.LIMITE_RESPALDO_BYTES // (1024 * 1024),
    ), (403 if error else 200)


# --- Secretaría, Registro y UREG ----------------------------------------------------------


@bp.post("/<expediente_id>/versiones/<int:version>/conformar")
@requiere_personal
def conformar(expediente_id, version):
    _expediente_visible(expediente_id)
    try:
        expedientes.conformar(g.actor, expediente_id, version=version,
                              requisitos=_marcados(expedientes.REQUISITOS_ADMINISTRATIVOS))
    except OperacionDenegada as denegada:
        flash(str(denegada), "error")
    else:
        flash(f"Versión {version} conformada y firmada por Secretaría Académica.")
    return _volver(expediente_id)


@bp.post("/<expediente_id>/versiones/<int:version>/revision")
@requiere_personal
def revision(expediente_id, version):
    _expediente_visible(expediente_id)
    decision = request.form.get("decision", "")
    try:
        expedientes.revisar(g.actor, expediente_id, version=version, decision=decision,
                            motivo=request.form.get("motivo"))
    except OperacionDenegada as denegada:
        flash(str(denegada), "error")
    else:
        flash("Revisión firmada: " + ("aprobada." if decision == "aprobada"
                                      else "observada. La constancia queda pendiente."))
    return _volver(expediente_id)


@bp.post("/<expediente_id>/constancia")
@requiere_personal
def constancia(expediente_id):
    _expediente_visible(expediente_id)
    try:
        identificador = expedientes.emitir_constancia(g.actor, expediente_id)
    except OperacionDenegada as denegada:
        flash(str(denegada), "error")
    else:
        flash(f"Constancia {identificador} emitida y firmada por UREG.")
    return _volver(expediente_id)


# --- Identidad provisional (solo modo demo) -------------------------------------------------


@bp.route("/demo/entrar", methods=["GET", "POST"])
def demo_entrar():
    if not current_app.config["EXPEDIENTES_DEMO"]:
        abort(404)
    if request.method == "POST":
        _verificar_csrf()
        actor_ref = request.form.get("actor")
        if actor_ref not in expedientes_demo.PERSONAL:
            abort(400)
        session[expedientes_demo.SESION] = actor_ref
        return redirect(url_for("expedientes.bandeja"))
    return render_template("expedientes/demo_entrar.html", personal=expedientes_demo.PERSONAL)


@bp.post("/demo/salir")
def demo_salir():
    if not current_app.config["EXPEDIENTES_DEMO"]:
        abort(404)
    _verificar_csrf()
    session.pop(expedientes_demo.SESION, None)
    return redirect(url_for("expedientes.demo_entrar"))
