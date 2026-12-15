"""Conexiones SQLite y preparación de datos ficticios."""

from pathlib import Path
import sqlite3

import click
from flask import current_app, g
from flask.cli import with_appcontext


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
    with current_app.open_resource("sql/schema.sql") as schema:
        get_db().executescript(schema.read().decode("utf-8"))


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
