import sqlite3
import tempfile
import unittest
from importlib.resources import files
from pathlib import Path

from app import create_app
from app.db import MIGRATIONS, get_db
from app.services.auditoria import registrar_evento


class BaseTests(unittest.TestCase):
    def setUp(self):
        workspace = tempfile.TemporaryDirectory()
        self.addCleanup(workspace.cleanup)
        self.database = Path(workspace.name) / "prueba.sqlite3"

    def create_app(self):
        return create_app({"TESTING": True, "DATABASE": self.database})

    def test_inicio_y_salud(self):
        client = self.create_app().test_client()
        self.assertIn(b'href="/salud"', client.get("/").data)
        self.assertEqual(client.get("/salud").json["estado"], "disponible")
        self.assertEqual(client.get("/auditoria").status_code, 404)

    def test_carga_repetible_tras_reinicio(self):
        runner = self.create_app().test_cli_runner()
        for _ in range(2):
            result = runner.invoke(args=["cargar-demo"])
            self.assertEqual(result.exit_code, 0, result.output)

        with self.create_app().app_context():
            rows = get_db().execute("SELECT id FROM expedientes ORDER BY id").fetchall()
        self.assertEqual([row["id"] for row in rows], ["EXP-017", "EXP-018"])

    def test_migracion_conserva_expediente_de_la_base_anterior(self):
        connection = sqlite3.connect(self.database)
        try:
            with connection:
                connection.execute(
                    "CREATE TABLE expedientes (id TEXT PRIMARY KEY, "
                    "alumno_ref TEXT NOT NULL, descripcion TEXT NOT NULL)"
                )
                connection.execute(
                    "INSERT INTO expedientes VALUES (?, ?, ?)",
                    ("EXP-099", "ALU-DEMO-099", "expediente previo"),
                )
        finally:
            connection.close()

        with self.create_app().app_context():
            connection = get_db()
            self.assertEqual(connection.execute("PRAGMA user_version").fetchone()[0], len(MIGRATIONS))
            self.assertEqual(connection.execute("SELECT id FROM expedientes").fetchone()[0], "EXP-099")
            self.assertEqual(connection.execute("SELECT count(*) FROM auditoria").fetchone()[0], 0)

    def test_bitacora_comparte_transaccion_con_el_cambio(self):
        with self.create_app().app_context():
            connection = get_db()
            with connection:
                registrar_evento(actor_ref="operador-01", accion="acceso", resultado="denegado")

            with self.assertRaises(sqlite3.IntegrityError):
                with connection:
                    connection.execute(
                        "INSERT INTO expedientes VALUES (?, ?, ?)",
                        ("EXP-020", "ALU-DEMO-020", "expediente de prueba"),
                    )
                    registrar_evento(
                        actor_ref="operador-01", accion="expediente.crear",
                        resultado="exito", expediente_id="EXP-020",
                    )
                    registrar_evento(
                        actor_ref="operador-01", accion="expediente.crear",
                        resultado="invalido", expediente_id="EXP-020",
                    )
            self.assertEqual(connection.execute("SELECT count(*) FROM expedientes").fetchone()[0], 0)
            rows = connection.execute("SELECT resultado, fecha_utc FROM auditoria").fetchall()
            self.assertEqual([row["resultado"] for row in rows], ["denegado"])
            self.assertTrue(rows[0]["fecha_utc"].endswith("Z"))

    def test_migraciones_de_consulta_conservan_datos_y_bitacora_en_version_dos(self):
        root = files("app").joinpath("sql")
        connection = sqlite3.connect(self.database)
        try:
            with connection:
                connection.execute((root / "schema.sql").read_text(encoding="utf-8"))
                connection.execute((root / "auditoria.sql").read_text(encoding="utf-8"))
                connection.execute("INSERT INTO expedientes VALUES ('EXP-099', 'ALU-099', 'previo')")
                connection.execute(
                    "INSERT INTO auditoria (actor_ref, accion, expediente_id, resultado) "
                    "VALUES ('operador-01', 'registro', 'EXP-099', 'exito')"
                )
                connection.execute("PRAGMA user_version = 2")
        finally:
            connection.close()

        with self.create_app().app_context():
            connection = get_db()
            self.assertEqual(connection.execute("PRAGMA user_version").fetchone()[0], len(MIGRATIONS))
            self.assertEqual(connection.execute("SELECT id FROM expedientes").fetchone()[0], "EXP-099")
            self.assertEqual(connection.execute("SELECT accion FROM auditoria").fetchone()[0], "registro")
            self.assertEqual(connection.execute("SELECT count(*) FROM consulta_documentos").fetchone()[0], 0)
            self.assertEqual(connection.execute("SELECT count(*) FROM consulta_permisos").fetchone()[0], 0)
