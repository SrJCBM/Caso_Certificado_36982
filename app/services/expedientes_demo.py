"""Personal ficticio y claves de prueba mientras se integra el módulo de acceso.

La identidad provisional se activa solo con ``CASE36982_EXPEDIENTES_DEMO=1`` y se
registra con ``setdefault``: cuando David registre ``expedientes.actor``, esta deja de
usarse. Las claves privadas de prueba quedan en la carpeta de datos, fuera del
repositorio.
"""

import os
import secrets

import click
from flask import current_app, session
from flask.cli import with_appcontext

from ..db import get_db
from .crypto_provider import obtener_proveedor
from .expedientes import Actor, ROLES, habilitar_firmante, reemplazar_constancia

PERSONAL = {
    "carrera-demo": {"nombre": "Director de carrera (ficticio)", "rol": "carrera"},
    "secretaria-demo": {"nombre": "Secretaría Académica (ficticia)", "rol": "secretaria"},
    "registro-demo": {"nombre": "Técnico de Registro (ficticio)", "rol": "registro"},
    "ureg-demo": {"nombre": "Firmante UREG habilitado (ficticio)", "rol": "ureg"},
}
SESION = "expedientes_demo_actor"


def clave_demo(actor_ref):
    return f"{actor_ref}-1"


def actor_demo():
    ref = session.get(SESION)
    info = PERSONAL.get(ref)
    if info is None:
        return None
    return Actor(ref=ref, roles=frozenset({info["rol"]}), nombre=info["nombre"])


def preparar_claves():
    """Crear y habilitar una clave P-256 por persona ficticia. Repetible."""
    proveedor = obtener_proveedor()
    for actor_ref, info in PERSONAL.items():
        clave_id = clave_demo(actor_ref)
        privada = proveedor.directorio / "privadas" / f"{clave_id}.pem"
        publica = proveedor.directorio / "publicas" / f"{clave_id}.pem"
        if not (privada.exists() and publica.exists()):
            proveedor.crear_clave_demo(clave_id)
        habilitar_firmante(actor_ref, info["rol"], clave_id)


@click.command("expedientes-demo")
@with_appcontext
def preparar_demo():
    """Crear las claves de firma del personal ficticio y habilitarlas por rol."""
    try:
        preparar_claves()
    except (OSError, ValueError) as error:
        raise click.ClickException(str(error)) from error
    for actor_ref, info in PERSONAL.items():
        click.echo(f"  {actor_ref}: {ROLES[info['rol']]} · clave {clave_demo(actor_ref)}")
    click.echo("Personal ficticio listo para firmar expedientes y constancias.")


@click.command("expedientes-habilitar-firmante")
@click.argument("actor_ref")
@click.argument("rol", type=click.Choice(sorted(ROLES)))
@click.argument("clave_id")
@with_appcontext
def habilitar(actor_ref, rol, clave_id):
    """Asociar una clave pública existente a una persona y un rol (también para rotar)."""
    try:
        nueva = habilitar_firmante(actor_ref, rol, clave_id)
    except ValueError as error:
        raise click.ClickException(str(error)) from error
    click.echo(f"{clave_id} {'habilitada' if nueva else 'ya estaba habilitada'} para {actor_ref} ({rol}).")


@click.command("expedientes-demo-reemplazar")
@click.argument("expediente_id", default="EXP-017")
@with_appcontext
def reemplazar(expediente_id):
    """Simular la emisión del título: caduca la constancia vigente (hasta integrar a Jordy)."""
    if not current_app.config.get("EXPEDIENTES_DEMO"):
        raise click.ClickException("Disponible solo con CASE36982_EXPEDIENTES_DEMO=1.")
    connection = get_db()
    with connection:
        reemplazada = reemplazar_constancia(expediente_id, actor_ref="simulador-emision")
    click.echo("Constancia reemplazada por el título." if reemplazada
               else "No había una constancia vigente para ese expediente.")


def instalar(app):
    for comando in (preparar_demo, habilitar, reemplazar):
        app.cli.add_command(comando)
    if not app.config.get("EXPEDIENTES_DEMO"):
        return
    if not app.secret_key:
        app.secret_key = os.environ.get("CASE36982_SECRET_KEY") or secrets.token_hex(32)
    app.extensions.setdefault("expedientes.actor", actor_demo)
