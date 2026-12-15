import re
import tempfile
import threading
import unittest
from dataclasses import replace
from pathlib import Path

from app import create_app
from app.db import get_db
from app.services import consulta, consulta_demo
from app.services.consulta import DocumentoConsultable


class Reloj:
    def __init__(self, inicio=1_800_000_000):
        self.ahora = inicio

    def __call__(self):
        return self.ahora


class TotpFalso:
    """Acepta cada código una sola vez, como exige el contrato de David."""

    def __init__(self, codigo="123456"):
        self.codigo = codigo
        self.usados = set()

    def __call__(self, titular_ref, codigo):
        if codigo != self.codigo or (titular_ref, codigo) in self.usados:
            return False
        self.usados.add((titular_ref, codigo))
        return True


def documento(**cambios):
    base = DocumentoConsultable(
        titular_ref="ALU-017", version=1, estado="vigente", emisor="ESPE · prueba",
        nombre_titular="Ana María Quishpe", programa="Ingeniería de Software",
        identificador_visible="UREG-CT-0017", firma_valida=True,
    )
    return replace(base, **cambios)


class ConsultaTests(unittest.TestCase):
    def setUp(self):
        workspace = tempfile.TemporaryDirectory()
        self.addCleanup(workspace.cleanup)
        self.reloj = Reloj()
        self.totp = TotpFalso()
        self.docs = {
            ("constancia", "CT-017"): documento(),
            ("titulo", "TI-017"): documento(estado="en_tramite", identificador_visible="1027-17"),
            ("constancia", "CT-018"): documento(titular_ref="ALU-018", nombre_titular="Luis Andrade"),
        }
        self.app = create_app({
            "TESTING": True,
            "SECRET_KEY": "prueba",
            "DATABASE": Path(workspace.name) / "prueba.sqlite3",
            "CONSULTA_RELOJ": self.reloj,
            "CONSULTA_DEMO": False,
        })
        self.titular = None
        self.app.extensions["consulta.proveedores"] = {
            tipo: (lambda ref, tipo=tipo: self.docs.get((tipo, ref)))
            for tipo in consulta.TIPOS
        }
        self.app.extensions["consulta.totp"] = self.totp
        self.app.extensions["consulta.identidad"] = lambda: self.titular
        self.app.test_cli_runner().invoke(args=["cargar-demo"])
        with self.app.app_context():
            with get_db():
                self.ct017 = consulta.registrar_documento(
                    tipo="constancia", documento_ref="CT-017", expediente_id="EXP-017")
                self.ti017 = consulta.registrar_documento(
                    tipo="titulo", documento_ref="TI-017", expediente_id="EXP-017")
                self.ct018 = consulta.registrar_documento(
                    tipo="constancia", documento_ref="CT-018", expediente_id="EXP-018")

    def compartir(self, codigo=None, titular="ALU-017", totp="123456"):
        with self.app.app_context():
            return consulta.autorizar_consulta(
                titular_ref=titular, codigo_publico=codigo or self.ct017, codigo_totp=totp)

    def cotejar(self, referencia, **datos):
        campos = {"nombre": "Ana María Quishpe", "programa": "Ingeniería de Software",
                  "identificador": "UREG-CT-0017"}
        campos.update(datos)
        with self.app.app_context():
            return consulta.cotejar(referencia=referencia, **campos)

    def auditoria(self):
        with self.app.app_context():
            return [tuple(r) for r in get_db().execute(
                "SELECT actor_ref, accion, resultado FROM auditoria ORDER BY id")]

    # --- QR estable -------------------------------------------------------------------

    def test_registro_de_documento_es_idempotente_y_opaco(self):
        with self.app.app_context():
            with get_db():
                otra_vez = consulta.registrar_documento(
                    tipo="constancia", documento_ref="CT-017", expediente_id="EXP-017")
        self.assertEqual(otra_vez, self.ct017)
        self.assertNotEqual(self.ct017, self.ti017)
        self.assertGreaterEqual(len(self.ct017), 22)
        self.assertNotIn("CT-017", self.ct017)
        self.assertNotIn("EXP", self.ct017)

    def test_qr_estable_muestra_estado_minimo_sin_datos_personales(self):
        respuesta = self.app.test_client().get(f"/verificar?codigo={self.ct017}")
        html = respuesta.get_data(as_text=True)
        self.assertEqual(respuesta.status_code, 200)
        self.assertIn("Vigente", html)
        self.assertIn("ESPE · prueba", html)
        for privado in ("Ana María", "EXP-017", "ALU-017", "UREG-CT-0017"):
            self.assertNotIn(privado, html)
        self.assertEqual(respuesta.headers["Cache-Control"], "no-store")
        self.assertEqual(respuesta.headers["Referrer-Policy"], "no-referrer")

    def test_qr_estable_informa_constancia_reemplazada(self):
        self.docs[("constancia", "CT-017")] = documento(estado="reemplazado")
        html = self.app.test_client().get(f"/verificar?codigo={self.ct017}").get_data(as_text=True)
        self.assertIn("Reemplazado", html)
        self.assertIn("fue reemplazada por el título", html)

    def test_qr_estable_sin_evidencia_no_valida(self):
        for doc in (documento(firma_valida=False), documento(evidencia_actual=False), None):
            self.docs[("constancia", "CT-017")] = doc
            with self.app.app_context():
                self.assertFalse(consulta.consultar_estado(self.ct017).valido)
        with self.app.app_context():
            self.assertFalse(consulta.consultar_estado("no-existe-pero-largo").valido)
            self.assertFalse(consulta.consultar_estado("../../etc").valido)

    def test_proveedor_caido_deja_la_consulta_indeterminada(self):
        def caido(_ref):
            raise TimeoutError
        self.app.extensions["consulta.proveedores"]["constancia"] = caido
        with self.assertLogs(self.app.logger, "ERROR"):
            html = self.app.test_client().get(f"/verificar?codigo={self.ct017}").get_data(as_text=True)
        self.assertIn("No se pudo validar", html)

    def test_limite_de_consultas_publicas(self):
        self.app.extensions["consulta.limite_publico"] = consulta.LimiteIntentos(2, 60)
        cliente = self.app.test_client()
        estados = [cliente.get(f"/verificar?codigo={self.ct017}").status_code for _ in range(3)]
        self.assertEqual(estados, [200, 200, 429])

    # --- QR temporal ------------------------------------------------------------------

    def test_cotejo_correcto_funciona_una_sola_vez(self):
        permiso = self.compartir()
        self.assertEqual(permiso.expira_epoch - self.reloj.ahora, 300)
        resultado = self.cotejar(permiso.referencia, nombre="  ana maria   QUISHPE ")
        self.assertTrue(resultado.disponible and resultado.coincide)
        self.assertFalse(self.cotejar(permiso.referencia).disponible)

    def test_la_base_guarda_solo_la_huella_de_la_referencia(self):
        permiso = self.compartir()
        with self.app.app_context():
            fila = get_db().execute("SELECT * FROM consulta_permisos").fetchone()
        self.assertNotIn(permiso.referencia, [str(v) for v in tuple(fila)])
        self.assertEqual(len(fila["referencia_sha256"]), 64)

    def test_nombre_alterado_no_coincide_y_consume_el_permiso(self):
        permiso = self.compartir()
        resultado = self.cotejar(permiso.referencia, nombre="Otra Persona")
        self.assertTrue(resultado.disponible)
        self.assertFalse(resultado.coincide)
        self.assertIsNone(resultado.emisor)
        self.assertFalse(self.cotejar(permiso.referencia).disponible)

    def test_cambio_de_version_tras_compartir_no_coincide(self):
        permiso = self.compartir()
        self.docs[("constancia", "CT-017")] = documento(version=2)
        self.assertFalse(self.cotejar(permiso.referencia).coincide)

    def test_cambio_de_titular_tras_compartir_no_coincide(self):
        permiso = self.compartir()
        self.docs[("constancia", "CT-017")] = documento(titular_ref="ALU-018")
        resultado = self.cotejar(permiso.referencia)
        self.assertFalse(resultado.coincide)
        self.assertIsNone(resultado.emisor)
        self.assertFalse(self.cotejar(permiso.referencia).disponible)

    def test_permiso_vencido_o_revocado_no_esta_disponible(self):
        vencido = self.compartir()
        self.reloj.ahora += 300
        self.assertFalse(self.cotejar(vencido.referencia).disponible)

        self.totp.usados.clear()
        revocado = self.compartir()
        with self.app.app_context():
            self.assertFalse(consulta.revocar_permiso(titular_ref="ALU-018", permiso_id=revocado.id))
            self.assertTrue(consulta.revocar_permiso(titular_ref="ALU-017", permiso_id=revocado.id))
        self.assertFalse(self.cotejar(revocado.referencia).disponible)
        # El documento conserva su vigencia.
        with self.app.app_context():
            self.assertEqual(consulta.consultar_estado(self.ct017).estado, "vigente")

    def test_totp_reutilizado_o_invalido_se_rechaza(self):
        self.compartir()
        with self.assertRaises(consulta.ConsultaDenegada):
            self.compartir()
        with self.assertRaises(consulta.ConsultaDenegada):
            self.compartir(totp="12ab56")
        with self.app.app_context():
            self.assertEqual(get_db().execute(
                "SELECT count(*) FROM consulta_permisos").fetchone()[0], 1)

    def test_totp_se_reserva_en_la_misma_transaccion_que_el_permiso(self):
        def totp_que_escribe(titular_ref, codigo):
            get_db().execute("INSERT INTO auditoria (actor_ref, accion, resultado) "
                             "VALUES ('totp', 'totp.reserva', 'exito')")
            return True
        self.app.extensions["consulta.totp"] = totp_que_escribe
        self.docs[("constancia", "CT-017")] = documento(version=0)  # viola CHECK version >= 1
        with self.assertRaises(Exception):
            self.compartir()
        self.assertNotIn(("totp", "totp.reserva", "exito"), self.auditoria())

    def test_solo_el_titular_comparte_documentos_vigentes(self):
        with self.assertRaises(consulta.ConsultaDenegada):
            self.compartir(codigo=self.ct018)
        with self.assertRaises(consulta.ConsultaDenegada):
            self.compartir(codigo=self.ti017)  # en trámite
        self.assertEqual(self.totp.usados, set())
        self.assertIn(("ALU-017", "consulta.compartir", "denegado"), self.auditoria())

    def test_dos_cotejos_simultaneos_solo_uno_tiene_exito(self):
        permiso = self.compartir()
        barrera = threading.Barrier(2)
        resultados = []

        def intentar():
            with self.app.app_context():
                barrera.wait()
                resultados.append(consulta.cotejar(
                    referencia=permiso.referencia, nombre="Ana María Quishpe",
                    programa="Ingeniería de Software", identificador="UREG-CT-0017"))

        hilos = [threading.Thread(target=intentar) for _ in range(2)]
        for hilo in hilos:
            hilo.start()
        for hilo in hilos:
            hilo.join()
        self.assertEqual(sorted(r.coincide for r in resultados), [False, True])
        self.assertEqual(sum(r.disponible for r in resultados), 1)

    def test_bitacora_no_guarda_datos_del_tercero(self):
        permiso = self.compartir()
        self.cotejar(permiso.referencia, nombre="Dato Secreto Del Tercero")
        with self.app.app_context():
            volcado = "\n".join(get_db().iterdump())
        self.assertNotIn("Dato Secreto", volcado)
        self.assertNotIn(permiso.referencia, volcado)
        self.assertIn((consulta.ACTOR_PUBLICO, "consulta.cotejo", "denegado"), self.auditoria())

    # --- HTTP -------------------------------------------------------------------------

    def test_flujo_http_completo(self):
        cliente = self.app.test_client()
        self.assertEqual(cliente.get("/consulta/mis-documentos").status_code, 401)

        self.titular = "ALU-017"
        pagina = cliente.get("/consulta/mis-documentos").get_data(as_text=True)
        self.assertIn("<svg", pagina)
        self.assertNotIn(self.ct018, pagina)
        csrf = re.search(r'name="csrf" value="([^"]+)"', cliente.get(
            f"/consulta/documentos/{self.ct017}/compartir").get_data(as_text=True)).group(1)

        sin_csrf = cliente.post(f"/consulta/documentos/{self.ct017}/compartir",
                                data={"totp": "123456"})
        self.assertEqual(sin_csrf.status_code, 400)

        qr = cliente.post(f"/consulta/documentos/{self.ct017}/compartir",
                          data={"totp": "123456", "csrf": csrf}).get_data(as_text=True)
        referencia = re.search(r"/cotejo#([A-Za-z0-9_-]{43})", qr).group(1)

        tercero = self.app.test_client()
        abierto = tercero.get("/cotejo").get_data(as_text=True)
        self.assertNotIn(referencia, abierto)
        datos = {"referencia": referencia, "nombre": "Ana María Quishpe",
                 "programa": "Ingeniería de Software", "identificador": "UREG-CT-0017"}
        self.assertIn("Los datos coinciden", tercero.post("/cotejo", data=datos).get_data(as_text=True))
        self.assertIn("Consulta no disponible", tercero.post("/cotejo", data=datos).get_data(as_text=True))

        repetido = cliente.post(f"/consulta/documentos/{self.ct017}/compartir",
                                data={"totp": "123456", "csrf": csrf})
        self.assertEqual(repetido.status_code, 403)

    def test_rutas_demo_desactivadas_por_defecto(self):
        cliente = self.app.test_client()
        self.assertEqual(cliente.get("/consulta/demo/entrar").status_code, 404)


class ConsultaDemoTests(unittest.TestCase):
    def test_totp_rfc6238_vector_oficial(self):
        # RFC 6238, apéndice B: secreto ASCII "12345678901234567890", T = 59 s, SHA-1.
        secreto = "GEZDGNBVGY3TQOJQGEZDGNBVGY3TQOJQ"
        self.assertEqual(consulta_demo.totp(secreto, 59 // 30), "287082")

    def test_modo_demo_de_extremo_a_extremo(self):
        workspace = tempfile.TemporaryDirectory()
        self.addCleanup(workspace.cleanup)
        reloj = Reloj()
        app = create_app({"TESTING": True, "DATABASE": Path(workspace.name) / "d.sqlite3",
                          "CONSULTA_DEMO": True, "CONSULTA_RELOJ": reloj})
        # Expedientes registra la constancia real. Esta prueba recorre solo el simulador.
        app.extensions["consulta.proveedores"]["constancia"] = consulta_demo._proveedor("constancia")
        runner = app.test_cli_runner()
        self.assertNotEqual(runner.invoke(args=["consulta-demo"]).exit_code, 0)
        runner.invoke(args=["cargar-demo"])
        salida = runner.invoke(args=["consulta-demo"])
        self.assertEqual(salida.exit_code, 0, salida.output)

        with app.app_context():
            documentos = consulta.documentos_del_titular("ALU-DEMO-017")
            codigo = next(f["codigo_publico"] for f, d in documentos if f["tipo"] == "constancia")
            secreto = consulta_demo._leer()["totp"]["ALU-DEMO-017"]
            permiso = consulta.autorizar_consulta(
                titular_ref="ALU-DEMO-017", codigo_publico=codigo,
                codigo_totp=consulta_demo.totp(secreto, reloj.ahora // 30))
            with self.assertRaises(consulta.ConsultaDenegada):
                consulta.autorizar_consulta(
                    titular_ref="ALU-DEMO-017", codigo_publico=codigo,
                    codigo_totp=consulta_demo.totp(secreto, reloj.ahora // 30))

        runner.invoke(args=["consulta-demo-legalizar"])
        with app.app_context():
            self.assertEqual(consulta.consultar_estado(codigo).estado, "reemplazado")
            self.assertFalse(consulta.cotejar(
                referencia=permiso.referencia, nombre="Ana María Quishpe Ruiz",
                programa="Ingeniería de Software", identificador="UREG-CT-2026-0017").coincide)

        cliente = app.test_client()
        self.assertEqual(cliente.get("/consulta/demo/entrar").status_code, 200)


if __name__ == "__main__":
    unittest.main()
