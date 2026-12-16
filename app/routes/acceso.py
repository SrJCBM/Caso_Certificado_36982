"""Entrada, salida, segundo factor y recuperación."""

from flask import (
    Blueprint, abort, flash, g, make_response, redirect, render_template, request, session,
    url_for,
)

from ..services import acceso
from ..services.consulta import LimiteIntentos, _ahora
from .consulta import _limitar, _qr_svg, _verificar_csrf, cabeceras_seguras

bp = Blueprint("acceso", __name__, url_prefix="/acceso")
bp.after_request(cabeceras_seguras)


def init_app(app):
    acceso.init_app(app)
    app.extensions["acceso.limite_origen"] = LimiteIntentos(
        app.config.get("ACCESO_LIMITE_ORIGEN", 20), 300)
    app.register_blueprint(bp)


@bp.before_app_request
def cargar_sesion():
    token = session.get("acceso_token")
    g.acceso_sesion = acceso.cargar_sesion(token) if token else None


@bp.app_errorhandler(401)
def sin_sesion(error):
    return cabeceras_seguras(make_response(render_template("acceso/entrar.html", error=None), 401))


def _sesion_o_401():
    if g.acceso_sesion is None:
        abort(401)
    return g.acceso_sesion


def _abrir(token):
    session.clear()  # También renueva el token CSRF.
    session["acceso_token"] = token


def _verificar_envio():
    _verificar_csrf()
    _limitar("acceso.limite_origen", request.remote_addr)


@bp.route("/entrar", methods=["GET", "POST"])
def entrar():
    if request.method == "GET":
        if g.acceso_sesion is not None:
            return redirect(url_for("acceso.cuenta"))
        return render_template("acceso/entrar.html", error=None)
    _verificar_envio()
    token = acceso.iniciar_sesion(
        request.form.get("usuario", "").strip(), request.form.get("clave", ""))
    if token is None:
        error = "Usuario o contraseña no válidos, o cuenta bloqueada temporalmente."
        return render_template("acceso/entrar.html", error=error), 401
    _abrir(token)
    return redirect(url_for("acceso.cuenta"))


@bp.post("/salir")
def salir():
    _verificar_csrf()
    if g.acceso_sesion is not None:
        acceso.cerrar_sesion(g.acceso_sesion)
    session.clear()
    return redirect(url_for("acceso.entrar"))


@bp.get("/cuenta")
def cuenta():
    sesion = _sesion_o_401()
    if sesion["nivel"] == "parcial":
        paso = "segundo_factor" if sesion["totp_activo"] else "authenticator"
        return redirect(url_for(f"acceso.{paso}"))
    return render_template(
        "acceso/cuenta.html", usuario=sesion, rol=acceso.ROLES[sesion["rol"]],
        es_graduado=sesion["rol"] == acceso.GRADUADO)


@bp.route("/segundo-factor", methods=["GET", "POST"])
def segundo_factor():
    sesion = _sesion_o_401()
    if sesion["nivel"] == "completa" or not sesion["totp_activo"]:
        return redirect(url_for("acceso.cuenta"))
    if request.method == "GET":
        return render_template("acceso/codigo.html", recuperar=False, error=None)
    _verificar_envio()
    token = acceso.completar_sesion(sesion["ref"], request.form.get("codigo", "").strip())
    if token is None:
        error = "Código no válido o ya utilizado, o cuenta bloqueada temporalmente."
        return render_template("acceso/codigo.html", recuperar=False, error=error), 403
    _abrir(token)
    return redirect(url_for("acceso.cuenta"))


@bp.route("/authenticator", methods=["GET", "POST"])
def authenticator():
    sesion = _sesion_o_401()
    if sesion["totp_activo"]:
        return redirect(url_for("acceso.cuenta"))
    if _ahora() - sesion["creada_epoch"] > acceso.ALTA_RECIENTE:
        acceso.cerrar_sesion(sesion)
        session.clear()
        flash("Vuelve a entrar para vincular Authenticator.")
        return redirect(url_for("acceso.entrar"))
    error = None
    if request.method == "POST":
        _verificar_envio()
        alta = acceso.confirmar_alta(sesion["ref"], request.form.get("codigo", "").strip())
        if alta is not None:
            token, codigos = alta
            _abrir(token)
            return render_template("acceso/codigos.html", codigos=codigos)
        error = "El código no coincide. Espera el siguiente código y vuelve a intentarlo."
    uri, secreto = acceso.preparar_alta(sesion["ref"], conservar=error is not None)
    return render_template(
        "acceso/authenticator.html", qr=_qr_svg(uri), secreto=secreto, error=error
    ), 403 if error else 200


@bp.route("/recuperar", methods=["GET", "POST"])
def recuperar():
    sesion = _sesion_o_401()
    if not sesion["totp_activo"]:
        return redirect(url_for("acceso.cuenta"))
    if request.method == "GET":
        return render_template("acceso/codigo.html", recuperar=True, error=None)
    _verificar_envio()
    token = acceso.recuperar(sesion["ref"], request.form.get("codigo", ""))
    if token is None:
        error = "Código de recuperación no válido, o cuenta bloqueada temporalmente."
        return render_template("acceso/codigo.html", recuperar=True, error=error), 403
    _abrir(token)
    flash("El Authenticator anterior quedó desvinculado. Vincula el nuevo.")
    return redirect(url_for("acceso.authenticator"))
