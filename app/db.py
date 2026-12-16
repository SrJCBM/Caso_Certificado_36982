"""Conexiones SQLite y preparación de datos ficticios."""

from pathlib import Path
import sqlite3

import click
from flask import current_app, g
from flask.cli import with_appcontext


MIGRATIONS = (
    "sql/schema.sql",
    "sql/auditoria.sql",
    "sql/consulta_documentos.sql",
    "sql/consulta_permisos.sql",
    "sql/acceso_usuarios.sql",
    "sql/acceso_asignaciones.sql",
    "sql/acceso_sesiones.sql",
    "sql/acceso_recuperacion.sql",
    "sql/expediente_versiones.sql",
    "sql/expediente_claves.sql",
    "sql/expediente_firmas.sql",
    "sql/constancias.sql",
    "sql/emision_actas.sql",
    "sql/emision_firmas.sql",
    "sql/emision_resoluciones.sql",
    "sql/emision_lotes.sql",
    "sql/emision_lote_items.sql",
    "sql/emision_titulos.sql",
    "sql/emision_traspasos.sql",
    "sql/emision_autorizaciones_retiro.sql",
    "sql/emision_entregas.sql",
    "sql/emision_alertas.sql",
)


def get_db():
    if "db" not in g:
        path = Path(current_app.config["DATABASE"])
        path.parent.mkdir(parents=True, exist_ok=True)
        connection = sqlite3.connect(path)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        g.db = connection
    return g.db


def close_db(error=None):
    connection = g.pop("db", None)
    if connection is not None:
        connection.close()


def init_schema():
    connection = get_db()
    with connection:
        connection.execute("BEGIN IMMEDIATE")
        version = connection.execute("PRAGMA user_version").fetchone()[0]
        if version > len(MIGRATIONS):
            raise RuntimeError("La base requiere una versión más reciente de la aplicación.")

        for next_version, filename in enumerate(MIGRATIONS[version:], start=version + 1):
            with current_app.open_resource(filename) as migration:
                connection.execute(migration.read().decode("utf-8"))
            connection.execute(f"PRAGMA user_version = {next_version}")


@click.command("cargar-demo")
@with_appcontext
def load_demo():
    records = [
        ("EXP-017", "ALU-DEMO-017", "Caso ficticio para el recorrido completo"),
        ("EXP-018", "ALU-DEMO-018", "Caso ficticio para comprobar el aislamiento"),
    ]
    connection = get_db()
    with connection:
        connection.executemany(
            """
            INSERT INTO expedientes (id, alumno_ref, descripcion)
            VALUES (?, ?, ?)
            ON CONFLICT(id) DO NOTHING
            """,
            records,
        )
    click.echo("EXP-017 y EXP-018 están disponibles en la base local.")


def init_app(app):
    app.teardown_appcontext(close_db)
    app.cli.add_command(load_demo)
