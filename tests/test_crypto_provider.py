import tempfile
import unittest
from pathlib import Path

from app import create_app
from app.services.crypto_provider import (
    ALGORITMO_DEMO, EcdsaP256, ProveedorFirmas, obtener_proveedor, serializar_documento,
)


class FirmasTests(unittest.TestCase):
    def setUp(self):
        temporal = tempfile.TemporaryDirectory()
        self.addCleanup(temporal.cleanup)
        self.directorio = Path(temporal.name)
        self.proveedor = ProveedorFirmas(self.directorio)
        self.proveedor.crear_clave_demo("registro-1")
        self.documento = serializar_documento({"tipo": "acta", "folio": "EXP-017", "version": 1})

    def test_firma_y_verificacion_con_la_clave_publica(self):
        evidencia = self.proveedor.firmar(self.documento, "registro-1")
        self.assertEqual(evidencia["algoritmo"], ALGORITMO_DEMO)
        (self.directorio / "privadas" / "registro-1.pem").unlink()
        lector = ProveedorFirmas(self.directorio)
        self.assertTrue(lector.verificar(self.documento, evidencia))
        self.assertFalse(lector.verificar(self.documento + b" ", evidencia))

    def test_rechaza_evidencia_alterada_y_claves_desconocidas(self):
        evidencia = self.proveedor.firmar(self.documento, "registro-1")
        original = self.directorio / "publicas" / "registro-1.pem"
        (original.parent / "alias.pem").write_bytes(original.read_bytes())
        for cambios in (
            {"clave_id": "alias"}, {"clave_id": "../registro-1"}, {"clave_id": "inexistente"},
            {"algoritmo": "no-admitido"}, {"formato": 2}, {"formato": True},
            {"firma": "no es base64"}, {"firma": "AA=="},
        ):
            with self.subTest(cambios=cambios):
                self.assertFalse(self.proveedor.verificar(self.documento, evidencia | cambios))
        self.assertFalse(self.proveedor.verificar(self.documento, None))

    def test_rotacion_conserva_firmas_de_claves_anteriores(self):
        anterior = self.proveedor.firmar(self.documento, "registro-1")
        self.proveedor.crear_clave_demo("registro-2")
        nueva = self.proveedor.firmar(self.documento, "registro-2")
        self.assertTrue(self.proveedor.verificar(self.documento, anterior))
        self.assertTrue(self.proveedor.verificar(self.documento, nueva))
        self.assertFalse(self.proveedor.verificar(self.documento, anterior | {"clave_id": "registro-2"}))

    def test_registro_de_adaptadores_mantiene_la_verificacion_historica(self):
        anterior = self.proveedor.firmar(self.documento, "registro-1")
        self.proveedor.crear_clave_demo("registro-2")
        adaptador_nuevo = "perfil-prueba"
        proveedor = ProveedorFirmas(
            self.directorio,
            algoritmos={ALGORITMO_DEMO: EcdsaP256(), adaptador_nuevo: EcdsaP256()},
            algoritmos_por_clave={"registro-2": adaptador_nuevo},
        )
        nueva = proveedor.firmar(self.documento, "registro-2")
        self.assertEqual(nueva["algoritmo"], adaptador_nuevo)
        self.assertTrue(proveedor.verificar(self.documento, anterior))
        self.assertTrue(proveedor.verificar(self.documento, nueva))
        self.assertFalse(self.proveedor.verificar(self.documento, nueva))

    def test_comando_y_proveedor_de_flask(self):
        app = create_app({"TESTING": True, "DATABASE": self.directorio / "prueba.sqlite3"})
        runner = app.test_cli_runner()
        comando = ["crear-clave-firma-demo", "carrera-1"]
        resultado = runner.invoke(args=comando)
        self.assertEqual(resultado.exit_code, 0, resultado.output)
        with app.app_context():
            proveedor = obtener_proveedor()
            evidencia = proveedor.firmar(self.documento, "carrera-1")
            self.assertNotEqual(runner.invoke(args=comando).exit_code, 0)
            self.assertTrue(proveedor.verificar(self.documento, evidencia))
