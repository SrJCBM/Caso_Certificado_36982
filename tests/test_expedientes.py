import io
import json
import re
import tempfile
import threading
import unittest
from pathlib import Path

from app import create_app
from app.db import get_db
from app.services import consulta, expedientes, expedientes_demo
from app.services.expedientes import Actor, OperacionDenegada, Respaldo

CARRERA = Actor("carrera-demo", frozenset({"carrera"}))
SECRETARIA = Actor("secretaria-demo", frozenset({"secretaria"}))
REGISTRO = Actor("registro-demo", frozenset({"registro"}))
UREG = Actor("ureg-demo", frozenset({"ureg"}))
ACADEMICOS = {clave: True for clave in expedientes.REQUISITOS_ACADEMICOS}
ADMINISTRATIVOS = {clave: True for clave in expedientes.REQUISITOS_ADMINISTRATIVOS}
PDF = b"%PDF-1.4\n% record academico ficticio EXP-017\n%%EOF\n"
PDF_2 = b"%PDF-1.4\n% certificado de no adeudar ficticio\n%%EOF\n"


class ExpedientesBase(unittest.TestCase):
    def setUp(self):
        workspace = tempfile.TemporaryDirectory()
        self.addCleanup(workspace.cleanup)
        self.datos = Path(workspace.name)
        self.app = create_app({
            "TESTING": True,
            "SECRET_KEY": "prueba",
            "DATABASE": self.datos / "prueba.sqlite3",
            "EXPEDIENTES_DEMO": False,
            "CONSULTA_DEMO": False,
        })
        self.app.extensions.pop("expedientes.autorizar", None)
        runner = self.app.test_cli_runner()
        for comando in ("cargar-demo", "expedientes-demo"):
            resultado = runner.invoke(args=[comando])
            self.assertEqual(resultado.exit_code, 0, resultado.output)

    def llamar(self, funcion, *args, **kwargs):
        with self.app.app_context():
            return funcion(*args, **kwargs)

    def informe(self, expediente_id="EXP-017", actor=CARRERA, version_base=None, motivo=None,
                nombre="Ana María Quishpe Ruiz", respaldos=None, conservar=()):
        return self.llamar(
            expedientes.registrar_informe, actor, expediente_id,
            nombre_titular=nombre, programa="Ingeniería de Software", requisitos=ACADEMICOS,
            respaldos=[Respaldo("record.pdf", PDF)] if respaldos is None else respaldos,
            conservar=conservar, motivo=motivo, version_base=version_base,
        )

    def conformar(self, version=1, actor=SECRETARIA, expediente_id="EXP-017"):
        self.llamar(expedientes.conformar, actor, expediente_id, version=version,
                    requisitos=ADMINISTRATIVOS)

    def revisar(self, decision="aprobada", version=1, actor=REGISTRO, motivo=None):
        self.llamar(expedientes.revisar, actor, "EXP-017", version=version,
                    decision=decision, motivo=motivo)

    def emitir(self, actor=UREG, expediente_id="EXP-017"):
        return self.llamar(expedientes.emitir_constancia, actor, expediente_id)

    def aprobado(self):
        self.informe()
        self.conformar()
        self.revisar()

    def estado(self, expediente_id="EXP-017"):
        return self.llamar(expedientes.estado_actual, expediente_id)

    def auditoria(self):
        with self.app.app_context():
            return [tuple(fila) for fila in get_db().execute(
                "SELECT actor_ref, accion, resultado FROM auditoria ORDER BY id")]

    def ejecutar(self, sql, parametros=()):
        with self.app.app_context():
            connection = get_db()
            with connection:
                connection.execute(sql, parametros)


class FlujoExpedienteTests(ExpedientesBase):
    def test_recorrido_completo_emite_constancia_verificable_por_qr(self):
        self.informe()
        self.assertEqual(self.estado(), "pendiente_conformacion")
        self.conformar()
        self.assertEqual(self.estado(), "en_revision")
        self.revisar()
        self.assertEqual(self.estado(), "aprobada")
        identificador = self.emitir()
        self.assertRegex(identificador, r"^UREG-CT-\d{4}-0017$")
        self.assertEqual(self.estado(), "constancia_vigente")

        with self.app.app_context():
            documento = expedientes.proveedor_constancia(identificador)
            codigo = get_db().execute(
                "SELECT codigo_publico FROM consulta_documentos WHERE documento_ref = ?",
                (identificador,)).fetchone()[0]
            self.assertEqual(consulta.consultar_estado(codigo).estado, "vigente")
        self.assertTrue(documento.firma_valida and documento.evidencia_actual)
        self.assertEqual(documento.titular_ref, "ALU-DEMO-017")
        self.assertEqual((documento.nombre_titular, documento.version), ("Ana María Quishpe Ruiz", 1))
        for accion in ("expediente.informe", "expediente.conformar", "expediente.revision",
                       "constancia.emitir"):
            self.assertIn(accion, [fila[1] for fila in self.auditoria() if fila[2] == "exito"])

    def test_expediente_observado_deja_la_constancia_pendiente(self):
        self.informe()
        self.conformar()
        with self.assertRaisesRegex(OperacionDenegada, "motivo"):
            self.revisar("observada")
        self.revisar("observada", motivo="El programa no coincide con el récord.")
        self.assertEqual(self.estado(), "observada")
        with self.assertRaisesRegex(OperacionDenegada, "pendiente"):
            self.emitir()
        self.assertIn(("ureg-demo", "constancia.emitir", "denegado"), self.auditoria())
        with self.app.app_context():
            self.assertIsNone(expedientes.version_aprobada("EXP-017"))
            self.assertEqual(get_db().execute("SELECT count(*) FROM constancias").fetchone()[0], 0)

    def test_aprobacion_anterior_no_autoriza_la_version_corregida(self):
        self.aprobado()
        self.informe(version_base=1, motivo="Corrección del nombre.", nombre="Ana María Quishpe R.",
                     conservar=[])
        self.assertEqual(self.estado(), "pendiente_conformacion")
        with self.assertRaisesRegex(OperacionDenegada, "pendiente"):
            self.emitir()
        with self.app.app_context():
            self.assertIsNone(expedientes.version_aprobada("EXP-017"))
            versiones = expedientes.historial("EXP-017")
        self.assertEqual([v.estado for v in versiones], ["pendiente_conformacion", "sustituida"])
        self.assertIn("Nombre del titular: «Ana María Quishpe Ruiz» → «Ana María Quishpe R.»",
                      versiones[0].cambios)
        # La versión 1 conserva sus firmas en el historial.
        self.assertEqual(set(versiones[1].firmas), {"carrera", "secretaria", "registro"})
        self.assertTrue(versiones[1].verificada)

        self.conformar(version=2)
        self.revisar(version=2)
        self.assertTrue(self.emitir().endswith("-0017-V2"))

    def test_correccion_anula_la_constancia_emitida(self):
        self.aprobado()
        identificador = self.emitir()
        self.informe(version_base=1, motivo="Se detectó un error en el programa.",
                     conservar=[expedientes.hashlib.sha256(PDF).hexdigest()], respaldos=[])
        with self.app.app_context():
            documento = expedientes.proveedor_constancia(identificador)
        self.assertEqual(documento.estado, "anulado")
        self.assertTrue(documento.firma_valida)

    def test_correccion_exige_motivo_y_la_version_a_la_vista(self):
        self.informe()
        with self.assertRaisesRegex(OperacionDenegada, "motivo"):
            self.informe(version_base=1)
        with self.assertRaisesRegex(OperacionDenegada, "cambió"):
            self.informe(version_base=None, motivo="Edición con una pantalla desactualizada.")
        with self.assertRaisesRegex(OperacionDenegada, "cambió"):
            self.informe(expediente_id="EXP-018", version_base=3)

    def test_informe_valida_requisitos_y_respaldos(self):
        with self.assertRaisesRegex(OperacionDenegada, "requisitos académicos"):
            self.llamar(expedientes.registrar_informe, CARRERA, "EXP-017",
                        nombre_titular="Ana", programa="Software",
                        requisitos={**ACADEMICOS, "idioma": False},
                        respaldos=[Respaldo("record.pdf", PDF)])
        with self.assertRaisesRegex(OperacionDenegada, "PDF"):
            self.informe(respaldos=[Respaldo("foto.png", b"\x89PNG\r\n")])
        with self.assertRaisesRegex(OperacionDenegada, "al menos un respaldo"):
            self.informe(respaldos=[])
        with self.assertRaisesRegex(OperacionDenegada, "2 MB"):
            self.informe(respaldos=[Respaldo("grande.pdf", b"%PDF-" + b"0" * expedientes.LIMITE_RESPALDO_BYTES)])
        self.assertEqual(self.estado(), "sin_informe")


class ControlesTests(ExpedientesBase):
    def test_cada_rol_solo_hace_su_operacion(self):
        with self.assertRaises(OperacionDenegada):
            self.informe(actor=REGISTRO)
        self.informe()
        with self.assertRaises(OperacionDenegada):
            self.conformar(actor=CARRERA)
        self.conformar()
        with self.assertRaises(OperacionDenegada):
            self.revisar(actor=UREG)
        with self.assertRaises(OperacionDenegada):
            self.emitir(actor=REGISTRO)
        with self.assertRaises(OperacionDenegada):
            self.emitir(actor=None)
        denegados = [fila for fila in self.auditoria() if fila[2] == "denegado"]
        self.assertEqual(len(denegados), 5)
        self.assertIn(("anonimo", "constancia.emitir", "denegado"), denegados)

    def test_una_persona_no_firma_dos_etapas_de_la_misma_version(self):
        doble = Actor("registro-demo", frozenset({"registro", "ureg"}))
        self.ejecutar("INSERT INTO expediente_claves (clave_id, actor_ref, rol) "
                      "VALUES ('ureg-demo-1', 'registro-demo', 'ureg') "
                      "ON CONFLICT(clave_id) DO NOTHING")
        self.informe()
        self.conformar()
        self.revisar(actor=doble)
        with self.assertRaisesRegex(OperacionDenegada, "no puede emitir"):
            self.emitir(actor=doble)

    def test_sin_clave_habilitada_no_se_firma(self):
        otro = Actor("carrera-2", frozenset({"carrera"}))
        with self.assertRaisesRegex(OperacionDenegada, "clave de firma habilitada"):
            self.informe(actor=otro)
        self.assertEqual(self.estado(), "sin_informe")

    def test_clave_privada_ausente_revierte_la_emision(self):
        self.aprobado()
        (self.datos / "firmas" / "privadas" / "ureg-demo-1.pem").unlink()
        with self.assertLogs(self.app.logger, "ERROR"):
            with self.assertRaisesRegex(OperacionDenegada, "No se pudo firmar"):
                self.emitir()
        self.assertEqual(self.estado(), "aprobada")
        self.assertIn(("ureg-demo", "constancia.emitir", "error"), self.auditoria())
        with self.app.app_context():
            self.assertEqual(get_db().execute(
                "SELECT count(*) FROM consulta_documentos").fetchone()[0], 0)

    def test_copia_alterada_despues_de_la_firma_bloquea_la_emision(self):
        self.aprobado()
        with self.app.app_context():
            contenido = get_db().execute("SELECT contenido FROM expediente_versiones").fetchone()[0]
        alterado = contenido.replace("Ingeniería de Software", "Medicina")
        self.ejecutar("UPDATE expediente_versiones SET contenido = ?", (alterado,))
        with self.assertRaisesRegex(OperacionDenegada, "no verifica"):
            self.emitir()
        self.assertIn(("ureg-demo", "constancia.emitir", "denegado"), self.auditoria())

        # Aunque también recalculen la huella, las firmas quedan ligadas a la original.
        self.ejecutar("UPDATE expediente_versiones SET huella_sha256 = ?",
                      (expedientes.hashlib.sha256(alterado.encode()).hexdigest(),))
        with self.assertRaisesRegex(OperacionDenegada, "no verifica"):
            self.emitir()

    def test_respaldo_alterado_bloquea_la_revision(self):
        self.informe()
        self.conformar()
        huella = expedientes.hashlib.sha256(PDF).hexdigest()
        (self.datos / "respaldos" / f"{huella}.pdf").write_bytes(PDF + b"cambio")
        with self.assertRaisesRegex(OperacionDenegada, "no verifica"):
            self.revisar()
        with self.app.app_context():
            self.assertTrue(any("alterado" in p for p in expedientes.historial("EXP-017")[0].problemas))

    def test_firma_con_clave_de_otra_persona_no_verifica(self):
        self.aprobado()
        self.ejecutar("UPDATE expediente_claves SET actor_ref = 'otra-persona' "
                      "WHERE clave_id = 'registro-demo-1'")
        with self.app.app_context():
            versiones = expedientes.historial("EXP-017")
        self.assertFalse(versiones[0].firmas["registro"].valida)
        self.assertTrue(versiones[0].firmas["carrera"].valida)
        with self.assertRaisesRegex(OperacionDenegada, "no verifica"):
            self.emitir()

    def test_constancia_alterada_no_valida_en_el_verificador(self):
        self.aprobado()
        identificador = self.emitir()
        with self.app.app_context():
            documento = get_db().execute("SELECT documento FROM constancias").fetchone()[0]
        self.ejecutar("UPDATE constancias SET documento = ?",
                      (documento.replace("Ana María Quishpe Ruiz", "Otra Persona"),))
        with self.app.app_context():
            self.assertFalse(expedientes.proveedor_constancia(identificador).firma_valida)
            codigo = get_db().execute("SELECT codigo_publico FROM consulta_documentos").fetchone()[0]
            self.assertFalse(consulta.consultar_estado(codigo).valido)

    def test_dos_emisiones_simultaneas_dejan_una_sola_constancia(self):
        self.aprobado()
        barrera = threading.Barrier(2)
        resultados = []

        def emitir():
            with self.app.app_context():
                barrera.wait()
                resultados.append(expedientes.emitir_constancia(UREG, "EXP-017"))

        hilos = [threading.Thread(target=emitir) for _ in range(2)]
        for hilo in hilos:
            hilo.start()
        for hilo in hilos:
            hilo.join()
        self.assertEqual(len(set(resultados)), 1)
        with self.app.app_context():
            self.assertEqual(get_db().execute("SELECT count(*) FROM constancias").fetchone()[0], 1)

    def test_rotacion_de_clave_conserva_firmas_anteriores(self):
        self.aprobado()
        runner = self.app.test_cli_runner()
        self.assertEqual(runner.invoke(args=["crear-clave-firma-demo", "ureg-demo-2"]).exit_code, 0)
        resultado = runner.invoke(args=["expedientes-habilitar-firmante", "ureg-demo", "ureg", "ureg-demo-2"])
        self.assertEqual(resultado.exit_code, 0, resultado.output)
        self.assertNotEqual(runner.invoke(
            args=["expedientes-habilitar-firmante", "carrera-demo", "carrera", "ureg-demo-2"]).exit_code, 0)
        identificador = self.emitir()
        with self.app.app_context():
            fila = get_db().execute("SELECT clave_id FROM constancias").fetchone()
            self.assertEqual(fila["clave_id"], "ureg-demo-2")
            self.assertTrue(expedientes.proveedor_constancia(identificador).firma_valida)
            self.assertTrue(expedientes.historial("EXP-017")[0].verificada)


class ContratosTests(ExpedientesBase):
    def test_version_aprobada_para_emision(self):
        with self.app.app_context():
            self.assertIsNone(expedientes.version_aprobada("EXP-017"))
            self.assertIsNone(expedientes.version_aprobada("../EXP-017"))
        self.aprobado()
        with self.app.app_context():
            aprobada = expedientes.version_aprobada("EXP-017")
        self.assertEqual((aprobada.version, aprobada.contenido["programa"]), (1, "Ingeniería de Software"))
        self.assertEqual(len(aprobada.huella_sha256), 64)

    def test_reemplazo_de_la_constancia_respeta_la_transaccion_del_llamador(self):
        self.aprobado()
        identificador = self.emitir()
        with self.app.app_context():
            connection = get_db()
            with self.assertRaises(RuntimeError):
                with connection:
                    self.assertTrue(expedientes.reemplazar_constancia("EXP-017", actor_ref="registro-demo"))
                    raise RuntimeError("falla el registro del título")
            self.assertEqual(expedientes.proveedor_constancia(identificador).estado, "vigente")

            with connection:
                expedientes.reemplazar_constancia("EXP-017", actor_ref="registro-demo")
            documento = expedientes.proveedor_constancia(identificador)
            codigo = get_db().execute("SELECT codigo_publico FROM consulta_documentos").fetchone()[0]
            self.assertEqual(consulta.consultar_estado(codigo).estado, "reemplazado")
        self.assertEqual(documento.estado, "reemplazado")
        self.assertEqual(self.estado(), "constancia_reemplazada")
        with self.assertRaisesRegex(OperacionDenegada, "rectificación"):
            self.informe(version_base=1, motivo="Corrección tardía.")

    def test_emision_recibe_solo_la_version_vigente_aprobada(self):
        obtener = self.app.extensions["emision.expediente_aprobado"]
        with self.app.app_context():
            self.assertIsNone(obtener("EXP-017"))
            self.assertIsNone(obtener("../EXP-017"))
        self.informe()
        self.conformar()
        self.revisar("observada", motivo="Falta el certificado de vinculación.")
        with self.app.app_context():
            self.assertIsNone(obtener("EXP-017"))
        self.informe(version_base=1, motivo="Se adjunta el certificado de vinculación.",
                     respaldos=[Respaldo("vinculacion.pdf", PDF_2)],
                     conservar=[expedientes.hashlib.sha256(PDF).hexdigest()])
        self.conformar(version=2)
        self.revisar(version=2)
        with self.app.app_context():
            aprobado = obtener("EXP-017")
            huella = get_db().execute(
                "SELECT huella_sha256 FROM expediente_versiones WHERE version = 2").fetchone()[0]
        self.assertEqual(
            (aprobado.version, aprobado.titular_ref, aprobado.nombre_titular, aprobado.programa),
            (2, "ALU-DEMO-017", "Ana María Quishpe Ruiz", "Ingeniería de Software"))
        self.assertEqual(aprobado.expediente_sha256, huella)
        self.assertRegex(aprobado.fecha_expediente_completo, r"^\d{4}-\d{2}-\d{2}$")
        self.assertTrue(aprobado.firma_valida)

    def test_version_alterada_llega_a_emision_con_firma_invalida(self):
        self.aprobado()
        self.ejecutar("UPDATE expediente_versiones SET contenido = "
                      "replace(contenido, 'Ingeniería de Software', 'Ingeniería Civil')")
        with self.app.app_context():
            aprobado = self.app.extensions["emision.expediente_aprobado"]("EXP-017")
        self.assertFalse(aprobado.firma_valida)

    def test_emision_del_titulo_caduca_la_constancia_en_su_transaccion(self):
        self.aprobado()
        identificador = self.emitir()
        caducar = self.app.extensions["emision.caducar_constancia"]
        with self.app.app_context():
            connection = get_db()
            with self.assertRaises(RuntimeError):
                with connection:
                    connection.execute("BEGIN IMMEDIATE")
                    self.assertTrue(caducar("EXP-017", 1, "TIT-DEMO-017"))
                    raise RuntimeError("falla la última legalización")
            self.assertEqual(expedientes.proveedor_constancia(identificador).estado, "vigente")
            with connection:
                connection.execute("BEGIN IMMEDIATE")
                self.assertTrue(caducar("EXP-017", 1, "TIT-DEMO-017"))
            self.assertEqual(expedientes.proveedor_constancia(identificador).estado, "reemplazado")
        self.assertIn(("modulo-emision", "constancia.reemplazar", "exito"), self.auditoria())

    def test_sin_constancia_emitida_el_titulo_puede_emitirse(self):
        self.aprobado()
        with self.app.app_context():
            self.assertTrue(
                self.app.extensions["emision.caducar_constancia"]("EXP-017", 1, "TIT-DEMO-017"))

    def test_titulo_de_otra_version_no_caduca_la_constancia(self):
        self.aprobado()
        identificador = self.emitir()
        caducar = self.app.extensions["emision.caducar_constancia"]
        with self.app.app_context():
            self.assertFalse(caducar("EXP-017", 2, "TIT-DEMO-017"))
            self.assertFalse(caducar("EXP-999", 1, "TIT-DEMO-999"))
            self.assertEqual(expedientes.proveedor_constancia(identificador).estado, "vigente")

    def test_cotejo_por_qr_temporal_con_la_constancia_real(self):
        self.aprobado()
        identificador = self.emitir()
        self.app.extensions["consulta.totp"] = lambda titular, codigo: codigo == "123456"
        with self.app.app_context():
            codigo = get_db().execute("SELECT codigo_publico FROM consulta_documentos").fetchone()[0]
            permiso = consulta.autorizar_consulta(
                titular_ref="ALU-DEMO-017", codigo_publico=codigo, codigo_totp="123456")
            resultado = consulta.cotejar(
                referencia=permiso.referencia, nombre="ana maria quishpe ruiz",
                programa="Ingeniería de Software", identificador=identificador)
        self.assertTrue(resultado.disponible and resultado.coincide)

    def test_proveedor_ignora_referencias_desconocidas(self):
        with self.app.app_context():
            self.assertIsNone(expedientes.proveedor_constancia("UREG-CT-2026-9999"))
            self.assertIsNone(expedientes.proveedor_constancia("x" * 200))


class HttpTests(ExpedientesBase):
    def setUp(self):
        super().setUp()
        self.actor = None
        self.app.extensions["expedientes.actor"] = lambda: self.actor
        self.cliente = self.app.test_client()

    def csrf(self, ruta):
        return re.search(r'name="csrf" value="([^"]+)"',
                         self.cliente.get(ruta).get_data(as_text=True)).group(1)

    def test_sin_sesion_no_hay_acceso(self):
        self.assertEqual(self.cliente.get("/expedientes/").status_code, 401)
        self.assertEqual(self.cliente.get("/expedientes/EXP-017").status_code, 401)
        self.assertEqual(self.cliente.get("/expedientes/demo/entrar").status_code, 404)
        self.actor = Actor("ALU-DEMO-017", frozenset({"graduado"}))
        self.assertEqual(self.cliente.get("/expedientes/EXP-017").status_code, 403)

    def test_asignacion_de_expedientes_del_modulo_de_acceso(self):
        self.app.extensions["expedientes.autorizar"] = lambda actor, accion, exp: exp == "EXP-017"
        self.actor = CARRERA
        bandeja = self.cliente.get("/expedientes/").get_data(as_text=True)
        self.assertIn("EXP-017", bandeja)
        self.assertNotIn("EXP-018", bandeja)
        self.assertEqual(self.cliente.get("/expedientes/EXP-018").status_code, 403)
        self.assertIn(("carrera-demo", "expediente.ver", "denegado"), self.auditoria())

    def test_recorrido_http_con_csrf_y_respaldo(self):
        self.actor = CARRERA
        csrf = self.csrf("/expedientes/EXP-017/informe")
        formulario = {
            "csrf": csrf, "nombre_titular": "Ana María Quishpe Ruiz",
            "programa": "Ingeniería de Software", "version_base": "",
            **{clave: "si" for clave in expedientes.REQUISITOS_ACADEMICOS},
        }
        sin_csrf = self.cliente.post("/expedientes/EXP-017/informe",
                                     data={**formulario, "csrf": "x"})
        self.assertEqual(sin_csrf.status_code, 400)
        respuesta = self.cliente.post(
            "/expedientes/EXP-017/informe", content_type="multipart/form-data",
            data={**formulario, "respaldos": (io.BytesIO(PDF), "record ficticio.pdf")},
        )
        self.assertEqual(respuesta.status_code, 302)
        self.assertEqual(respuesta.headers["Cache-Control"], "no-store")

        self.actor = SECRETARIA
        self.cliente.post("/expedientes/EXP-017/versiones/1/conformar",
                          data={"csrf": csrf, **{c: "si" for c in expedientes.REQUISITOS_ADMINISTRATIVOS}})
        self.actor = REGISTRO
        pagina = self.cliente.get("/expedientes/EXP-017").get_data(as_text=True)
        self.assertIn("Revisión de Registro", pagina)
        self.assertIn("record ficticio.pdf", pagina)
        self.assertNotIn(str(self.datos), pagina)
        self.cliente.post("/expedientes/EXP-017/versiones/1/revision",
                          data={"csrf": csrf, "decision": "aprobada"})
        self.actor = UREG
        self.cliente.post("/expedientes/EXP-017/constancia", data={"csrf": csrf})
        pagina = self.cliente.get("/expedientes/EXP-017").get_data(as_text=True)
        self.assertIn("Constancia emitida y vigente", pagina)
        self.assertIn("/verificar?codigo=", pagina)
        self.assertNotIn("no verifica", pagina)

    def test_errores_de_negocio_se_muestran_sin_cambiar_el_estado(self):
        self.informe()
        self.actor = UREG
        with self.cliente.session_transaction() as sesion:
            sesion["expedientes_csrf"] = "token-de-prueba"
        respuesta = self.cliente.post("/expedientes/EXP-017/constancia",
                                      data={"csrf": "token-de-prueba"},
                                      follow_redirects=True)
        self.assertIn("pendiente", respuesta.get_data(as_text=True))
        self.assertEqual(self.estado(), "pendiente_conformacion")


class DemoTests(unittest.TestCase):
    def test_modo_demo_entra_con_personal_ficticio(self):
        workspace = tempfile.TemporaryDirectory()
        self.addCleanup(workspace.cleanup)
        app = create_app({"TESTING": True, "DATABASE": Path(workspace.name) / "d.sqlite3",
                          "EXPEDIENTES_DEMO": True})
        app.extensions["expedientes.actor"] = expedientes_demo.actor_demo
        app.extensions.pop("expedientes.autorizar", None)
        runner = app.test_cli_runner()
        runner.invoke(args=["cargar-demo"])
        for _ in range(2):
            resultado = runner.invoke(args=["expedientes-demo"])
            self.assertEqual(resultado.exit_code, 0, resultado.output)
        cliente = app.test_client()
        self.assertEqual(cliente.get("/expedientes/").status_code, 302)
        csrf = re.search(r'name="csrf" value="([^"]+)"',
                         cliente.get("/expedientes/demo/entrar").get_data(as_text=True)).group(1)
        self.assertEqual(cliente.post("/expedientes/demo/entrar",
                                      data={"csrf": csrf, "actor": "admin"}).status_code, 400)
        cliente.post("/expedientes/demo/entrar", data={"csrf": csrf, "actor": "carrera-demo"})
        self.assertIn("Registrar informe", cliente.get("/expedientes/EXP-017").get_data(as_text=True))
        salida = runner.invoke(args=["expedientes-demo-reemplazar", "EXP-017"])
        self.assertIn("No había una constancia vigente", salida.output)
        with app.app_context():
            claves = get_db().execute("SELECT count(*) FROM expediente_claves").fetchone()[0]
        self.assertEqual(claves, 4)


if __name__ == "__main__":
    unittest.main()
