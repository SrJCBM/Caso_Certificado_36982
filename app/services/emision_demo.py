"""Respaldos provisionales del módulo emisión y retiro mientras se integran acceso y expedientes.

Se activa únicamente con ``CASE36982_EMISION_DEMO=1`` (apagado por defecto, control S32).
Cada contrato se registra con ``setdefault`` para que las implementaciones reales de David
(acceso) y Doménica (expedientes) los reemplacen automáticamente al integrarse.
"""

import hashlib
import json
import os
import secrets
from pathlib import Path

import click
from flask import current_app, session
from flask.cli import with_appcontext

from ..db import get_db
from . import consulta, emision
from .crypto_provider import obtener_proveedor


ARCHIVO = "emision_demo.json"

ACTORES_DEMO = {
    "sec-acad-01": emision.Actor("sec-acad-01", "secretario_academico", "sec-acad-1"),
    "dir-carr-01": emision.Actor("dir-carr-01", "director_carrera", "dir-carr-1"),
    "dir-ureg-01": emision.Actor("dir-ureg-01", "director_registro", "dir-ureg-1"),
    "dir-dept-01": emision.Actor("dir-dept-01", "director_departamento", "dir-dept-1"),
    "tec-ureg-01": emision.Actor("tec-ureg-01", "tecnico_registro", "tec-ureg-1"),
    "op-sniese-01": emision.Actor("op-sniese-01", "operador_sniese", "op-sniese-1"),
    "sec-gen-01": emision.Actor("sec-gen-01", "secretaria_general", "sec-gen-1"),
    "vicerrec-01": emision.Actor("vicerrec-01", "vicerrectorado", "vicerrec-1"),
    "rector-01": emision.Actor("rector-01", "rectorado", "rector-1"),
    "ventanilla-01": emision.Actor("ventanilla-01", "operador_entrega", None),
    "ALU-DEMO-017": emision.Actor("ALU-DEMO-017", "graduado", None),
    "ALU-DEMO-018": emision.Actor("ALU-DEMO-018", "graduado", None),
}

EXPEDIENTES_BASE = {
    "EXP-017": {
        "version": 1,
        "titular_ref": "ALU-DEMO-017",
        "nombre_titular": "Ana María Quishpe Ruiz",
        "programa": "Ingeniería de Software",
        "fecha_expediente_completo": "2026-12-01",
        "constancia_ref": "UREG-CT-2026-0017",
        "constancia_estado": "vigente",
    },
    "EXP-018": {
        "version": 1,
        "titular_ref": "ALU-DEMO-018",
        "nombre_titular": "Luis Fernando Andrade Paz",
        "programa": "Ingeniería en Tecnologías de la Información",
        "fecha_expediente_completo": "2026-12-03",
        "constancia_ref": "UREG-CT-2026-0018",
        "constancia_estado": "vigente",
    },
}


def _ruta():
    return Path(current_app.config["DATABASE"]).parent / ARCHIVO


def _leer():
    ruta = _ruta()
    if not ruta.exists():
        return None
    return json.loads(ruta.read_text(encoding="utf-8"))


def _guardar(datos):
    ruta = _ruta()
    ruta.parent.mkdir(parents=True, exist_ok=True)
    temporal = ruta.with_suffix(".tmp")
    temporal.write_text(json.dumps(datos, indent=2, ensure_ascii=False), encoding="utf-8")
    os.replace(temporal, ruta)


def _huella_exp(exp_id, info):
    base = f"{exp_id}|v{info['version']}|{info['titular_ref']}|{info['programa']}"
    return hashlib.sha256(base.encode("utf-8")).hexdigest()


def _actor_demo():
    actor_ref = session.get("emision_demo_actor")
    return ACTORES_DEMO.get(actor_ref)


def _expediente_aprobado_demo(expediente_id):
    datos = _leer()
    if datos is None:
        return None
    info = datos.get("expedientes", {}).get(expediente_id)
    if info is None:
        return None
    return emision.ExpedienteAprobado(
        expediente_id=expediente_id,
        version=info["version"],
        titular_ref=info["titular_ref"],
        nombre_titular=info["nombre_titular"],
        programa=info["programa"],
        expediente_sha256=_huella_exp(expediente_id, info),
        fecha_expediente_completo=info["fecha_expediente_completo"],
        firma_valida=True,
    )


def _caducar_constancia_demo(expediente_id, version, titulo_ref):
    datos = _leer()
    if datos is None:
        return True
    info = datos.get("expedientes", {}).get(expediente_id)
    if info is None or info["version"] != version:
        return False
    info["constancia_estado"] = "reemplazado"
    info["titulo_reemplazo"] = titulo_ref
    _guardar(datos)
    return True


def _constancia_demo(documento_ref):
    datos = _leer()
    if datos is None:
        return None
    for info in datos.get("expedientes", {}).values():
        if info["constancia_ref"] == documento_ref:
            return consulta.DocumentoConsultable(
                titular_ref=info["titular_ref"],
                version=info["version"],
                estado=info["constancia_estado"],
                emisor=emision.EMISOR_INSTITUCIONAL,
                nombre_titular=info["nombre_titular"],
                programa=info["programa"],
                identificador_visible=documento_ref,
                firma_valida=True,
                evidencia_actual=True,
            )
    return None


@click.command("emision-demo")
@with_appcontext
def preparar_emision_demo():
    """Crear claves de prueba P-256 y expedientes ficticios aprobados para ensayar emisión."""
    connection = get_db()
    faltantes = set(EXPEDIENTES_BASE) - {
        fila["id"] for fila in connection.execute("SELECT id FROM expedientes")
    }
    if faltantes:
        raise click.ClickException("Ejecuta primero «flask --app app cargar-demo».")

    proveedor = obtener_proveedor()
    for actor in ACTORES_DEMO.values():
        if actor.clave_id:
            try:
                proveedor.crear_clave_demo(actor.clave_id)
            except FileExistsError:
                pass

    datos = {"expedientes": {k: dict(v) for k, v in EXPEDIENTES_BASE.items()}}
    _guardar(datos)
    with connection:
        for exp_id, info in EXPEDIENTES_BASE.items():
            consulta.registrar_documento(
                tipo="constancia",
                documento_ref=info["constancia_ref"],
                expediente_id=exp_id,
            )
    click.echo("Claves P-256 de prueba y expedientes aprobados ficticios listos para emisión.")


def instalar(app):
    app.cli.add_command(preparar_emision_demo)
    if not app.config.get("EMISION_DEMO"):
        return
    if not app.secret_key:
        app.secret_key = os.environ.get("CASE36982_SECRET_KEY") or secrets.token_hex(32)
    app.extensions.setdefault("emision.actor_actual", _actor_demo)
    app.extensions.setdefault("emision.expediente_aprobado", _expediente_aprobado_demo)
    app.extensions.setdefault("emision.caducar_constancia", _caducar_constancia_demo)
    proveedores = app.extensions.setdefault("consulta.proveedores", {})
    proveedores.setdefault("constancia", _constancia_demo)
