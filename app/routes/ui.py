"""Contexto común de la interfaz: persona en sesión, menú por rol y avance del trámite."""

import re

from flask import current_app, g, render_template, request

from ..services import acceso, emision, expedientes, progreso

# Entrada del menú que queda marcada para cada vista (coincidencia exacta o por prefijo).
_ACTIVO = {
    "home.index": "home.index",
    "emision.retiro_titular": "emision.retiro_titular",
    "emision.formato_autorizacion": "emision.retiro_titular",
    "consulta.mis_documentos": "consulta.mis_documentos",
    "consulta.compartir": "consulta.mis_documentos",
    "consulta.verificar": "consulta.verificar",
    "consulta.cotejo": "consulta.verificar",
    "consulta.cotejo_formulario": "consulta.verificar",
    "acceso.entrar": "acceso.entrar",
}
_ACTIVO_PREFIJO = {
    "expedientes.": "expedientes.bandeja",
    "emision.": "emision.panel",
    "acceso.": "acceso.cuenta",
}


_ERRORES = {
    400: ("Solicitud no válida", "El formulario venció o se envió dos veces. Vuelve a la página "
          "anterior, recárgala e inténtalo de nuevo."),
    403: ("Sin permiso para esta página", "Tu rol no tiene acceso a este expediente o a esta acción. "
          "Si crees que es un error, pide la asignación a la Unidad de Registro."),
    404: ("Página no encontrada", "El enlace no existe o ya no está disponible."),
    429: ("Demasiados intentos", "Por seguridad pausamos los intentos desde esta conexión. "
          "Espera unos minutos y vuelve a intentarlo."),
}


def init_app(app):
    app.context_processor(_contexto)
    for codigo in _ERRORES:
        app.register_error_handler(codigo, _pagina_error)


def _pagina_error(error):
    """Páginas de error con el diseño común. No revelan detalles internos."""
    titulo, detalle = _ERRORES[error.code]
    return render_template("ui/error.html", codigo=error.code, titulo=titulo, detalle=detalle), error.code


def mostrar_progreso(expediente_id):
    """Llamar después de autorizar el acceso: la barra superior muestra ese expediente."""
    g.ui_progreso_expediente = expediente_id


def _iniciales(nombre):
    partes = [p for p in re.split(r"[.\-_\s]+", nombre or "") if p and not p.isdigit()]
    return "".join(p[0] for p in partes[:2]).upper() or "?"


def _usuario():
    sesion = acceso.usuario_actual()
    if sesion is not None:
        nombre, rol, con_sesion = sesion["usuario"], sesion["rol"], True
    else:
        # Sin sesión de acceso: identidades provisionales de los modos demo o de las pruebas.
        con_sesion = False
        actor = emision.actor_actual()
        if actor is not None:
            nombre, rol = actor.actor_ref, actor.rol
        else:
            actor = expedientes.actor_actual()
            if actor is None:
                return None
            roles = sorted(actor.roles)
            nombre = actor.ref
            rol = next((clave for clave, corto in acceso.ROLES_EXPEDIENTES.items() if corto in roles),
                       roles[0] if roles else "")
    return {
        "nombre": nombre,
        "rol": rol,
        "rol_nombre": acceso.ROLES.get(rol) or expedientes.ROLES.get(rol, rol),
        "iniciales": _iniciales(nombre),
        "graduado": rol == acceso.GRADUADO,
        "sesion": con_sesion,
    }


def _menu(usuario):
    items = [("home.index", "Inicio", "inicio")]
    if usuario is None:
        items.append(("consulta.verificar", "Verificar documento", "verificar"))
        if g.get("acceso_sesion") is None:  # Con sesión a medio abrir, "Entrar" solo confunde.
            items.append(("acceso.entrar", "Entrar", "entrar"))
    elif usuario["graduado"]:
        items += [("consulta.mis_documentos", "Mis documentos", "documentos"),
                  ("emision.retiro_titular", "Retiro del título", "retiro"),
                  ("consulta.verificar", "Verificar documento", "verificar")]
    else:
        if usuario["rol"] in acceso.ROLES_EXPEDIENTES or usuario["rol"] in expedientes.ROLES:
            items.append(("expedientes.bandeja", "Expedientes", "expedientes"))
        if usuario["rol"] in emision.PERMISOS_POR_ACCION["panel.personal"]:
            items.append(("emision.panel", "Emisión y registro", "emision"))
        items.append(("consulta.verificar", "Verificar documento", "verificar"))
    if usuario is not None and usuario["sesion"]:
        items.append(("acceso.cuenta", "Mi cuenta", "cuenta"))

    endpoint = request.endpoint or ""
    activo = _ACTIVO.get(endpoint) or next(
        (destino for prefijo, destino in _ACTIVO_PREFIJO.items() if endpoint.startswith(prefijo)), None)
    return [{"endpoint": e, "texto": t, "icono": i, "activo": e == activo} for e, t, i in items]


def _progreso():
    expediente_id = g.get("ui_progreso_expediente")
    if not expediente_id:
        return None
    if "ui_progreso" not in g:
        try:
            g.ui_progreso = progreso.del_expediente(expediente_id)
        except Exception:  # La barra es informativa: no debe impedir mostrar la página.
            current_app.logger.exception("No se pudo calcular el avance de %s", expediente_id)
            g.ui_progreso = None
    return g.ui_progreso


def _contexto():
    usuario = _usuario()
    menu = _menu(usuario)
    seccion = next((item["texto"] for item in menu if item["activo"]), None)
    return {"ui_usuario": usuario, "ui_menu": menu, "ui_seccion": seccion,
            "ui_progreso": _progreso(), "ui_roles": acceso.ROLES}
