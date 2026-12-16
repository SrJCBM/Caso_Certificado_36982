import hashlib
import re
import sqlite3
import tempfile
import unittest
from datetime import date
from importlib.resources import files
from pathlib import Path
from unittest.mock import patch

from app import create_app
from app.db import MIGRATIONS, get_db
from app.services import consulta, emision, emision_demo, expedientes
from app.services.crypto_provider import obtener_proveedor


class TotpPrueba:
    def __init__(self, codigo="654321"):
        self.codigo = codigo
        self.usados = set()

    def __call__(self, titular_ref, codigo):
        if codigo != self.codigo or (titular_ref, codigo) in self.usados:
            return False
        self.usados.add((titular_ref, codigo))
        return True


class EmisionTests(unittest.TestCase):
    def setUp(self):
        workspace = tempfile.TemporaryDirectory()
        self.addCleanup(workspace.cleanup)
        self.database = Path(workspace.name) / "prueba.sqlite3"
        self.app = create_app(
            {
                "TESTING": True,
                "SECRET_KEY": "clave-pruebas-emision",
                "DATABASE": self.database,
                "CONSULTA_DEMO": False,
                "EMISION_DEMO": False,
            }
        )
        # Compatibilidad con el módulo acceso (docs/acceso.md): las pruebas unitarias usan
        # actores en memoria sin cuentas en BD ni TOTP persistido salvo que cada prueba lo fije.
        self.app.extensions.pop("emision.autorizar", None)
        self.app.extensions.pop("emision.actor_actual", None)
        self.app.extensions.pop("consulta.totp", None)
        self.app.test_cli_runner().invoke(args=["cargar-demo"])

        self.actores = {
            "sec_acad": emision.Actor("sec-acad-01", "secretario_academico", "sec-acad-1"),
            "dir_carr": emision.Actor("dir-carr-01", "director_carrera", "dir-carr-1"),
            "dir_ureg": emision.Actor("dir-ureg-01", "director_registro", "dir-ureg-1"),
            "dir_dept": emision.Actor("dir-dept-01", "director_departamento", "dir-dept-1"),
            "tec_ureg": emision.Actor("tec-ureg-01", "tecnico_registro", "tec-ureg-1"),
            "op_sniese": emision.Actor("op-sniese-01", "operador_sniese", "op-sniese-1"),
            "sec_gen": emision.Actor("sec-gen-01", "secretaria_general", "sec-gen-1"),
            "vicerrec": emision.Actor("vicerrec-01", "vicerrectorado", "vicerrec-1"),
            "rector": emision.Actor("rector-01", "rectorado", "rector-1"),
            "ventanilla": emision.Actor("ventanilla-01", "operador_entrega", None),
            "alu17": emision.Actor("ALU-DEMO-017", "graduado", None),
            "alu18": emision.Actor("ALU-DEMO-018", "graduado", None),
        }

        with self.app.app_context():
            prov = obtener_proveedor()
            for actor in self.actores.values():
                if actor.clave_id:
                    prov.crear_clave_demo(actor.clave_id)

        self.constancias = {"EXP-017": "vigente", "EXP-018": "vigente"}
        self.fallar_caducidad = False
        self.expedientes = {
            "EXP-017": self._crear_exp("EXP-017", 1, "ALU-DEMO-017", "Ana María Quishpe Ruiz", "Ingeniería de Software"),
            "EXP-018": self._crear_exp("EXP-018", 1, "ALU-DEMO-018", "Luis Fernando Andrade Paz", "Ingeniería en TI"),
        }
        self.app.extensions["emision.expediente_aprobado"] = lambda exp_id: self.expedientes.get(exp_id)
        self.app.extensions["emision.caducar_constancia"] = self._caducar_constancia
        self.app.extensions["emision.claves_por_firmante"] = {
            actor.actor_ref: {actor.clave_id} for actor in self.actores.values() if actor.clave_id
        }

    def _crear_exp(self, exp_id, version, titular_ref, nombre, programa):
        huella = hashlib.sha256(f"{exp_id}|v{version}|{titular_ref}|{programa}".encode()).hexdigest()
        return emision.ExpedienteAprobado(
            expediente_id=exp_id,
            version=version,
            titular_ref=titular_ref,
            nombre_titular=nombre,
            programa=programa,
            expediente_sha256=huella,
            fecha_expediente_completo="2026-12-01",
            firma_valida=True,
        )

    def _caducar_constancia(self, expediente_id, version, titulo_ref):
        if self.fallar_caducidad:
            return False
        self.constancias[expediente_id] = "reemplazado"
        return True

    def _completar_acta_y_resolucion(self, exp_id="EXP-017", version=1):
        acta = emision.elaborar_acta(actor=self.actores["sec_acad"], expediente_id=exp_id, version_esperada=version)
        emision.suscribir_acta(actor=self.actores["dir_carr"], acta_id=acta["id"], version_esperada=version)
        emision.suscribir_acta(actor=self.actores["sec_acad"], acta_id=acta["id"], version_esperada=version)
        acta = emision.suscribir_acta(actor=self.actores["dir_ureg"], acta_id=acta["id"], version_esperada=version)
        resolucion = emision.autorizar_emision(
            actor=self.actores["dir_dept"], expediente_id=exp_id, version_esperada=version
        )
        return acta, resolucion

    def _completar_hasta_en_legalizacion(self, exp_id="EXP-017"):
        _, resolucion = self._completar_acta_y_resolucion(exp_id)
        lote = emision.preparar_lote(actor=self.actores["tec_ureg"], resolucion_ids=[resolucion["id"]])
        emision.autorizar_lote(actor=self.actores["dir_ureg"], lote_id=lote["id"], aprobar=True)
        exp = self.expedientes[exp_id]
        emision.cargar_y_conciliar_sniese(
            actor=self.actores["op_sniese"],
            lote_id=lote["id"],
            respuesta_sniese={
                "aceptado": True,
                "registros": [
                    {
                        "evento_id": f"EV-{exp_id}-1",
                        "expediente_id": exp_id,
                        "version": exp.version,
                        "titular_ref": exp.titular_ref,
                        "programa": exp.programa,
                        "numero_registro": f"1027-2026-{exp_id}",
                    }
                ],
            },
        )
        titulo = get_db().execute(
            "SELECT * FROM emision_titulos WHERE expediente_id = ? AND version = ?",
            (exp_id, exp.version),
        ).fetchone()
        return dict(titulo)

    def _legalizar_completo(self, titulo_id):
        etapas = [
            ("registro", "dir_ureg"),
            ("secretaria_general", "sec_gen"),
            ("vicerrectorado", "vicerrec"),
            ("rectorado", "rector"),
        ]
        ultimo = None
        for etapa, clave_actor in etapas:
            ultimo = emision.legalizar_etapa(
                actor=self.actores[clave_actor], titulo_id=titulo_id, etapa=etapa
            )
        return ultimo

    def test_acta_incompleta_no_habilita_resolucion_y_calcula_plazo(self):
        with self.app.app_context():
            acta = emision.elaborar_acta(actor=self.actores["sec_acad"], expediente_id="EXP-017")
            emision.suscribir_acta(actor=self.actores["dir_carr"], acta_id=acta["id"], version_esperada=1)
            acta_dos = emision.suscribir_acta(actor=self.actores["sec_acad"], acta_id=acta["id"], version_esperada=1)
            self.assertEqual(acta_dos["estado"], "pendiente_firmas")

            with self.assertRaises(emision.ConflictoEstado):
                emision.autorizar_emision(actor=self.actores["dir_dept"], expediente_id="EXP-017", version_esperada=1)

            acta_tres = emision.suscribir_acta(actor=self.actores["dir_ureg"], acta_id=acta["id"], version_esperada=1)
            self.assertEqual(acta_tres["estado"], "emitida")
            self.assertIsNotNone(acta_tres["fecha_emision_utc"])
            self.assertTrue(emision.verificar_firmas_acta(acta["id"]))

            plazo = emision.calcular_plazo_registro("2026-12-05T10:00:00Z", "2026-12-01", hoy=date(2026, 12, 15))
            self.assertEqual(plazo["fecha_limite_ces"], "2027-01-19")
            self.assertEqual(plazo["fecha_limite_exigente"], "2027-01-19")
            self.assertEqual(plazo["dias_restantes"], 35)

    def test_alteracion_directa_en_sqlite_bloquea_resolucion_y_verificacion_qr(self):
        with self.app.app_context():
            acta = emision.elaborar_acta(actor=self.actores["sec_acad"], expediente_id="EXP-017")
            emision.suscribir_acta(actor=self.actores["dir_carr"], acta_id=acta["id"], version_esperada=1)
            emision.suscribir_acta(actor=self.actores["sec_acad"], acta_id=acta["id"], version_esperada=1)
            emision.suscribir_acta(actor=self.actores["dir_ureg"], acta_id=acta["id"], version_esperada=1)

            # Simular ataque S07: modificar la carrera directamente en SQLite.
            with get_db():
                get_db().execute(
                    "UPDATE emision_actas SET programa = 'Medicina Alterada' WHERE id = ?", (acta["id"],)
                )

            self.assertFalse(emision.verificar_firmas_acta(acta["id"]))
            with self.assertRaises(emision.IntegridadInvalida):
                emision.autorizar_emision(actor=self.actores["dir_dept"], expediente_id="EXP-017", version_esperada=1)

            alertas = emision.listar_alertas()
            self.assertEqual(alertas[0]["tipo"], "firma_invalida")

    def test_correccion_invalida_version_anterior_y_doble_resolucion_es_idempotente(self):
        with self.app.app_context():
            acta_v1, res_v1 = self._completar_acta_y_resolucion("EXP-017", version=1)
            res_repetida = emision.autorizar_emision(
                actor=self.actores["dir_dept"], expediente_id="EXP-017", version_esperada=1
            )
            self.assertEqual(res_v1["id"], res_repetida["id"])

            # Corrección del expediente a v2 invalida v1 sin borrar firmas ni historial.
            self.expedientes["EXP-017"] = self._crear_exp(
                "EXP-017", 2, "ALU-DEMO-017", "Ana María Quishpe Ruiz", "Ingeniería de Software"
            )
            emision.invalidar_version(actor=self.actores["dir_carr"], expediente_id="EXP-017", version_anterior=1)

            with self.assertRaises(emision.ConflictoEstado):
                emision.preparar_lote(actor=self.actores["tec_ureg"], resolucion_ids=[res_v1["id"]])

            firmas_v1 = get_db().execute(
                "SELECT count(*) FROM emision_firmas WHERE expediente_id = 'EXP-017' AND version = 1"
            ).fetchone()[0]
            self.assertEqual(firmas_v1, 4)  # 3 del acta + 1 de resolución conservadas en historial.

            acta_v2, res_v2 = self._completar_acta_y_resolucion("EXP-017", version=2)
            self.assertEqual(acta_v2["version"], 2)
            self.assertNotEqual(res_v1["codigo_resolucion"], res_v2["codigo_resolucion"])

    def test_separacion_de_funciones_en_lote_incluso_acumulando_roles(self):
        with self.app.app_context():
            _, res = self._completar_acta_y_resolucion("EXP-017")
            usuario_doble = emision.Actor(
                actor_ref="tec-ureg-01",
                rol="director_registro",
                clave_id="dir-ureg-1",
                roles=frozenset({"tecnico_registro", "director_registro", "operador_sniese"}),
            )
            lote = emision.preparar_lote(actor=self.actores["tec_ureg"], resolucion_ids=[res["id"]])

            # S06: la misma cuenta no puede autorizar el lote que preparó aunque tenga ambos roles.
            with self.assertRaises(emision.AccesoDenegado):
                emision.autorizar_lote(actor=usuario_doble, lote_id=lote["id"], aprobar=True)

            emision.autorizar_lote(actor=self.actores["dir_ureg"], lote_id=lote["id"], aprobar=True)

            # Quien autorizó no puede cargar al SNIESE aunque acumule rol de operador.
            director_con_carga = emision.Actor(
                actor_ref="dir-ureg-01",
                rol="operador_sniese",
                clave_id="dir-ureg-1",
                roles=frozenset({"director_registro", "operador_sniese"}),
            )
            with self.assertRaises(emision.AccesoDenegado):
                emision.cargar_y_conciliar_sniese(
                    actor=director_con_carga, lote_id=lote["id"], respuesta_sniese={"aceptado": True, "registros": []}
                )

    def test_archivo_de_lote_alterado_bloquea_carga_sniese(self):
        with self.app.app_context():
            _, res = self._completar_acta_y_resolucion("EXP-017")
            lote = emision.preparar_lote(actor=self.actores["tec_ureg"], resolucion_ids=[res["id"]])
            emision.autorizar_lote(actor=self.actores["dir_ureg"], lote_id=lote["id"], aprobar=True)

            # S14: cambiar un solo carácter del archivo después de autorizado.
            with get_db():
                get_db().execute(
                    "UPDATE emision_lotes SET archivo_contenido = archivo_contenido || ' ' WHERE id = ?",
                    (lote["id"],),
                )

            with self.assertRaises(emision.IntegridadInvalida):
                emision.cargar_y_conciliar_sniese(
                    actor=self.actores["op_sniese"],
                    lote_id=lote["id"],
                    respuesta_sniese={"aceptado": True, "registros": []},
                )
            self.assertEqual(emision.listar_alertas()[0]["tipo"], "sniese_alterado")

    def test_rechazo_sniese_conserva_constancia_y_discrepancia_bloquea_legalizacion(self):
        with self.app.app_context():
            _, res = self._completar_acta_y_resolucion("EXP-017")
            lote = emision.preparar_lote(actor=self.actores["tec_ureg"], resolucion_ids=[res["id"]])
            emision.autorizar_lote(actor=self.actores["dir_ureg"], lote_id=lote["id"], aprobar=True)

            # Rechazo SNIESE: constancia sigue vigente y se permite reintento.
            rechazo = emision.cargar_y_conciliar_sniese(
                actor=self.actores["op_sniese"],
                lote_id=lote["id"],
                respuesta_sniese={"aceptado": False, "motivo": "Error temporal de red"},
            )
            self.assertEqual(rechazo.estado_lote, "rechazado")
            self.assertEqual(self.constancias["EXP-017"], "vigente")

            # Reintento con registro ajeno (S13) + dato alterado para EXP-017.
            conc = emision.cargar_y_conciliar_sniese(
                actor=self.actores["op_sniese"],
                lote_id=lote["id"],
                respuesta_sniese={
                    "aceptado": True,
                    "registros": [
                        {
                            "evento_id": "EV-AJENO",
                            "expediente_id": "EXP-999",
                            "version": 1,
                            "titular_ref": "ALU-INTRUSO",
                            "programa": "Derecho",
                            "numero_registro": "1027-2026-999",
                        },
                        {
                            "evento_id": "EV-ALTERADO",
                            "expediente_id": "EXP-017",
                            "version": 1,
                            "titular_ref": "ALU-DEMO-017",
                            "programa": "Otra Carrera",
                            "numero_registro": "1027-2026-017",
                        },
                    ],
                },
            )
            self.assertEqual(conc.estado_lote, "con_discrepancia")
            self.assertEqual(conc.discrepancias, 2)
            self.assertEqual(self.constancias["EXP-017"], "vigente")
            self.assertEqual(
                get_db().execute("SELECT count(*) FROM emision_titulos").fetchone()[0], 0
            )
            tipos_alerta = {a["tipo"] for a in emision.listar_alertas()}
            self.assertIn("sniese_ajeno", tipos_alerta)
            self.assertIn("sniese_alterado", tipos_alerta)

    def test_legalizacion_atomica_caduca_constancia_y_conecta_qr_estable(self):
        with self.app.app_context():
            titulo = self._completar_hasta_en_legalizacion("EXP-017")
            self.assertEqual(self.constancias["EXP-017"], "vigente")

            # No se puede saltar el orden de legalización ni avisar retiro antes de terminar.
            with self.assertRaises(emision.ConflictoEstado):
                emision.legalizar_etapa(
                    actor=self.actores["rector"], titulo_id=titulo["id"], etapa="rectorado"
                )
            with self.assertRaises(emision.ConflictoEstado):
                emision.confirmar_custodia_y_avisar(
                    actor=self.actores["ventanilla"], titulo_id=titulo["id"]
                )

            # Si falla la caducidad de la constancia, se revierte toda la emisión (atomicidad S19).
            emision.legalizar_etapa(actor=self.actores["dir_ureg"], titulo_id=titulo["id"], etapa="registro")
            emision.legalizar_etapa(actor=self.actores["sec_gen"], titulo_id=titulo["id"], etapa="secretaria_general")
            emision.legalizar_etapa(actor=self.actores["vicerrec"], titulo_id=titulo["id"], etapa="vicerrectorado")
            self.fallar_caducidad = True
            with self.assertRaises(emision.ConflictoEstado):
                emision.legalizar_etapa(actor=self.actores["rector"], titulo_id=titulo["id"], etapa="rectorado")
            self.assertEqual(
                get_db().execute("SELECT estado FROM emision_titulos WHERE id = ?", (titulo["id"],)).fetchone()[0],
                "en_legalizacion",
            )

            # Al restaurar la caducidad, la 4.ª firma emite, caduca constancia y registra QR estable.
            self.fallar_caducidad = False
            emitido = emision.legalizar_etapa(
                actor=self.actores["rector"], titulo_id=titulo["id"], etapa="rectorado"
            )
            self.assertEqual(emitido["estado"], "emitido")
            self.assertEqual(self.constancias["EXP-017"], "reemplazado")
            self.assertIsNotNone(emitido["codigo_qr"])

            estado_qr = consulta.consultar_estado(emitido["codigo_qr"])
            self.assertTrue(estado_qr.valido)
            self.assertEqual(estado_qr.estado, "emitido")

            # Si alguien altera el título en SQLite después de emitido, el QR deja de validar.
            with get_db():
                get_db().execute(
                    "UPDATE emision_titulos SET nombre_titular = 'Impostor' WHERE id = ?",
                    (titulo["id"],),
                )
            self.assertFalse(consulta.consultar_estado(emitido["codigo_qr"]).valido)

    def test_custodia_aviso_generico_y_retiro_personal_unico(self):
        with self.app.app_context():
            titulo = self._completar_hasta_en_legalizacion("EXP-017")
            self._legalizar_completo(titulo["id"])

            disponible = emision.confirmar_custodia_y_avisar(
                actor=self.actores["ventanilla"], titulo_id=titulo["id"]
            )
            disponible_repetido = emision.confirmar_custodia_y_avisar(
                actor=self.actores["ventanilla"], titulo_id=titulo["id"]
            )
            self.assertEqual(disponible["aviso_disponible_utc"], disponible_repetido["aviso_disponible_utc"])

            # S24: aviso genérico sin datos académicos ni cédula.
            aviso = emision.aviso_generico_disponibilidad(disponible)
            self.assertNotIn("Ana María", aviso)
            self.assertNotIn("Ingeniería", aviso)
            self.assertNotIn("ALU-DEMO-017", aviso)

            # Cédula distinta bloquea entrega personal.
            with self.assertRaises(emision.AccesoDenegado):
                emision.registrar_entrega(
                    actor=self.actores["ventanilla"],
                    titulo_id=titulo["id"],
                    modalidad="personal",
                    receptor_ref="ALU-DEMO-018",
                    cotejo_conforme=True,
                )

            entrega = emision.registrar_entrega(
                actor=self.actores["ventanilla"],
                titulo_id=titulo["id"],
                modalidad="personal",
                receptor_ref="ALU-DEMO-017",
                cotejo_conforme=True,
            )
            self.assertEqual(entrega["punto_entrega"], "matriz")
            self.assertEqual(entrega["modalidad"], "personal")

            # S22: segunda entrega rechazada.
            with self.assertRaises(emision.ConflictoEstado):
                emision.registrar_entrega(
                    actor=self.actores["ventanilla"],
                    titulo_id=titulo["id"],
                    modalidad="personal",
                    receptor_ref="ALU-DEMO-017",
                    cotejo_conforme=True,
                )

    def test_integracion_constancia_real_qr_y_emision_atomica(self):
        runner = self.app.test_cli_runner()
        resultado = runner.invoke(args=["expedientes-demo"])
        self.assertEqual(resultado.exit_code, 0, resultado.output)
        self.app.extensions.pop("expedientes.autorizar", None)
        self.app.extensions["emision.expediente_aprobado"] = expedientes.expediente_para_emision
        self.app.extensions["emision.caducar_constancia"] = expedientes.caducar_constancia_por_titulo

        carrera = expedientes.Actor("carrera-demo", frozenset({"carrera"}))
        secretaria = expedientes.Actor("secretaria-demo", frozenset({"secretaria"}))
        registro = expedientes.Actor("registro-demo", frozenset({"registro"}))
        ureg = expedientes.Actor("ureg-demo", frozenset({"ureg"}))

        with self.app.app_context():
            for exp_id, emitir_constancia in (("EXP-017", True), ("EXP-018", False)):
                with self.subTest(expediente=exp_id):
                    expedientes.registrar_informe(
                        carrera, exp_id, nombre_titular="Persona Ficticia", programa="Software",
                        requisitos={clave: True for clave in expedientes.REQUISITOS_ACADEMICOS},
                        respaldos=[expedientes.Respaldo("record.pdf", b"%PDF-1.4\n%%EOF\n")],
                    )
                    expedientes.conformar(
                        secretaria, exp_id, version=1,
                        requisitos={clave: True for clave in expedientes.REQUISITOS_ADMINISTRATIVOS},
                    )
                    expedientes.revisar(registro, exp_id, version=1, decision="aprobada")
                    self.expedientes[exp_id] = expedientes.expediente_para_emision(exp_id)
                    if emitir_constancia:
                        expedientes.emitir_constancia(ureg, exp_id)

                    titulo = self._completar_hasta_en_legalizacion(exp_id)
                    if emitir_constancia:
                        with patch.object(consulta, "registrar_documento", side_effect=RuntimeError("prueba")):
                            with self.assertRaisesRegex(RuntimeError, "prueba"):
                                self._legalizar_completo(titulo["id"])
                        estado = get_db().execute(
                            "SELECT estado FROM constancias WHERE expediente_id = ?", (exp_id,)
                        ).fetchone()[0]
                        self.assertEqual(estado, "vigente")
                        estado = get_db().execute(
                            "SELECT estado FROM emision_titulos WHERE id = ?", (titulo["id"],)
                        ).fetchone()[0]
                        self.assertEqual(estado, "en_legalizacion")
                        expedientes_qr = get_db().execute(
                            "SELECT count(*) FROM consulta_documentos WHERE tipo = 'titulo' AND expediente_id = ?",
                            (exp_id,),
                        ).fetchone()[0]
                        self.assertEqual(expedientes_qr, 0)
                        emitido = emision.legalizar_etapa(
                            actor=self.actores["rector"], titulo_id=titulo["id"], etapa="rectorado"
                        )
                        estado = get_db().execute(
                            "SELECT estado FROM constancias WHERE expediente_id = ?", (exp_id,)
                        ).fetchone()[0]
                        self.assertEqual(estado, "reemplazada")
                    else:
                        emitido = self._legalizar_completo(titulo["id"])
                    self.assertEqual(emitido["estado"], "emitido")
                    codigo = get_db().execute(
                        "SELECT codigo_publico FROM consulta_documentos WHERE tipo = 'titulo' AND expediente_id = ?",
                        (exp_id,),
                    ).fetchone()[0]
                    self.assertEqual(consulta.consultar_estado(codigo).estado, "emitido")

    def test_retiro_presencial_por_defecto_y_cotejo_dentro_de_la_transaccion(self):
        def totp_no_requerido(*_):
            self.fail("La presencia de Authenticator no activa el requisito de retiro.")

        self.app.extensions["consulta.totp"] = totp_no_requerido
        with self.app.app_context():
            titulo = self._completar_hasta_en_legalizacion("EXP-017")
            self._legalizar_completo(titulo["id"])
            emision.confirmar_custodia_y_avisar(actor=self.actores["ventanilla"], titulo_id=titulo["id"])
            aut = emision.registrar_autorizacion_delegado(
                actor=self.actores["alu17"], titulo_id=titulo["id"],
                delegado_ref="DELEGADO-DEMO-01", delegado_nombre="Persona de prueba",
            )

            connection = get_db()
            lecturas = []

            def comprobar_lectura(sql):
                if sql.lstrip().startswith("SELECT * FROM emision_autorizaciones_retiro"):
                    lecturas.append(connection.in_transaction)

            connection.set_trace_callback(comprobar_lectura)
            try:
                entrega = emision.registrar_entrega(
                    actor=self.actores["ventanilla"], titulo_id=titulo["id"],
                    modalidad="delegado", receptor_ref="DELEGADO-DEMO-01", autorizacion_id=aut["id"],
                )
            finally:
                connection.set_trace_callback(None)

            self.assertEqual(lecturas, [True])
            self.assertEqual(entrega["autorizacion_id"], aut["id"])

    def test_retiro_delegado_con_totp_revocacion_y_bloqueo_en_ventanilla(self):
        self.app.config["EMISION_EXIGIR_TOTP_DELEGADO"] = True
        self.app.extensions["consulta.totp"] = TotpPrueba("654321")
        with self.app.app_context():
            titulo = self._completar_hasta_en_legalizacion("EXP-017")
            self._legalizar_completo(titulo["id"])
            emision.confirmar_custodia_y_avisar(actor=self.actores["ventanilla"], titulo_id=titulo["id"])

            # S05: otro titular no puede designar delegado sobre EXP-017.
            with self.assertRaises(emision.AccesoDenegado):
                emision.registrar_autorizacion_delegado(
                    actor=self.actores["alu18"],
                    titulo_id=titulo["id"],
                    delegado_ref="DELEGADO-DEMO-01",
                    delegado_nombre="Carlos Pérez",
                    codigo_totp="654321",
                )

            # S21: sin TOTP válido se rechaza la designación.
            with self.assertRaises(emision.AccesoDenegado):
                emision.registrar_autorizacion_delegado(
                    actor=self.actores["alu17"],
                    titulo_id=titulo["id"],
                    delegado_ref="DELEGADO-DEMO-01",
                    delegado_nombre="Carlos Pérez",
                    codigo_totp="000000",
                )

            aut = emision.registrar_autorizacion_delegado(
                actor=self.actores["alu17"],
                titulo_id=titulo["id"],
                delegado_ref="DELEGADO-DEMO-01",
                delegado_nombre="Carlos Pérez",
                codigo_totp="654321",
            )

            # Revocar después del aviso bloquea la entrega al tercero (S22).
            emision.revocar_autorizacion_delegado(
                actor=self.actores["alu17"], autorizacion_id=aut["id"], motivo="Cambio de representante"
            )
            with self.assertRaises(emision.AccesoDenegado):
                emision.registrar_entrega(
                    actor=self.actores["ventanilla"],
                    titulo_id=titulo["id"],
                    modalidad="delegado",
                    receptor_ref="DELEGADO-DEMO-01",
                    cotejo_conforme=True,
                )

            # Nueva designación con nuevo TOTP; cédula distinta en ventanilla bloquea.
            self.app.extensions["consulta.totp"] = TotpPrueba("987654")
            emision.registrar_autorizacion_delegado(
                actor=self.actores["alu17"],
                titulo_id=titulo["id"],
                delegado_ref="DELEGADO-DEMO-02",
                delegado_nombre="María López",
                codigo_totp="987654",
            )
            with self.assertRaises(emision.AccesoDenegado):
                emision.registrar_entrega(
                    actor=self.actores["ventanilla"],
                    titulo_id=titulo["id"],
                    modalidad="delegado",
                    receptor_ref="DELEGADO-OTRO",
                    cotejo_conforme=True,
                )

            entrega = emision.registrar_entrega(
                actor=self.actores["ventanilla"],
                titulo_id=titulo["id"],
                modalidad="delegado",
                receptor_ref="DELEGADO-DEMO-02",
                cotejo_conforme=True,
            )
            self.assertEqual(entrega["receptor_ref"], "DELEGADO-DEMO-02")

    def test_rutas_http_seguridad_csrf_cabeceras_sin_carga_cedulas_y_demo(self):
        # Con EMISION_DEMO=False, demo responde 404 y rutas protegidas exigen sesión (401).
        cliente = self.app.test_client()
        self.assertEqual(cliente.get("/emision/demo/entrar").status_code, 404)
        resp_401 = cliente.get("/emision")
        self.assertEqual(resp_401.status_code, 401)
        self.assertEqual(resp_401.headers["Cache-Control"], "no-store")
        self.assertEqual(resp_401.headers["X-Content-Type-Options"], "nosniff")

        # Flujo HTTP en modo demo.
        workspace = tempfile.TemporaryDirectory()
        self.addCleanup(workspace.cleanup)
        app_demo = create_app(
            {
                "TESTING": True,
                "DATABASE": Path(workspace.name) / "demo.sqlite3",
                "EMISION_DEMO": True,
                "CONSULTA_DEMO": False,
            }
        )
        app_demo.extensions.pop("emision.autorizar", None)
        app_demo.extensions["emision.actor_actual"] = emision_demo._actor_demo
        runner = app_demo.test_cli_runner()
        runner.invoke(args=["cargar-demo"])
        self.assertEqual(runner.invoke(args=["emision-demo"]).exit_code, 0)

        cli = app_demo.test_client()
        pagina_login = cli.get("/emision/demo/entrar").get_data(as_text=True)
        csrf = re.search(r'name="csrf" value="([^"]+)"', pagina_login).group(1)

        # Sin CSRF -> 400.
        self.assertEqual(cli.post("/emision/demo/entrar", data={"actor_ref": "sec-acad-01"}).status_code, 400)

        # Entrar como secretario académico y verificar que no hay carga de archivos de cédula.
        resp = cli.post(
            "/emision/demo/entrar", data={"actor_ref": "sec-acad-01", "csrf": csrf}, follow_redirects=True
        )
        cuerpo = resp.get_data(as_text=True)
        self.assertEqual(resp.status_code, 200)
        self.assertNotIn('type="file"', cuerpo)
        self.assertIn("EXP-017", cuerpo)

        # Entrar como graduado y abrir el formato imprimible sin subida de cédulas.
        cli.post("/emision/demo/entrar", data={"actor_ref": "ALU-DEMO-017", "csrf": csrf})
        formato = cli.get("/emision/formato-autorizacion").get_data(as_text=True)
        self.assertIn("Formato de autorización", formato)
        self.assertNotIn('type="file"', formato)

    def test_migraciones_conservan_base_desde_version_cuatro(self):
        workspace = tempfile.TemporaryDirectory()
        self.addCleanup(workspace.cleanup)
        ruta_db = Path(workspace.name) / "previa.sqlite3"
        root = files("app").joinpath("sql")
        conn = sqlite3.connect(ruta_db)
        try:
            with conn:
                for archivo in ("schema.sql", "auditoria.sql", "consulta_documentos.sql", "consulta_permisos.sql"):
                    conn.execute((root / archivo).read_text(encoding="utf-8"))
                conn.execute("INSERT INTO expedientes VALUES ('EXP-017', 'ALU-DEMO-017', 'previo')")
                conn.execute("PRAGMA user_version = 4")
        finally:
            conn.close()

        app = create_app({"TESTING": True, "DATABASE": ruta_db})
        with app.app_context():
            db = get_db()
            self.assertEqual(db.execute("PRAGMA user_version").fetchone()[0], len(MIGRATIONS))
            self.assertEqual(db.execute("SELECT id FROM expedientes").fetchone()[0], "EXP-017")
            self.assertEqual(db.execute("SELECT count(*) FROM emision_actas").fetchone()[0], 0)

    def test_custodia_bloquea_si_falta_traspaso_fisico_en_legalizacion(self):
        with self.app.app_context():
            titulo = self._completar_hasta_en_legalizacion("EXP-017")
            self._legalizar_completo(titulo["id"])
            # S23: simular extravío / ausencia de registro de traspaso físico de Rectorado.
            with get_db():
                get_db().execute(
                    "DELETE FROM emision_traspasos WHERE titulo_id = ? AND etapa = 'rectorado'",
                    (titulo["id"],),
                )
            with self.assertRaises(emision.ConflictoEstado):
                emision.confirmar_custodia_y_avisar(
                    actor=self.actores["ventanilla"], titulo_id=titulo["id"]
                )

    def test_rotacion_de_clave_conserva_validez_del_titulo_anterior_en_qr(self):
        with self.app.app_context():
            t17 = self._completar_hasta_en_legalizacion("EXP-017")
            emitido17 = self._legalizar_completo(t17["id"])

            # S34 / README Sec. 7: rotar la clave de Rectorado (rector-1 -> rector-2).
            obtener_proveedor().crear_clave_demo("rector-2")
            self.actores["rector"] = emision.Actor("rector-01", "rectorado", "rector-2")
            self.app.extensions["emision.claves_por_firmante"]["rector-01"] = {"rector-1", "rector-2"}

            t18 = self._completar_hasta_en_legalizacion("EXP-018")
            emitido18 = self._legalizar_completo(t18["id"])

            self.assertTrue(emision.verificar_integridad_titulo(t17["id"]))
            self.assertTrue(emision.verificar_integridad_titulo(t18["id"]))
            self.assertTrue(consulta.consultar_estado(emitido17["codigo_qr"]).valido)
            self.assertTrue(consulta.consultar_estado(emitido18["codigo_qr"]).valido)

    def test_devolucion_de_lote_y_contrato_expedientes_sin_constancia(self):
        with self.app.app_context():
            # Devolución de lote con motivo (README 2.1).
            _, res = self._completar_acta_y_resolucion("EXP-017")
            lote = emision.preparar_lote(actor=self.actores["tec_ureg"], resolucion_ids=[res["id"]])
            devuelto = emision.autorizar_lote(
                actor=self.actores["dir_ureg"],
                lote_id=lote["id"],
                aprobar=False,
                motivo="Falta validar código de carrera",
            )
            self.assertEqual(devuelto["estado"], "devuelto")
            self.assertEqual(devuelto["motivo_estado"], "Falta validar código de carrera")
            with self.assertRaises(emision.ConflictoEstado):
                emision.cargar_y_conciliar_sniese(
                    actor=self.actores["op_sniese"],
                    lote_id=lote["id"],
                    respuesta_sniese={"aceptado": True, "registros": []},
                )

            # Contrato PR #3 de Doménica: caducar_constancia recibe (expediente_id, version, titulo_ref),
            # rechaza si la versión cambió (False) y permite emitir si nunca hubo constancia (True).
            llamadas = []

            def caducar_como_expedientes(expediente_id, version, titulo_ref):
                llamadas.append((expediente_id, version, titulo_ref))
                return version == 1

            self.app.extensions["emision.caducar_constancia"] = caducar_como_expedientes
            t18 = self._completar_hasta_en_legalizacion("EXP-018")
            emitido = self._legalizar_completo(t18["id"])
            self.assertEqual(emitido["estado"], "emitido")
            self.assertEqual(llamadas, [("EXP-018", 1, "1027-2026-EXP-018")])

    def test_campos_libres_escapan_xss_y_bitacora_sin_datos_sensibles(self):
        # S11 y S35 (MED-08): texto con etiquetas script/comillas se escapa y no entra a auditoría.
        self.app.extensions["consulta.totp"] = TotpPrueba("654321")
        payload_xss = "<script>alert('xss')</script>' OR '1'='1"
        with self.app.app_context():
            titulo = self._completar_hasta_en_legalizacion("EXP-017")
            self._legalizar_completo(titulo["id"])
            emision.confirmar_custodia_y_avisar(
                actor=self.actores["ventanilla"], titulo_id=titulo["id"], observacion=payload_xss
            )
            emision.registrar_autorizacion_delegado(
                actor=self.actores["alu17"],
                titulo_id=titulo["id"],
                delegado_ref="DELEGADO-XSS-01",
                delegado_nombre=payload_xss,
                codigo_totp="654321",
            )
            filas_auditoria = get_db().execute(
                "SELECT actor_ref, accion, expediente_id, resultado FROM auditoria"
            ).fetchall()
            texto_auditoria = " ".join(str(tuple(f)) for f in filas_auditoria)
            self.assertNotIn("654321", texto_auditoria)
            self.assertNotIn("<script>", texto_auditoria)
            self.assertNotIn("Ana María", texto_auditoria)

        self.app.extensions["emision.actor_actual"] = lambda: self.actores["alu17"]
        html = self.app.test_client().get("/emision/retiro").get_data(as_text=True)
        self.assertNotIn("<script>alert(", html)
        self.assertIn("&lt;script&gt;", html)

    def test_totp_invalido_conserva_conteo_de_fallos_y_auditoria_sin_rollback(self):
        self.app.config["EMISION_EXIGIR_TOTP_DELEGADO"] = True
        # Corrección reportada por acceso (S03): un TOTP inválido debe confirmar la transacción
        # antes de lanzar AccesoDenegado para conservar fallos acumulados y la bitácora.
        with self.app.app_context():
            with get_db():
                get_db().execute(
                    "CREATE TABLE prueba_fallos_totp (titular_ref TEXT PRIMARY KEY, fallos INTEGER NOT NULL)"
                )
            titulo = self._completar_hasta_en_legalizacion("EXP-017")
            self._legalizar_completo(titulo["id"])
            emision.confirmar_custodia_y_avisar(actor=self.actores["ventanilla"], titulo_id=titulo["id"])

            def validar_con_conteo_bd(titular_ref, codigo):
                if codigo == "654321":
                    return True
                get_db().execute(
                    """
                    INSERT INTO prueba_fallos_totp (titular_ref, fallos) VALUES (?, 1)
                    ON CONFLICT(titular_ref) DO UPDATE SET fallos = fallos + 1
                    """,
                    (titular_ref,),
                )
                return False

            self.app.extensions["consulta.totp"] = validar_con_conteo_bd
            for intento in ("000001", "000002"):
                with self.assertRaises(emision.AccesoDenegado):
                    emision.registrar_autorizacion_delegado(
                        actor=self.actores["alu17"],
                        titulo_id=titulo["id"],
                        delegado_ref="DELEGADO-DEMO-01",
                        delegado_nombre="Carlos Pérez",
                        codigo_totp=intento,
                    )

            fallos = get_db().execute(
                "SELECT fallos FROM prueba_fallos_totp WHERE titular_ref = 'ALU-DEMO-017'"
            ).fetchone()[0]
            denegados = get_db().execute(
                """
                SELECT count(*) FROM auditoria
                WHERE actor_ref = 'ALU-DEMO-017' AND accion = 'emision.retiro_delegar'
                  AND resultado = 'denegado' AND expediente_id = 'EXP-017'
                """
            ).fetchone()[0]
            self.assertEqual(fallos, 2)
            self.assertEqual(denegados, 2)
            self.assertEqual(
                get_db().execute("SELECT count(*) FROM emision_autorizaciones_retiro").fetchone()[0], 0
            )

    def test_panel_emision_filtra_expedientes_lotes_y_alertas_segun_asignacion(self):
        # Corrección reportada por acceso (S05): personal asignado solo a EXP-017 no ve EXP-018.
        with self.app.app_context():
            t17 = self._completar_hasta_en_legalizacion("EXP-017")
            t18 = self._completar_hasta_en_legalizacion("EXP-018")
            self._legalizar_completo(t17["id"])
            self._legalizar_completo(t18["id"])
            emision.confirmar_custodia_y_avisar(actor=self.actores["ventanilla"], titulo_id=t18["id"])
            with self.assertRaises(emision.AccesoDenegado):
                emision.registrar_entrega(
                    actor=self.actores["ventanilla"],
                    titulo_id=t18["id"],
                    modalidad="personal",
                    receptor_ref="ALU-INCORRECTO",
                )

        def solo_exp_017(actor, accion, expediente_id=None):
            return actor.tiene_rol(emision.PERMISOS_POR_ACCION.get(accion, ())) and (
                expediente_id is None or expediente_id == "EXP-017"
            )

        self.app.extensions["emision.autorizar"] = solo_exp_017
        self.app.extensions["emision.actor_actual"] = lambda: self.actores["sec_acad"]

        resp = self.app.test_client().get("/emision")
        self.assertEqual(resp.status_code, 200)
        html = resp.get_data(as_text=True)
        self.assertIn("EXP-017", html)
        self.assertNotIn("EXP-018", html)
        self.assertNotIn("ALU-DEMO-018", html)


if __name__ == "__main__":
    unittest.main()
