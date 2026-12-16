import base64
import os
import re
import tempfile
import threading
import unittest
from pathlib import Path

from cryptography.hazmat.primitives.hashes import SHA1
from cryptography.hazmat.primitives.twofactor.totp import TOTP
from flask import g

from app import create_app
from app.db import get_db
from app.services import acceso, consulta, consulta_demo


class Reloj:
    ahora = 1_800_000_000

    def __call__(self):
        return self.ahora


class AccesoTests(unittest.TestCase):
    def setUp(self):
        workspace = tempfile.TemporaryDirectory()
        self.addCleanup(workspace.cleanup)
        self.carpeta = Path(workspace.name)
        self.reloj = Reloj()
        self.app = self.crear_app()
        self.correr("cargar-demo")
        salida = self.correr("acceso-demo")
        self.claves = dict(re.findall(r"^  (\S+)\s+(\S+)", salida, re.M))

    def crear_app(self):
        app = create_app({
            "TESTING": True, "DATABASE": self.carpeta / "prueba.sqlite3",
            "CONSULTA_RELOJ": self.reloj, "CONSULTA_DEMO": True,
            "CONSULTA_LIMITE_TOTP": 1000, "ACCESO_LIMITE_ORIGEN": 1000,
        })

        @app.get("/prueba/<expediente_id>")
        @acceso.requiere("graduado", "director_carrera")
        def expediente(expediente_id):
            return expediente_id

        @app.get("/prueba-rol")
        @acceso.requiere("rectorado")
        def solo_rector():
            return "ok"
        return app

    def correr(self, *args):
        resultado = self.app.test_cli_runner().invoke(args=args)
        self.assertEqual(resultado.exit_code, 0, resultado.output)
        return resultado.output

    def sql(self, consulta_sql, *valores):
        with self.app.app_context():
            connection = get_db()
            with connection:
                return connection.execute(consulta_sql, valores).fetchall()

    def enviar(self, cliente, ruta, origen="/acceso/entrar", **datos):
        """Enviar un formulario con el CSRF vigente en la sesión del cliente."""
        with cliente.session_transaction() as sesion:
            csrf = sesion.get("consulta_csrf")
        if csrf is None:
            cliente.get(origen)
            with cliente.session_transaction() as sesion:
                csrf = sesion["consulta_csrf"]
        return cliente.post(ruta, data={"csrf": csrf, **datos})

    def entrar(self, usuario, clave=None, cliente=None):
        cliente = cliente or self.app.test_client()
        respuesta = self.enviar(cliente, "/acceso/entrar", usuario=usuario,
                                clave=clave or self.claves[usuario])
        return cliente, respuesta

    def codigo(self, secreto, desfase=0):
        totp = TOTP(base64.b32decode(secreto), 6, SHA1(), 30)
        return totp.generate(self.reloj.ahora + desfase).decode()

    def vincular(self, cliente):
        html = cliente.get("/acceso/authenticator").get_data(as_text=True)
        secreto = re.search(r"<code>([A-Z2-7]{32})</code>", html).group(1)
        respuesta = self.enviar(cliente, "/acceso/authenticator", codigo=self.codigo(secreto))
        self.assertEqual(respuesta.status_code, 200)
        return secreto, re.findall(r"<code>([0-9a-f]{16})</code>", respuesta.get_data(as_text=True))

    # --- Contraseña y sesión -----------------------------------------------------------

    def test_claves_con_argon2id_y_cuentas_repetibles(self):
        filas = self.sql("SELECT usuario, rol, clave_phc FROM usuarios")
        graduados = {f["usuario"] for f in filas if f["rol"] == "graduado"}
        personal = {f["usuario"] for f in filas if f["rol"] != "graduado"}
        self.assertEqual(graduados, {"ana.quishpe", "luis.andrade"})
        self.assertEqual(len(personal), 9)
        self.assertTrue({"registro-demo", "dir-ureg-01"} <= personal)
        self.assertTrue({"op-sniese-01", "ventanilla-01"}.isdisjoint(personal))
        self.assertTrue(all(f["clave_phc"].startswith("$argon2id$") for f in filas))
        self.assertEqual(len({f["clave_phc"] for f in filas}), len(filas))
        self.assertIn("ya existen", self.correr("acceso-demo"))

    def test_error_generico_para_cuenta_inexistente_y_clave_incorrecta(self):
        _, inexistente = self.entrar("nadie", "x")
        _, incorrecta = self.entrar("ana.quishpe", "x")
        sin_csrf = [re.sub(r'value="[^"]+"', "", r.get_data(as_text=True))
                    for r in (inexistente, incorrecta)]
        self.assertEqual(inexistente.status_code, 401)
        self.assertEqual(*sin_csrf)

    def test_entrada_exige_csrf(self):
        respuesta = self.app.test_client().post("/acceso/entrar", data={
            "usuario": "ana.quishpe", "clave": self.claves["ana.quishpe"]})
        self.assertEqual(respuesta.status_code, 400)

    def test_bloqueo_temporal_tras_cinco_fallos(self):
        for _ in range(5):
            self.entrar("ana.quishpe", "incorrecta")
        self.assertEqual(self.entrar("ana.quishpe")[1].status_code, 401)
        self.assertEqual(self.entrar("luis.andrade")[1].status_code, 302)
        self.reloj.ahora += acceso.BLOQUEO_SEGUNDOS
        self.assertEqual(self.entrar("ana.quishpe")[1].status_code, 302)

    def test_limite_por_origen(self):
        self.app.extensions["acceso.limite_origen"] = consulta.LimiteIntentos(2, 300)
        estados = [self.entrar("nadie", "x")[1].status_code for _ in range(3)]
        self.assertEqual(estados, [401, 401, 429])

    def test_salir_invalida_una_copia_de_la_cookie(self):
        cliente, respuesta = self.entrar("ana.quishpe")
        self.assertIn("HttpOnly", respuesta.headers["Set-Cookie"])
        self.assertIn("SameSite=Lax", respuesta.headers["Set-Cookie"])
        with cliente.session_transaction() as sesion:
            token = sesion["acceso_token"]
        robada = self.app.test_client()
        with robada.session_transaction() as sesion:
            sesion["acceso_token"] = token
        self.assertEqual(robada.get("/acceso/cuenta").status_code, 200)
        self.enviar(cliente, "/acceso/salir", origen="/acceso/cuenta")
        self.assertEqual(robada.get("/acceso/cuenta").status_code, 401)
        self.assertNotIn(token, [f[0] for f in self.sql("SELECT token_sha256 FROM sesiones")])

    def test_sesion_caduca_por_inactividad_y_duracion(self):
        cliente, _ = self.entrar("ana.quishpe")
        self.reloj.ahora += acceso.INACTIVIDAD_GRADUADO - 1
        self.assertEqual(cliente.get("/acceso/cuenta").status_code, 200)
        self.reloj.ahora += acceso.INACTIVIDAD_GRADUADO
        self.assertEqual(cliente.get("/acceso/cuenta").status_code, 401)

        cliente, _ = self.entrar("ana.quishpe")
        for _ in range(acceso.DURACION_MAXIMA // 1200):
            self.reloj.ahora += 1200
            estado = cliente.get("/acceso/cuenta").status_code
        self.assertEqual(estado, 401)

    def test_cuenta_desactivada_pierde_la_sesion(self):
        cliente, _ = self.entrar("ana.quishpe")
        self.sql("UPDATE usuarios SET activo = 0 WHERE usuario = 'ana.quishpe'")
        self.assertEqual(cliente.get("/acceso/cuenta").status_code, 401)
        self.assertEqual(self.entrar("ana.quishpe")[1].status_code, 401)

    # --- Permisos ----------------------------------------------------------------------

    def test_titular_no_accede_a_expediente_ajeno(self):
        cliente, _ = self.entrar("ana.quishpe")
        self.assertEqual(cliente.get("/prueba/EXP-017").status_code, 200)
        ajeno, inexistente = cliente.get("/prueba/EXP-018"), cliente.get("/prueba/EXP-999")
        self.assertEqual((ajeno.status_code, inexistente.status_code), (403, 403))
        self.assertEqual(ajeno.data, inexistente.data)
        self.assertEqual(cliente.get("/prueba-rol").status_code, 403)
        self.assertEqual(self.app.test_client().get("/prueba/EXP-017").status_code, 401)
        denegados = self.sql("SELECT expediente_id FROM auditoria WHERE accion = 'acceso.autorizar'")
        self.assertEqual([f[0] for f in denegados], ["EXP-018", None, None])

    def test_personal_necesita_segundo_factor_y_asignacion_vigente(self):
        cliente, _ = self.entrar("carrera-demo")
        self.assertEqual(cliente.get("/prueba/EXP-017").status_code, 401)
        self.assertTrue(cliente.get("/acceso/cuenta").location.endswith("/acceso/authenticator"))
        self.vincular(cliente)
        self.assertEqual(cliente.get("/prueba/EXP-017").status_code, 200)
        self.assertEqual(cliente.get("/prueba/EXP-018").status_code, 403)
        self.assertEqual(cliente.get("/consulta/mis-documentos").status_code, 401)
        self.sql("UPDATE asignaciones SET vence_epoch = ?", self.reloj.ahora)
        self.assertEqual(cliente.get("/prueba/EXP-017").status_code, 403)

    def test_rol_mal_escrito_falla_al_definir_la_ruta(self):
        for roles in ((), ("rectro",)):
            with self.assertRaises(ValueError):
                acceso.requiere(*roles)

    # --- TOTP --------------------------------------------------------------------------

    def test_vector_oficial_rfc6238(self):
        # Apéndice B: T = 59 s, SHA-1, últimos seis dígitos.
        self.assertEqual(acceso._totp(b"12345678901234567890").generate(59), b"287082")

    def test_segundo_factor_rechaza_repeticion_incluso_tras_reiniciar(self):
        cliente, _ = self.entrar("carrera-demo")
        secreto, _ = self.vincular(cliente)
        usado = self.codigo(secreto)
        self.app = self.crear_app()
        otro, _ = self.entrar("carrera-demo")
        self.assertEqual(self.enviar(otro, "/acceso/segundo-factor",
                                     origen="/acceso/segundo-factor", codigo=usado).status_code, 403)
        self.assertEqual(otro.get("/prueba/EXP-017").status_code, 401)
        self.reloj.ahora += 30
        self.assertEqual(self.enviar(otro, "/acceso/segundo-factor",
                                     codigo=self.codigo(secreto)).status_code, 302)
        self.assertEqual(otro.get("/prueba/EXP-017").status_code, 200)

    def test_acepta_solo_un_intervalo_de_desfase(self):
        secreto, _ = self.vincular(self.entrar("ana.quishpe")[0])
        self.reloj.ahora += 300
        with self.app.app_context():
            for desfase, esperado in ((-60, False), (60, False), (-30, True), (30, True), (0, False)):
                with get_db():
                    self.assertIs(acceso.validar_totp(
                        "ALU-DEMO-017", self.codigo(secreto, desfase)), esperado, desfase)

    def test_bloqueo_por_codigos_incorrectos(self):
        secreto, _ = self.vincular(self.entrar("ana.quishpe")[0])
        self.reloj.ahora += 300
        with self.app.app_context():
            for _ in range(5):
                with get_db():
                    self.assertFalse(acceso.validar_totp("ALU-DEMO-017", "abcdef"))
            with get_db():
                self.assertFalse(acceso.validar_totp("ALU-DEMO-017", self.codigo(secreto)))

    def test_dos_usos_simultaneos_solo_uno_tiene_exito(self):
        secreto, _ = self.vincular(self.entrar("ana.quishpe")[0])
        self.reloj.ahora += 30
        codigo, barrera, resultados = self.codigo(secreto), threading.Barrier(2), []

        def intentar():
            with self.app.app_context():
                connection = get_db()
                barrera.wait()
                with connection:
                    resultados.append(acceso.validar_totp("ALU-DEMO-017", codigo))

        hilos = [threading.Thread(target=intentar) for _ in range(2)]
        for hilo in hilos:
            hilo.start()
        for hilo in hilos:
            hilo.join()
        self.assertEqual(sorted(resultados), [False, True])

    def test_semillas_distintas_cifradas_y_fuera_de_la_base(self):
        ana, codigos = self.vincular(self.entrar("ana.quishpe")[0])
        luis, _ = self.vincular(self.entrar("luis.andrade")[0])
        self.assertNotEqual(ana, luis)
        with self.app.app_context():
            volcado = "\n".join(get_db().iterdump())
            with get_db():
                self.assertFalse(acceso.validar_totp("ALU-DEMO-018", self.codigo(ana, 30)))
        for secreto in (ana, luis, *codigos, *self.claves.values()):
            self.assertNotIn(secreto, volcado)
        if os.name == "posix":
            self.assertEqual((self.carpeta / "acceso.key").stat().st_mode & 0o077, 0)

    def test_alta_abandonada_no_se_activa_y_un_error_conserva_el_qr(self):
        cliente, _ = self.entrar("ana.quishpe")
        leer = lambda html: re.search(r"<code>([A-Z2-7]{32})</code>", html).group(1)
        vieja = leer(cliente.get("/acceso/authenticator").get_data(as_text=True))
        nueva = leer(cliente.get("/acceso/authenticator").get_data(as_text=True))
        self.assertNotEqual(vieja, nueva)
        fallo = self.enviar(cliente, "/acceso/authenticator", codigo=self.codigo(vieja))
        self.assertEqual(fallo.status_code, 403)
        self.assertEqual(leer(fallo.get_data(as_text=True)), nueva)
        self.assertEqual(self.enviar(cliente, "/acceso/authenticator",
                                     codigo=self.codigo(nueva)).status_code, 200)

    def test_recuperacion_de_un_solo_uso_desvincula_el_telefono(self):
        cliente, _ = self.entrar("carrera-demo")
        secreto, codigos = self.vincular(cliente)
        self.assertEqual(len(codigos), acceso.CODIGOS_RECUPERACION)
        otro, _ = self.entrar("carrera-demo")
        self.assertEqual(self.enviar(otro, "/acceso/recuperar", origen="/acceso/recuperar",
                                     codigo="0" * 16).status_code, 403)
        self.assertEqual(self.enviar(otro, "/acceso/recuperar", codigo=codigos[0]).status_code, 302)
        # La sesión anterior se cierra y la nueva sigue sin permisos hasta vincular otro teléfono.
        self.assertEqual(cliente.get("/acceso/cuenta").status_code, 401)
        self.assertEqual(otro.get("/prueba/EXP-017").status_code, 401)
        nuevo, nuevos = self.vincular(otro)
        self.assertNotEqual(nuevo, secreto)
        self.assertNotIn(codigos[1], nuevos)
        self.assertEqual(self.enviar(otro, "/acceso/recuperar", origen="/acceso/recuperar",
                                     codigo=codigos[1]).status_code, 403)

    def test_restablecer_cierra_sesiones_y_quita_el_factor(self):
        cliente, _ = self.entrar("carrera-demo")
        self.vincular(cliente)
        clave = self.correr("acceso-restablecer", "carrera-demo").split()[-1]
        self.assertEqual(cliente.get("/acceso/cuenta").status_code, 401)
        self.assertEqual(self.entrar("carrera-demo")[1].status_code, 401)
        self.assertEqual(self.entrar("carrera-demo", clave)[1].status_code, 302)

    # --- Contratos de expedientes y emisión --------------------------------------------

    def test_actor_de_la_sesion_para_los_otros_modulos(self):
        with self.app.test_request_context():
            for nivel, esperado in (("parcial", False), ("completa", True)):
                with get_db():
                    token = acceso._crear_sesion("carrera-demo", nivel)
                g.acceso_sesion = acceso.cargar_sesion(token)
                actor = self.app.extensions["expedientes.actor"]()
                self.assertEqual(actor is not None, esperado)
            self.assertIs(self.app.extensions["emision.actor_actual"], acceso.actor_actual)
            self.assertEqual((actor.ref, actor.actor_ref, actor.rol, actor.clave_id),
                             ("carrera-demo", "carrera-demo", "director_carrera", "carrera-demo-1"))
            self.assertEqual(actor.roles, {"carrera"})
            permitir = self.app.extensions["expedientes.autorizar"]
            self.assertTrue(permitir(actor, "expediente.ver", "EXP-017"))
            self.assertFalse(permitir(actor, "expediente.ver", "EXP-018"))

    # --- Integración con la consulta de Danny ------------------------------------------

    def test_titular_comparte_con_su_totp_una_sola_vez(self):
        self.correr("consulta-demo")
        self.app.extensions["consulta.proveedores"] = {
            tipo: consulta_demo._proveedor(tipo) for tipo in consulta.TIPOS}
        cliente, _ = self.entrar("ana.quishpe")
        secreto, _ = self.vincular(cliente)
        self.reloj.ahora += 30
        html = cliente.get("/consulta/mis-documentos").get_data(as_text=True)
        self.assertIn("UREG-CT-2026-0017", html)
        self.assertNotIn("UREG-CT-2026-0018", html)
        ruta = re.search(r'href="(/consulta/documentos/[^"]+/compartir)"', html).group(1)
        codigo = self.codigo(secreto)
        primera = self.enviar(cliente, ruta, origen=ruta, totp=codigo)
        self.assertEqual(primera.status_code, 200)
        self.assertIn("/cotejo#", primera.get_data(as_text=True))
        self.assertEqual(self.enviar(cliente, ruta, totp=codigo).status_code, 403)


if __name__ == "__main__":
    unittest.main()
