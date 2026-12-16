"""Respuestas de prueba para el módulo de consulta mientras se integran los demás.

Se activa solo con ``CASE36982_CONSULTA_DEMO=1``. Cada contrato se registra con
``setdefault``: cuando expedientes o emisión registran su implementación real, esta
deja de usarse. La sesión y el TOTP son siempre los del módulo de acceso. Retirar el
modo demo antes del ensayo final, salvo que se presente rotulado como simulador.

Los datos viven en ``consulta_demo.json`` dentro de la carpeta de datos, fuera del
repositorio.
"""

import json
import os
from pathlib import Path

import click
from flask import current_app
from flask.cli import with_appcontext

from ..db import get_db
from . import consulta


ARCHIVO = "consulta_demo.json"

TITULARES = {
    "ALU-DEMO-017": {
        "expediente": "EXP-017",
        "nombre": "Ana María Quishpe Ruiz",
        "programa": "Ingeniería de Software",
        "constancia": "UREG-CT-2026-0017",
        "titulo": "1027-2026-0000017",
    },
    "ALU-DEMO-018": {
        "expediente": "EXP-018",
        "nombre": "Luis Fernando Andrade Paz",
        "programa": "Ingeniería en Tecnologías de la Información",
        "constancia": "UREG-CT-2026-0018",
        "titulo": "1027-2026-0000018",
    },
}
EMISOR = "Universidad de las Fuerzas Armadas ESPE · simulador del prototipo"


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


# --- Proveedores de documentos -----------------------------------------------------


def _proveedor(tipo):
    def leer(documento_ref):
        datos = _leer()
        if datos is None:
            return None
        for titular_ref, info in TITULARES.items():
            if info[tipo] == documento_ref:
                estado = datos["documentos"][titular_ref][tipo]
                return consulta.DocumentoConsultable(
                    titular_ref=titular_ref,
                    version=estado["version"],
                    estado=estado["estado"],
                    emisor=EMISOR,
                    nombre_titular=info["nombre"],
                    programa=info["programa"],
                    identificador_visible=documento_ref,
                    firma_valida=True,
                )
        return None
    return leer


# --- Comandos ------------------------------------------------------------------------


@click.command("consulta-demo")
@with_appcontext
def preparar_demo():
    """Crear documentos ficticios y sus códigos QR estables."""
    connection = get_db()
    faltantes = {info["expediente"] for info in TITULARES.values()} - {
        fila["id"] for fila in connection.execute("SELECT id FROM expedientes")
    }
    if faltantes:
        raise click.ClickException("Ejecuta primero «flask --app app cargar-demo».")

    datos = {"documentos": {}}
    with connection:
        for titular_ref, info in TITULARES.items():
            datos["documentos"][titular_ref] = {
                "constancia": {"estado": "vigente", "version": 1},
                "titulo": {"estado": "en_tramite", "version": 1},
            }
            for tipo in consulta.TIPOS:
                consulta.registrar_documento(
                    tipo=tipo, documento_ref=info[tipo], expediente_id=info["expediente"]
                )
    _guardar(datos)
    click.echo("Documentos de prueba listos. Constancias vigentes y títulos en trámite.")


@click.command("consulta-demo-estado")
@click.argument("titular_ref", type=click.Choice(sorted(TITULARES)))
@click.argument("tipo", type=click.Choice(sorted(consulta.TIPOS)))
@click.argument("estado", type=click.Choice(sorted(consulta.ESTADOS_PUBLICOS)))
@click.option("--nueva-version", is_flag=True, help="Simular una corrección del documento.")
@with_appcontext
def cambiar_estado(titular_ref, tipo, estado, nueva_version):
    """Simular un evento de Registro sobre un documento de prueba."""
    datos = _leer()
    if datos is None:
        raise click.ClickException("Ejecuta primero «flask --app app consulta-demo».")
    documento = datos["documentos"][titular_ref][tipo]
    documento["estado"] = estado
    if nueva_version:
        documento["version"] += 1
    _guardar(datos)
    click.echo(f"{titular_ref} · {tipo}: {estado}, versión {documento['version']}.")


@click.command("consulta-demo-legalizar")
@click.argument("titular_ref", type=click.Choice(sorted(TITULARES)), default="ALU-DEMO-017")
@with_appcontext
def legalizar(titular_ref):
    """Simular la legalización: el título queda emitido y la constancia reemplazada."""
    datos = _leer()
    if datos is None:
        raise click.ClickException("Ejecuta primero «flask --app app consulta-demo».")
    datos["documentos"][titular_ref]["titulo"]["estado"] = "emitido"
    datos["documentos"][titular_ref]["constancia"]["estado"] = "reemplazado"
    _guardar(datos)
    click.echo(f"{titular_ref}: título emitido y constancia reemplazada.")


def instalar(app):
    app.cli.add_command(preparar_demo)
    app.cli.add_command(cambiar_estado)
    app.cli.add_command(legalizar)
    if not app.config.get("CONSULTA_DEMO"):
        return
    proveedores = app.extensions.setdefault("consulta.proveedores", {})
    for tipo in consulta.TIPOS:
        proveedores.setdefault(tipo, _proveedor(tipo))
