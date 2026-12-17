"""Rutas web del módulo de emisión, registro SNIESE simulado, legalización y retiro."""

import hmac
import os
import secrets

from flask import (
    Blueprint,
    abort,
    current_app,
    flash,
    redirect,
    render_template,
    request,
    session,
    url_for,
)

from ..db import get_db
from ..services import emision, emision_demo, progreso
from .ui import mostrar_progreso

bp = Blueprint("emision", __name__)


def init_app(app):
    app.config.setdefault(
        "EMISION_DEMO", os.environ.get("CASE36982_EMISION_DEMO") == "1"
    )
    app.config.setdefault(
        "EMISION_EXIGIR_TOTP_DELEGADO", os.environ.get("CASE36982_EMISION_EXIGIR_TOTP_DELEGADO") == "1"
    )
    emision.registrar_proveedor_consulta(app)
    emision_demo.instalar(app)
    app.register_blueprint(bp)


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


def _csrf_token():
    if "emision_csrf" not in session:
        session["emision_csrf"] = secrets.token_urlsafe(32)
    return session["emision_csrf"]


def _verificar_csrf():
    esperado = session.get("emision_csrf", "")
    recibido = request.form.get("csrf", "")
    if not esperado or not hmac.compare_digest(esperado, recibido):
        abort(400)


bp.add_app_template_global(_csrf_token, "emision_csrf")


@bp.app_context_processor
def contexto_emision():
    return {
        "emision_demo": current_app.config["EMISION_DEMO"],
        "emision_actor": emision.actor_actual(),
        "etapas_legalizacion": emision.ETAPAS_LEGALIZACION,
        "roles_acta": emision.ROLES_ACTA,
        "rol_por_etapa": emision.ROL_POR_ETAPA_LEGALIZACION,
        "permisos_emision": emision.PERMISOS_POR_ACCION,
    }


def _actor_o_401():
    actor = emision.actor_actual()
    if actor is None:
        if current_app.config["EMISION_DEMO"]:
            return None
        abort(401)
    return actor


def _version_aprobada(expediente_id):
    """Versión aprobada vigente, solo para decidir qué acciones ofrece el panel.

    El servicio vuelve a validar versión, firmas y rol en cada operación.
    """
    proveedor = current_app.extensions.get("emision.expediente_aprobado")
    if proveedor is None:
        return None
    try:
        aprobado = proveedor(expediente_id)
    except Exception:  # Informativo: el panel debe mostrarse aunque falle la consulta.
        current_app.logger.exception("No se pudo leer la versión aprobada de %s", expediente_id)
        return None
    return aprobado.version if aprobado is not None else None


def _manejar_error(error, destino):
    if isinstance(error, emision.AccesoDenegado):
        flash(str(error))
        return redirect(destino), 302
    flash(str(error))
    return redirect(destino)


# --- Panel de personal (acta, resolución, lotes SNIESE, legalización y ventanilla) ----


@bp.get("/emision")
def panel():
    actor = _actor_o_401()
    if actor is None:
        return redirect(url_for("emision.demo_entrar"))
    if actor.rol == "graduado":
        return redirect(url_for("emision.retiro_titular"))
    if not actor.tiene_rol(emision.PERMISOS_POR_ACCION["panel.personal"]):
        abort(403)

    expedientes = [
        dict(f)
        for f in get_db().execute("SELECT id, alumno_ref, descripcion FROM expedientes ORDER BY id")
        if emision.puede_ver_expediente(actor, f["id"])
    ]
    permitidos = {exp["id"] for exp in expedientes}
    if len(expedientes) == 1:
        mostrar_progreso(expedientes[0]["id"])
    resumenes = [emision.resumen_expediente(exp["id"]) for exp in expedientes]
    for resumen in resumenes:
        resumen["version_aprobada"] = _version_aprobada(resumen["expediente"]["id"])

    lotes_visibles = []
    for lote in emision.listar_lotes():
        items_visibles = [item for item in lote["items"] if item["expediente_id"] in permitidos]
        if items_visibles:
            lote_filtrado = dict(lote)
            lote_filtrado["items"] = items_visibles
            lotes_visibles.append(lote_filtrado)

    alertas_visibles = [
        alerta
        for alerta in emision.listar_alertas()
        if alerta["expediente_id"] is None or alerta["expediente_id"] in permitidos
    ]
    return render_template(
        "emision/panel.html",
        resumenes=resumenes,
        lotes=lotes_visibles,
        alertas=alertas_visibles,
    )


@bp.post("/emision/expedientes/<expediente_id>/acta")
def crear_acta(expediente_id):
    actor = _actor_o_401()
    if actor is None:
        abort(401)
    _verificar_csrf()
    try:
        acta = emision.elaborar_acta(actor=actor, expediente_id=expediente_id)
        flash(f"Acta consolidada #{acta['id']} preparada para {expediente_id} (v{acta['version']}).")
    except emision.ErrorEmision as error:
        return _manejar_error(error, url_for("emision.panel"))
    return redirect(url_for("emision.panel"))


@bp.post("/emision/actas/<int:acta_id>/suscribir")
def suscribir_acta(acta_id):
    actor = _actor_o_401()
    if actor is None:
        abort(401)
    _verificar_csrf()
    try:
        version = int(request.form.get("version", "0"))
        acta = emision.suscribir_acta(actor=actor, acta_id=acta_id, version_esperada=version)
        flash(f"Suscripción registrada en acta #{acta['id']}. Estado actual: {acta['estado']}.")
    except (ValueError, emision.ErrorEmision) as error:
        return _manejar_error(error, url_for("emision.panel"))
    return redirect(url_for("emision.panel"))


@bp.post("/emision/expedientes/<expediente_id>/resolucion")
def autorizar_resolucion(expediente_id):
    actor = _actor_o_401()
    if actor is None:
        abort(401)
    _verificar_csrf()
    try:
        version = int(request.form.get("version", "0"))
        res = emision.autorizar_emision(
            actor=actor, expediente_id=expediente_id, version_esperada=version
        )
        flash(f"Resolución {res['codigo_resolucion']} autorizada y firmada.")
    except (ValueError, emision.ErrorEmision) as error:
        return _manejar_error(error, url_for("emision.panel"))
    return redirect(url_for("emision.panel"))


@bp.post("/emision/lotes/preparar")
def preparar_lote():
    actor = _actor_o_401()
    if actor is None:
        abort(401)
    _verificar_csrf()
    try:
        ids = [int(v) for v in request.form.getlist("resolucion_ids") if v.strip()]
        lote = emision.preparar_lote(actor=actor, resolucion_ids=ids)
        flash(f"Lote {lote['codigo_lote']} preparado (SHA-256: {lote['archivo_sha256'][:12]}…).")
    except (ValueError, emision.ErrorEmision) as error:
        return _manejar_error(error, url_for("emision.panel"))
    return redirect(url_for("emision.panel"))


@bp.post("/emision/lotes/<int:lote_id>/autorizar")
def autorizar_lote(lote_id):
    actor = _actor_o_401()
    if actor is None:
        abort(401)
    _verificar_csrf()
    decision = request.form.get("decision", "aprobar")
    motivo = request.form.get("motivo", "")
    try:
        lote = emision.autorizar_lote(
            actor=actor,
            lote_id=lote_id,
            aprobar=(decision == "aprobar"),
            motivo=motivo,
        )
        flash(f"Lote {lote['codigo_lote']} actualizado a estado: {lote['estado']}.")
    except emision.ErrorEmision as error:
        return _manejar_error(error, url_for("emision.panel"))
    return redirect(url_for("emision.panel"))


@bp.post("/emision/lotes/<int:lote_id>/cargar-sniese")
def cargar_sniese(lote_id):
    actor = _actor_o_401()
    if actor is None:
        abort(401)
    _verificar_csrf()
    modo = request.form.get("escenario", "ok")
    connection = get_db()
    items = connection.execute(
        """
        SELECT i.expediente_id, i.version, a.titular_ref, a.programa
        FROM emision_lote_items i
        JOIN emision_resoluciones r ON r.id = i.resolucion_id
        JOIN emision_actas a ON a.id = r.acta_id
        WHERE i.lote_id = ?
        """,
        (lote_id,),
    ).fetchall()

    if modo == "rechazo":
        respuesta = {"aceptado": False, "motivo": "Rechazo simulado por inconsistencia SNIESE"}
    else:
        registros = [
            {
                "evento_id": f"SNIESE-EV-{lote_id}-{item['expediente_id']}-V{item['version']}",
                "expediente_id": item["expediente_id"],
                "version": item["version"],
                "titular_ref": item["titular_ref"],
                "programa": item["programa"],
                "numero_registro": f"1027-2026-{item['expediente_id']}-V{item['version']}",
            }
            for item in items
        ]
        if modo == "ajeno":
            registros.append(
                {
                    "evento_id": f"SNIESE-AJENO-{lote_id}",
                    "expediente_id": "EXP-999",
                    "version": 1,
                    "titular_ref": "ALU-NO-AUTORIZADO",
                    "programa": "Carrera No Autorizada",
                    "numero_registro": "1027-2026-AJENO",
                }
            )
        respuesta = {"aceptado": True, "registros": registros}

    try:
        resultado = emision.cargar_y_conciliar_sniese(
            actor=actor, lote_id=lote_id, respuesta_sniese=respuesta
        )
        flash(
            f"Conciliación SNIESE ({resultado.estado_lote}): "
            f"{resultado.conciliados} conciliados, {resultado.discrepancias} discrepancias, "
            f"{resultado.rechazados} rechazados."
        )
    except emision.ErrorEmision as error:
        return _manejar_error(error, url_for("emision.panel"))
    return redirect(url_for("emision.panel"))


@bp.post("/emision/titulos/<int:titulo_id>/legalizar")
def legalizar_titulo(titulo_id):
    actor = _actor_o_401()
    if actor is None:
        abort(401)
    _verificar_csrf()
    etapa = request.form.get("etapa", "")
    observacion = request.form.get("observacion", "")
    try:
        titulo = emision.legalizar_etapa(
            actor=actor, titulo_id=titulo_id, etapa=etapa, observacion_traspaso=observacion
        )
        flash(f"Legalización ({etapa}) registrada. Estado del título: {titulo['estado']}.")
    except emision.ErrorEmision as error:
        return _manejar_error(error, url_for("emision.panel"))
    return redirect(url_for("emision.panel"))


@bp.post("/emision/titulos/<int:titulo_id>/custodia")
def confirmar_custodia(titulo_id):
    actor = _actor_o_401()
    if actor is None:
        abort(401)
    _verificar_csrf()
    observacion = request.form.get("observacion", "")
    try:
        titulo = emision.confirmar_custodia_y_avisar(
            actor=actor, titulo_id=titulo_id, observacion=observacion
        )
        flash(f"Título {titulo['documento_ref']} en custodia en Matriz y aviso habilitado.")
    except emision.ErrorEmision as error:
        return _manejar_error(error, url_for("emision.panel"))
    return redirect(url_for("emision.panel"))


@bp.post("/emision/titulos/<int:titulo_id>/entregar")
def entregar_titulo(titulo_id):
    actor = _actor_o_401()
    if actor is None:
        abort(401)
    _verificar_csrf()
    modalidad = request.form.get("modalidad", "personal")
    receptor_ref = request.form.get("receptor_ref", "").strip()
    cotejo_conforme = request.form.get("cotejo_conforme") == "si"
    motivo_bloqueo = request.form.get("motivo_bloqueo", "").strip() or None
    try:
        entrega = emision.registrar_entrega(
            actor=actor,
            titulo_id=titulo_id,
            modalidad=modalidad,
            receptor_ref=receptor_ref,
            cotejo_conforme=cotejo_conforme,
            motivo_bloqueo=motivo_bloqueo,
        )
        flash(f"Entrega única registrada en Matriz para receptor {entrega['receptor_ref']}.")
    except emision.ErrorEmision as error:
        return _manejar_error(error, url_for("emision.panel"))
    return redirect(url_for("emision.panel"))


# --- Portal del graduado (disponibilidad, formato presencial y revocación) ------------


@bp.get("/emision/retiro")
def retiro_titular():
    actor = _actor_o_401()
    if actor is None:
        return redirect(url_for("emision.demo_entrar"))
    if actor.rol != "graduado":
        return redirect(url_for("emision.panel"))
    titulos = emision.titulos_del_titular(actor.actor_ref)
    mostrar_progreso(progreso.expediente_del_titular(actor.actor_ref))
    return render_template(
        "emision/retiro_titular.html",
        titular=actor.actor_ref,
        titulos=titulos,
        exigir_totp=bool(current_app.config.get("EMISION_EXIGIR_TOTP_DELEGADO")),
    )


@bp.get("/emision/formato-autorizacion")
def formato_autorizacion():
    """Formato imprimible para retiro delegado presencial en matriz (sin subida de cédulas)."""
    actor = _actor_o_401()
    if actor is None:
        return redirect(url_for("emision.demo_entrar"))
    return render_template("emision/formato_autorizacion.html", actor=actor)


@bp.post("/emision/titulos/<int:titulo_id>/delegar")
def delegar_retiro(titulo_id):
    actor = _actor_o_401()
    if actor is None:
        abort(401)
    _verificar_csrf()
    try:
        emision.registrar_autorizacion_delegado(
            actor=actor,
            titulo_id=titulo_id,
            delegado_ref=request.form.get("delegado_ref", "").strip(),
            delegado_nombre=request.form.get("delegado_nombre", "").strip(),
            codigo_totp=request.form.get("totp", "").strip() or None,
        )
        flash("Referencia de retiro delegado registrada. Presentar documentos originales en Matriz.")
    except emision.ErrorEmision as error:
        return _manejar_error(error, url_for("emision.retiro_titular"))
    return redirect(url_for("emision.retiro_titular"))


@bp.post("/emision/autorizaciones/<int:autorizacion_id>/revocar")
def revocar_autorizacion(autorizacion_id):
    actor = _actor_o_401()
    if actor is None:
        abort(401)
    _verificar_csrf()
    destino = url_for("emision.retiro_titular") if actor.rol == "graduado" else url_for("emision.panel")
    try:
        emision.revocar_autorizacion_delegado(
            actor=actor,
            autorizacion_id=autorizacion_id,
            motivo=request.form.get("motivo", "").strip() or "Revocada por el titular",
        )
        flash("Autorización revocada. Ventanilla bloqueará el retiro al tercero.")
    except emision.ErrorEmision as error:
        return _manejar_error(error, destino)
    return redirect(destino)


# --- Selector de actor provisional (solo con EMISION_DEMO=1, apagado por defecto) -----


@bp.route("/emision/demo/entrar", methods=["GET", "POST"])
def demo_entrar():
    if not current_app.config["EMISION_DEMO"]:
        abort(404)
    if request.method == "POST":
        _verificar_csrf()
        actor_ref = request.form.get("actor_ref", "")
        if actor_ref not in emision_demo.ACTORES_DEMO:
            abort(400)
        session.clear()
        session["emision_demo_actor"] = actor_ref
        actor = emision_demo.ACTORES_DEMO[actor_ref]
        if actor.rol == "graduado":
            return redirect(url_for("emision.retiro_titular"))
        return redirect(url_for("emision.panel"))
    return render_template("emision/demo_entrar.html", actores=emision_demo.ACTORES_DEMO)


@bp.post("/emision/demo/salir")
def demo_salir():
    if not current_app.config["EMISION_DEMO"]:
        abort(404)
    _verificar_csrf()
    session.clear()
    return redirect(url_for("emision.demo_entrar"))
