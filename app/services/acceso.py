"""Cuentas, sesiones, permisos y segundo factor TOTP.

Lo que usan los demás módulos:

``requiere(*roles)``
    Decorador de rutas. Exige sesión completa y rol. Si la ruta tiene un parámetro
    llamado ``expediente_id``, exige además que el expediente sea propio o asignado.
``autorizar(*roles, expediente_id=None)``
    La misma comprobación cuando el expediente no viene en la URL. Devuelve el usuario.
    Llamarla antes de abrir la transacción: al denegar confirma su evento de auditoría.
``usuario_actual()``
    Fila del usuario (``ref``, ``usuario``, ``rol``) o ``None``.
``validar_totp(ref, codigo)``
    Valida y reserva el intervalo con ``get_db()`` sin confirmar. El llamador confirma.

La etapa del trámite y la separación de funciones («quien prepara no autoriza») dependen
del estado de cada documento, así que las comprueba el módulo que lo administra.
"""

import base64
from dataclasses import dataclass
from functools import cache, wraps
import hashlib
import hmac
import os
from pathlib import Path
import re
import secrets

import click
from cryptography.exceptions import InvalidKey
from cryptography.fernet import Fernet, InvalidToken
from cryptography.hazmat.primitives.hashes import SHA1
from cryptography.hazmat.primitives.kdf.argon2 import Argon2id
from cryptography.hazmat.primitives.twofactor.totp import TOTP
from flask import abort, current_app, g
from flask.cli import with_appcontext

from ..db import get_db
from .auditoria import registrar_evento
from .consulta import _ahora

GRADUADO = "graduado"
ROLES = {
    GRADUADO: "Graduado",
    "director_carrera": "Director de carrera",
    "tecnico_registro": "Técnico de Registro",
    "firmante_ureg": "Firmante UREG",
    "secretario_academico": "Secretario Académico",
    "director_registro": "Director de la Unidad de Registro",
    "director_departamento": "Director de departamento",
    "operador_sniese": "Operador SNIESE",
    "operador_entrega": "Operador de entrega en ventanilla",
    "secretaria_general": "Secretaría General",
    "vicerrectorado": "Vicerrectorado",
    "rectorado": "Rectorado",
}
# Nombres que usa el módulo de expedientes para los mismos roles.
ROLES_EXPEDIENTES = {
    "director_carrera": "carrera",
    "secretario_academico": "secretaria",
    "tecnico_registro": "registro",
    "firmante_ureg": "ureg",
}

PASO_TOTP = 30
MAX_FALLOS = 5
BLOQUEO_SEGUNDOS = 15 * 60
INACTIVIDAD_PERSONAL = 15 * 60
INACTIVIDAD_GRADUADO = 30 * 60
DURACION_MAXIMA = 8 * 3600
ALTA_RECIENTE = 10 * 60
MAX_CLAVE = 128
CODIGOS_RECUPERACION = 8

# (ref, usuario, rol, clave de firma). Las referencias y claves son las que preparan
# «expedientes-demo» y «emision-demo». El personal solo recibe EXP-017.
CUENTAS_DEMO = (
    ("ALU-DEMO-017", "ana.quishpe", GRADUADO, None),
    ("ALU-DEMO-018", "luis.andrade", GRADUADO, None),
    ("carrera-demo", "carrera-demo", "director_carrera", "carrera-demo-1"),
    ("secretaria-demo", "secretaria-demo", "secretario_academico", "secretaria-demo-1"),
    ("registro-demo", "registro-demo", "tecnico_registro", "registro-demo-1"),
    ("ureg-demo", "ureg-demo", "firmante_ureg", "ureg-demo-1"),
    ("dir-ureg-01", "dir-ureg-01", "director_registro", "dir-ureg-1"),
    ("dir-dept-01", "dir-dept-01", "director_departamento", "dir-dept-1"),
    ("op-sniese-01", "op-sniese-01", "operador_sniese", "op-sniese-1"),
    ("ventanilla-01", "ventanilla-01", "operador_entrega", None),
    ("sec-gen-01", "sec-gen-01", "secretaria_general", "sec-gen-1"),
    ("vicerrec-01", "vicerrec-01", "vicerrectorado", "vicerrec-1"),
    ("rector-01", "rector-01", "rectorado", "rector-1"),
)


def _sha256(texto):
    return hashlib.sha256(texto.encode("utf-8")).hexdigest()


def _usuario(ref):
    return get_db().execute("SELECT * FROM usuarios WHERE ref = ?", (ref,)).fetchone()


def _disponible(usuario):
    return (
        usuario is not None
        and usuario["activo"] == 1
        and usuario["bloqueado_hasta"] <= _ahora()
    )


# --- Contraseñas -----------------------------------------------------------------------


def cifrar_clave(clave):
    return Argon2id(
        salt=os.urandom(16), length=32, iterations=3, lanes=4, memory_cost=64 * 1024
    ).derive_phc_encoded(clave.encode("utf-8"))


def _clave_valida(phc, clave):
    try:
        Argon2id.verify_phc_encoded(clave.encode("utf-8"), phc)
    except InvalidKey:
        return False
    return True


@cache
def _phc_ficticio():
    """Igualar el tiempo de respuesta cuando el usuario no existe."""
    return cifrar_clave(secrets.token_urlsafe(16))


def _registrar_fallo(ref, columna):
    """Sumar un fallo y bloquear la cuenta al llegar al máximo. ``columna`` es interna."""
    get_db().execute(
        f"""
        UPDATE usuarios SET
            bloqueado_hasta = CASE WHEN {columna} + 1 >= ? THEN ? ELSE bloqueado_hasta END,
            {columna} = CASE WHEN {columna} + 1 >= ? THEN 0 ELSE {columna} + 1 END
        WHERE ref = ?
        """,
        (MAX_FALLOS, _ahora() + BLOQUEO_SEGUNDOS, MAX_FALLOS, ref),
    )


# --- Sesiones --------------------------------------------------------------------------


def _crear_sesion(ref, nivel):
    """Crear una sesión revocable. La base solo guarda la huella del token."""
    token = secrets.token_urlsafe(32)
    ahora = _ahora()
    connection = get_db()
    connection.execute("DELETE FROM sesiones WHERE creada_epoch <= ?", (ahora - DURACION_MAXIMA,))
    connection.execute(
        "INSERT INTO sesiones VALUES (?, ?, ?, ?, ?)", (_sha256(token), ref, nivel, ahora, ahora)
    )
    return token


def iniciar_sesion(nombre, clave):
    """Devolver el token de una sesión nueva o ``None``, sin indicar qué falló."""
    connection = get_db()
    usuario = connection.execute("SELECT * FROM usuarios WHERE usuario = ?", (nombre,)).fetchone()
    phc = usuario["clave_phc"] if usuario else _phc_ficticio()
    valida = len(clave) <= MAX_CLAVE and _clave_valida(phc, clave)
    with connection:
        connection.execute("BEGIN IMMEDIATE")
        # Releer: otra solicitud pudo bloquear la cuenta o cambiar la clave entretanto.
        usuario = _usuario(usuario["ref"]) if usuario else None
        disponible = _disponible(usuario)
        if not (valida and disponible and usuario["clave_phc"] == phc):
            if disponible and not valida:
                _registrar_fallo(usuario["ref"], "clave_fallos")
            registrar_evento(actor_ref=usuario["ref"] if usuario else "anonimo",
                             accion="acceso.entrar", resultado="denegado")
            return None
        connection.execute(
            "UPDATE usuarios SET clave_fallos = 0 WHERE ref = ?", (usuario["ref"],))
        # El personal queda en una sesión parcial hasta presentar su segundo factor.
        nivel = "completa" if usuario["rol"] == GRADUADO else "parcial"
        registrar_evento(actor_ref=usuario["ref"], accion="acceso.entrar", resultado="exito")
        return _crear_sesion(usuario["ref"], nivel)


def cargar_sesion(token):
    """Fila del usuario con los datos de su sesión vigente, o ``None``."""
    if not isinstance(token, str):
        return None
    connection = get_db()
    fila = connection.execute(
        """
        SELECT u.*, s.token_sha256, s.nivel, s.creada_epoch, s.uso_epoch
        FROM sesiones s JOIN usuarios u ON u.ref = s.usuario_ref
        WHERE s.token_sha256 = ? AND u.activo = 1
        """,
        (_sha256(token),),
    ).fetchone()
    if fila is None:
        return None
    ahora = _ahora()
    inactividad = INACTIVIDAD_GRADUADO if fila["rol"] == GRADUADO else INACTIVIDAD_PERSONAL
    if ahora - fila["uso_epoch"] >= inactividad or ahora - fila["creada_epoch"] >= DURACION_MAXIMA:
        cerrar_sesion(fila)
        return None
    if ahora - fila["uso_epoch"] >= 60:  # Evita una escritura por solicitud.
        with connection:
            connection.execute("UPDATE sesiones SET uso_epoch = ? WHERE token_sha256 = ?",
                               (ahora, fila["token_sha256"]))
    return fila


def cerrar_sesion(sesion):
    connection = get_db()
    with connection:
        connection.execute(
            "DELETE FROM sesiones WHERE token_sha256 = ?", (sesion["token_sha256"],))
        registrar_evento(actor_ref=sesion["ref"], accion="acceso.salir", resultado="exito")


def _renovar_sesion(ref, nivel):
    """Cerrar todas las sesiones del usuario y abrir una con un token nuevo."""
    get_db().execute("DELETE FROM sesiones WHERE usuario_ref = ?", (ref,))
    return _crear_sesion(ref, nivel)


def usuario_actual():
    sesion = g.get("acceso_sesion")
    return sesion if sesion is not None and sesion["nivel"] == "completa" else None


def identidad_titular():
    """Contrato ``consulta.identidad``: referencia del graduado con sesión."""
    usuario = usuario_actual()
    return usuario["ref"] if usuario is not None and usuario["rol"] == GRADUADO else None


# --- Permisos --------------------------------------------------------------------------


def _accede_al_expediente(ref, expediente_id):
    """El graduado accede al expediente propio y el personal a los asignados y vigentes."""
    return get_db().execute(
        """
        SELECT 1 FROM expedientes WHERE id = :expediente AND alumno_ref = :ref
        UNION ALL
        SELECT 1 FROM asignaciones WHERE expediente_id = :expediente AND usuario_ref = :ref
            AND (vence_epoch IS NULL OR vence_epoch > :ahora)
        """,
        {"expediente": expediente_id, "ref": ref, "ahora": _ahora()},
    ).fetchone() is not None


def _validar_roles(roles):
    if not roles or not set(roles) <= ROLES.keys():
        raise ValueError("Indica al menos un rol y usa solo los definidos en ROLES.")


def autorizar(*roles, expediente_id=None):
    _validar_roles(roles)
    usuario = usuario_actual()
    if usuario is None:
        abort(401)
    if usuario["rol"] in roles and (
        expediente_id is None or _accede_al_expediente(usuario["ref"], expediente_id)
    ):
        return usuario
    connection = get_db()
    existe = connection.execute(
        "SELECT 1 FROM expedientes WHERE id = ?", (expediente_id,)).fetchone()
    with connection:
        registrar_evento(actor_ref=usuario["ref"], accion="acceso.autorizar",
                         resultado="denegado", expediente_id=expediente_id if existe else None)
    # Misma respuesta si el expediente es ajeno o no existe.
    abort(403, description="No tienes permiso para esta operación.")


def requiere(*roles):
    _validar_roles(roles)

    def decorar(vista):
        @wraps(vista)
        def protegida(*args, **kwargs):
            autorizar(*roles, expediente_id=kwargs.get("expediente_id"))
            return vista(*args, **kwargs)
        return protegida
    return decorar


@dataclass(frozen=True)
class Actor:
    """Identidad de la sesión con los campos que leen expedientes y emisión."""

    ref: str
    rol: str
    clave_id: str | None = None

    @property
    def actor_ref(self):
        return self.ref

    @property
    def nombre(self):
        return ROLES[self.rol]

    @property
    def roles(self):
        return frozenset({ROLES_EXPEDIENTES[self.rol]} if self.rol in ROLES_EXPEDIENTES else ())

    def tiene_rol(self, roles):
        return self.rol in roles


def actor_actual():
    """Contratos ``expedientes.actor`` y ``emision.actor_actual``."""
    usuario = usuario_actual()
    return None if usuario is None else Actor(usuario["ref"], usuario["rol"], usuario["clave_id"])


def autorizar_expediente(actor, accion, expediente_id):
    """Contrato ``expedientes.autorizar``. Ese módulo comprueba antes el rol."""
    return _accede_al_expediente(actor.ref, expediente_id)


def autorizar_emision(actor, accion, expediente_id=None):
    """Contrato ``emision.autorizar``: matriz de ese módulo más la asignación."""
    from .emision import PERMISOS_POR_ACCION

    return actor.tiene_rol(PERMISOS_POR_ACCION.get(accion, ())) and (
        expediente_id is None or _accede_al_expediente(actor.actor_ref, expediente_id))


# --- TOTP (RFC 6238) -------------------------------------------------------------------


def _totp(semilla):
    return TOTP(semilla, 6, SHA1(), PASO_TOTP)


def _paso_valido(usuario, codigo):
    """Intervalo actual o adyacente que corresponde al código y aún no se usó."""
    if not re.fullmatch(r"[0-9]{6}", codigo or "") or not usuario["totp_cifrado"]:
        return None
    try:
        semilla = current_app.extensions["acceso.fernet"].decrypt(usuario["totp_cifrado"])
    except InvalidToken:
        current_app.logger.error("No se pudo descifrar la semilla TOTP. Revisa la clave de acceso.")
        return None
    actual = _ahora() // PASO_TOTP
    for paso in (actual - 1, actual, actual + 1):
        if paso > usuario["totp_ultimo_paso"] and hmac.compare_digest(
            _totp(semilla).generate(paso * PASO_TOTP), codigo.encode("ascii")
        ):
            return paso
    return None


def validar_totp(ref, codigo):
    """Contrato ``consulta.totp``. Reserva el intervalo sin confirmar la transacción."""
    usuario = _usuario(ref)
    if not _disponible(usuario) or not usuario["totp_activo"]:
        return False
    paso = _paso_valido(usuario, codigo)
    reservado = paso is not None and get_db().execute(
        "UPDATE usuarios SET totp_ultimo_paso = ?, totp_fallos = 0 "
        "WHERE ref = ? AND totp_ultimo_paso < ?",
        (paso, ref, paso),
    ).rowcount == 1
    if not reservado:
        _registrar_fallo(ref, "totp_fallos")
    return reservado


def completar_sesion(ref, codigo):
    """Segundo paso del personal. Devuelve el token de la sesión completa o ``None``."""
    connection = get_db()
    with connection:
        connection.execute("BEGIN IMMEDIATE")
        valido = validar_totp(ref, codigo)
        registrar_evento(actor_ref=ref, accion="acceso.segundo-factor",
                         resultado="exito" if valido else "denegado")
        return _renovar_sesion(ref, "completa") if valido else None


def preparar_alta(ref, *, conservar=False):
    """Devolver ``(uri, secreto)`` de una semilla pendiente para mostrarla en el alta.

    Cada visita crea otra: una semilla vista en un alta abandonada nunca llega a activarse.
    ``conservar`` repite la actual cuando solo se escribió mal el código.
    """
    fernet = current_app.extensions["acceso.fernet"]
    usuario = _usuario(ref)
    if conservar and usuario["totp_cifrado"]:
        semilla = fernet.decrypt(usuario["totp_cifrado"])
    else:
        semilla = secrets.token_bytes(20)
    cifrada = fernet.encrypt(semilla).decode("ascii")
    connection = get_db()
    with connection:
        cambiado = connection.execute(
            "UPDATE usuarios SET totp_cifrado = ? WHERE ref = ? AND totp_activo = 0",
            (cifrada, ref),
        ).rowcount
    if cambiado != 1:
        abort(403)
    uri = _totp(semilla).get_provisioning_uri(usuario["usuario"], "Caso36982")
    return uri, base64.b32encode(semilla).decode("ascii")


def confirmar_alta(ref, codigo):
    """Activar el factor con su primer código. Devuelve ``(token, códigos)`` o ``None``."""
    connection = get_db()
    with connection:
        connection.execute("BEGIN IMMEDIATE")
        usuario = _usuario(ref)
        paso = None if usuario["totp_activo"] else _paso_valido(usuario, codigo)
        registrar_evento(actor_ref=ref, accion="acceso.totp-alta",
                         resultado="denegado" if paso is None else "exito")
        if paso is None:
            return None
        connection.execute(
            "UPDATE usuarios SET totp_activo = 1, totp_ultimo_paso = ?, totp_fallos = 0 "
            "WHERE ref = ?", (paso, ref))
        codigos = [secrets.token_hex(8) for _ in range(CODIGOS_RECUPERACION)]
        connection.executemany(
            "INSERT INTO codigos_recuperacion VALUES (?, ?)", [(_sha256(c), ref) for c in codigos])
        return _renovar_sesion(ref, "completa"), codigos


def _quitar_factor(ref):
    connection = get_db()
    connection.execute("DELETE FROM codigos_recuperacion WHERE usuario_ref = ?", (ref,))
    connection.execute(
        "UPDATE usuarios SET totp_activo = 0, totp_cifrado = NULL, totp_fallos = 0, "
        "totp_ultimo_paso = -1 WHERE ref = ?",
        (ref,))


def recuperar(ref, codigo):
    """Retirar el factor perdido con un código de recuperación. Devuelve un token o ``None``."""
    connection = get_db()
    codigo = codigo.replace("-", "").replace(" ", "").lower()
    with connection:
        connection.execute("BEGIN IMMEDIATE")
        usuario = _usuario(ref)
        valido = _disponible(usuario) and connection.execute(
            "DELETE FROM codigos_recuperacion WHERE codigo_sha256 = ? AND usuario_ref = ?",
            (_sha256(codigo), ref),
        ).rowcount == 1
        registrar_evento(actor_ref=ref, accion="acceso.recuperar",
                         resultado="exito" if valido else "denegado")
        if not valido:
            if _disponible(usuario):
                _registrar_fallo(ref, "totp_fallos")
            return None
        _quitar_factor(ref)
        return _renovar_sesion(ref, "completa" if usuario["rol"] == GRADUADO else "parcial")


# --- Comandos --------------------------------------------------------------------------


@click.command("acceso-demo")
@with_appcontext
def crear_cuentas_demo():
    """Crear las cuentas de prueba que falten y mostrar sus contraseñas una sola vez."""
    connection = get_db()
    existentes = {fila["id"] for fila in connection.execute("SELECT id FROM expedientes")}
    if not {"EXP-017", "EXP-018"} <= existentes:
        raise click.ClickException("Ejecuta primero «flask --app app cargar-demo».")
    nuevas = []
    with connection:
        connection.execute("BEGIN IMMEDIATE")
        for ref, nombre, rol, clave_id in CUENTAS_DEMO:
            if _usuario(ref) is not None:
                continue
            clave = secrets.token_urlsafe(12)
            connection.execute(
                "INSERT INTO usuarios (ref, usuario, rol, clave_id, clave_phc) VALUES (?, ?, ?, ?, ?)",
                (ref, nombre, rol, clave_id, cifrar_clave(clave)))
            if rol != GRADUADO:
                connection.execute(
                    "INSERT INTO asignaciones (usuario_ref, expediente_id) VALUES (?, 'EXP-017')",
                    (ref,))
            nuevas.append((nombre, clave, rol))
    if not nuevas:
        click.echo("Las cuentas ya existen. Usa «acceso-restablecer USUARIO» para una clave nueva.")
        return
    click.echo("Guarda estas contraseñas de prueba: no se vuelven a mostrar.")
    for nombre, clave, rol in nuevas:
        click.echo(f"  {nombre:<16}{clave:<18}{ROLES[rol]}")


@click.command("acceso-restablecer")
@click.argument("nombre", metavar="USUARIO")
@with_appcontext
def restablecer(nombre):
    """Tras verificar la identidad: clave nueva, sin segundo factor, sesiones ni bloqueo."""
    connection = get_db()
    usuario = connection.execute("SELECT ref FROM usuarios WHERE usuario = ?", (nombre,)).fetchone()
    if usuario is None:
        raise click.ClickException("No existe esa cuenta.")
    clave = secrets.token_urlsafe(12)
    with connection:
        connection.execute(
            "UPDATE usuarios SET clave_phc = ?, clave_fallos = 0, bloqueado_hasta = 0 WHERE ref = ?",
            (cifrar_clave(clave), usuario["ref"]))
        _quitar_factor(usuario["ref"])
        connection.execute("DELETE FROM sesiones WHERE usuario_ref = ?", (usuario["ref"],))
        registrar_evento(actor_ref="administrador-local", accion="acceso.restablecer",
                         resultado="exito")
    click.echo(f"Contraseña nueva de {nombre}: {clave}")


def _leer_o_crear_clave(ruta):
    try:
        with open(ruta, "x", encoding="ascii",
                  opener=lambda nombre, modo: os.open(nombre, modo, 0o600)) as archivo:
            archivo.write(Fernet.generate_key().decode("ascii"))
    except FileExistsError:
        pass
    return ruta.read_text(encoding="ascii").strip().encode("ascii")


def init_app(app):
    ruta = Path(app.config.get("ACCESO_CLAVE_ARCHIVO")
                or os.environ.get("CASE36982_ACCESO_CLAVE_ARCHIVO")
                or Path(app.config["DATABASE"]).parent / "acceso.key")
    ruta.parent.mkdir(parents=True, exist_ok=True)
    clave = _leer_o_crear_clave(ruta)
    app.extensions["acceso.fernet"] = Fernet(clave)
    if not app.secret_key:
        app.secret_key = hmac.new(clave, b"caso36982:cookie", hashlib.sha256).digest()
    app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
    app.extensions["consulta.totp"] = validar_totp
    app.extensions["consulta.identidad"] = identidad_titular
    app.extensions["expedientes.actor"] = actor_actual
    app.extensions["expedientes.autorizar"] = autorizar_expediente
    app.extensions["emision.actor_actual"] = actor_actual
    app.extensions["emision.autorizar"] = autorizar_emision
    app.cli.add_command(crear_cuentas_demo)
    app.cli.add_command(restablecer)
