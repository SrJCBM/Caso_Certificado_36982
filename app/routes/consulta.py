"""Verificador público por QR y gestión de consultas del titular."""

from datetime import datetime, timedelta, timezone
import hmac
import os
import secrets

from flask import (
    Blueprint, abort, current_app, flash, redirect, render_template, request,
    session, url_for,
)
from markupsafe import Markup
import segno
from werkzeug.middleware.proxy_fix import ProxyFix

from ..services import consulta, consulta_demo

bp = Blueprint("consulta", __name__)

ECUADOR = timezone(timedelta(hours=-5), "UTC−5")


def init_app(app):
    app.config.setdefault(
        "CONSULTA_DEMO", os.environ.get("CASE36982_CONSULTA_DEMO") == "1"
    )
    app.config.setdefault("CONSULTA_URL_BASE", os.environ.get("CASE36982_URL_BASE"))
    app.config.setdefault("CONSULTA_LIMITE_PUBLICO", 30)
    app.config.setdefault("CONSULTA_LIMITE_TOTP", 5)
    app.extensions["consulta.limite_publico"] = consulta.LimiteIntentos(
        app.config["CONSULTA_LIMITE_PUBLICO"], 60
    )
    app.extensions["consulta.limite_totp"] = consulta.LimiteIntentos(
        app.config["CONSULTA_LIMITE_TOTP"], 300
    )
    if os.environ.get("CASE36982_PROXY") == "1":
        # Solo detrás del proxy de compose.lan.yaml: confía en exactamente un salto para
        # obtener la IP real del cliente (límite de intentos) y el esquema HTTPS.
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)
        app.config["SESSION_COOKIE_SECURE"] = True
    consulta_demo.instalar(app)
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


@bp.app_template_filter("hora_local")
def hora_local(epoch):
    return datetime.fromtimestamp(epoch, ECUADOR).strftime("%d/%m/%Y %H:%M:%S (UTC−5)")


@bp.app_context_processor
def utilidades():
    return {"consulta_tipos": consulta.TIPOS, "consulta_demo": current_app.config["CONSULTA_DEMO"]}


def _ahora_texto():
    return datetime.now(ECUADOR).strftime("%d/%m/%Y %H:%M:%S (UTC−5)")


def _url_externa(endpoint, **valores):
    base = current_app.config.get("CONSULTA_URL_BASE")
    ruta = url_for(endpoint, **valores)
    return base.rstrip("/") + ruta if base else url_for(endpoint, _external=True, **valores)


def _qr_svg(contenido):
    svg = segno.make(contenido, error="m").svg_inline(scale=5, border=2, dark="#111")
    return Markup(svg)


def _limitar(nombre, clave):
    if not current_app.extensions[nombre].permitir(clave):
        abort(429)


def _csrf_token():
    if "consulta_csrf" not in session:
        session["consulta_csrf"] = secrets.token_urlsafe(32)
    return session["consulta_csrf"]


def _verificar_csrf():
    esperado = session.get("consulta_csrf", "")
    recibido = request.form.get("csrf", "")
    if not esperado or not hmac.compare_digest(esperado, recibido):
        abort(400)


bp.add_app_template_global(_csrf_token, "consulta_csrf")


def _titular_o_401():
    titular = consulta.identidad_actual()
    if titular is None:
        if current_app.config["CONSULTA_DEMO"]:
            return None
        abort(401)
    return titular


# --- Público ---------------------------------------------------------------------------


@bp.get("/verificar")
def verificar():
    codigo = request.args.get("codigo", "").strip()
    resultado = None
    if codigo:
        _limitar("consulta.limite_publico", request.remote_addr)
        resultado = consulta.consultar_estado(codigo)
    return render_template(
        "consulta/verificar.html", codigo=codigo, resultado=resultado, consultado=_ahora_texto()
    )


@bp.get("/cotejo")
def cotejo_formulario():
    # La referencia viaja en el fragmento (#...): el servidor no la recibe al abrir la página.
    return render_template("consulta/cotejo.html", resultado=None)


@bp.post("/cotejo")
def cotejo():
    _limitar("consulta.limite_publico", request.remote_addr)
    resultado = consulta.cotejar(
        referencia=request.form.get("referencia", "").strip(),
        nombre=request.form.get("nombre", ""),
        programa=request.form.get("programa", ""),
        identificador=request.form.get("identificador", ""),
    )
    return render_template("consulta/cotejo.html", resultado=resultado, consultado=_ahora_texto())


# --- Titular ---------------------------------------------------------------------------


@bp.get("/consulta/mis-documentos")
def mis_documentos():
    titular = _titular_o_401()
    if titular is None:
        return redirect(url_for("consulta.demo_entrar"))
    documentos = [
        {
            "codigo": fila["codigo_publico"],
            "tipo": fila["tipo"],
            "doc": doc,
            "etiqueta": consulta.ESTADOS_PUBLICOS.get(doc.estado, "Sin validar"),
            "compartible": doc.estado in consulta.ESTADOS_COMPARTIBLES,
            "url": _url_externa("consulta.verificar", codigo=fila["codigo_publico"]),
        }
        for fila, doc in consulta.documentos_del_titular(titular)
    ]
    for item in documentos:
        item["qr"] = _qr_svg(item["url"])
    return render_template(
        "consulta/mis_documentos.html",
        titular=titular,
        documentos=documentos,
        permisos=consulta.permisos_activos(titular),
    )


@bp.route("/consulta/documentos/<codigo>/compartir", methods=["GET", "POST"])
def compartir(codigo):
    titular = _titular_o_401()
    if titular is None:
        return redirect(url_for("consulta.demo_entrar"))
    if request.method == "GET":
        return render_template("consulta/compartir.html", codigo=codigo, error=None)

    _verificar_csrf()
    _limitar("consulta.limite_totp", titular)
    try:
        permiso = consulta.autorizar_consulta(
            titular_ref=titular,
            codigo_publico=codigo,
            codigo_totp=request.form.get("totp", "").strip(),
        )
    except consulta.ConsultaDenegada as error:
        return render_template("consulta/compartir.html", codigo=codigo, error=str(error)), 403

    enlace = _url_externa("consulta.cotejo_formulario") + "#" + permiso.referencia
    return render_template(
        "consulta/qr_temporal.html",
        permiso=permiso,
        enlace=enlace,
        qr=_qr_svg(enlace),
    )


@bp.post("/consulta/permisos/<int:permiso_id>/revocar")
def revocar(permiso_id):
    titular = _titular_o_401()
    if titular is None:
        abort(401)
    _verificar_csrf()
    if consulta.revocar_permiso(titular_ref=titular, permiso_id=permiso_id):
        flash("La consulta temporal quedó anulada.")
    else:
        flash("La consulta ya no estaba disponible.")
    return redirect(url_for("consulta.mis_documentos"))


# --- Identidad provisional (solo modo demo) ---------------------------------------------


@bp.route("/consulta/demo/entrar", methods=["GET", "POST"])
def demo_entrar():
    if not current_app.config["CONSULTA_DEMO"]:
        abort(404)
    if request.method == "POST":
        _verificar_csrf()
        titular = request.form.get("titular")
        if titular not in consulta_demo.TITULARES:
            abort(400)
        session.clear()
        session["consulta_demo_titular"] = titular
        return redirect(url_for("consulta.mis_documentos"))
    return render_template("consulta/demo_entrar.html", titulares=consulta_demo.TITULARES)


@bp.post("/consulta/demo/salir")
def demo_salir():
    if not current_app.config["CONSULTA_DEMO"]:
        abort(404)
    _verificar_csrf()
    session.clear()
    return redirect(url_for("consulta.demo_entrar"))
