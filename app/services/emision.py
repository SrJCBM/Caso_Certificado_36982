"""Emisión, registro SNIESE simulado, conciliación, legalización y retiro en matriz.

Contratos con otros módulos registrados en ``app.extensions``:

``emision.actor_actual``
    ``callable() -> Actor | None`` provisto por el módulo de acceso (David).
    Devuelve la identidad, rol y ``clave_id`` desde la sesión del servidor.
``emision.autorizar``
    ``callable(actor, accion, expediente_id=None) -> bool`` provisto por acceso.
    Si no está registrado, aplica la matriz de permisos por rol del README 3.2.
``emision.expediente_aprobado``
    ``callable(expediente_id) -> ExpedienteAprobado | None`` provisto por expedientes
    (Doménica). Entrega la versión aprobada y firmada vigente.
``emision.caducar_constancia``
    ``callable(expediente_id, version, titulo_ref) -> bool`` provisto por expedientes
    (Doménica). Debe ejecutarse con ``get_db()`` sin confirmar la transacción para que
    la emisión del título y la caducidad de la constancia ocurran de forma atómica.
``emision.claves_por_firmante``
    Diccionario opcional ``actor_ref -> set[clave_id]`` (o callable ``(actor_ref, rol, clave_id) -> bool``)
    para validar que la clave pertenece al firmante esperado.

Este módulo provee a consulta (Danny) el proveedor ``consulta.proveedores["titulo"]``
y registra el código opaco del título mediante ``consulta.registrar_documento``.
"""

from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
import hashlib
import json
import re
import sqlite3

from flask import current_app

from ..db import get_db
from . import consulta
from .auditoria import registrar_evento
from .crypto_provider import obtener_proveedor, serializar_documento


EMISOR_INSTITUCIONAL = "Universidad de las Fuerzas Armadas ESPE · simulador del prototipo"

ROLES_ACTA = ("director_carrera", "secretario_academico", "director_registro")
ETAPAS_LEGALIZACION = ("registro", "secretaria_general", "vicerrectorado", "rectorado")
ETAPAS_TRASPASO = (
    "registro",
    "secretaria_general",
    "vicerrectorado",
    "rectorado",
    "custodia_matriz",
)

ROL_POR_ETAPA_LEGALIZACION = {
    "registro": "director_registro",
    "secretaria_general": "secretaria_general",
    "vicerrectorado": "vicerrectorado",
    "rectorado": "rectorado",
}

ESTADOS_TITULO_A_PUBLICO = {
    "en_tramite": "en_tramite",
    "en_legalizacion": "en_tramite",
    "emitido": "emitido",
    "disponible_matriz": "emitido",
    "entregado": "emitido",
    "anulado": "anulado",
}

PERMISOS_POR_ACCION = {
    "acta.elaborar": frozenset({"secretario_academico"}),
    "acta.suscribir": frozenset(ROLES_ACTA),
    "version.invalidar": frozenset({"director_carrera", "secretario_academico", "tecnico_registro"}),
    "resolucion.autorizar": frozenset({"director_departamento"}),
    "lote.preparar": frozenset({"tecnico_registro"}),
    "lote.autorizar": frozenset({"director_registro"}),
    "lote.cargar_sniese": frozenset({"tecnico_registro", "operador_sniese"}),
    "titulo.legalizar": frozenset(ROL_POR_ETAPA_LEGALIZACION.values()),
    "titulo.traspaso": frozenset(
        {"tecnico_registro", "operador_entrega", *ROL_POR_ETAPA_LEGALIZACION.values()}
    ),
    "titulo.custodia": frozenset({"tecnico_registro", "operador_entrega"}),
    "retiro.delegar": frozenset({"graduado"}),
    "retiro.revocar": frozenset({"graduado", "tecnico_registro", "operador_entrega"}),
    "retiro.entregar": frozenset({"tecnico_registro", "operador_entrega"}),
    "panel.personal": frozenset(
        {
            "director_carrera",
            "secretario_academico",
            "director_registro",
            "director_departamento",
            "tecnico_registro",
            "operador_sniese",
            "operador_entrega",
            "secretaria_general",
            "vicerrectorado",
            "rectorado",
        }
    ),
}

_REF_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}")
_DIAS_PLAZO_CES = 45
_DIAS_LABORABLES_ESPE = 45


@dataclass(frozen=True)
class Actor:
    """Identidad autenticada en servidor."""

    actor_ref: str
    rol: str
    clave_id: str | None = None
    roles: frozenset[str] = frozenset()

    def tiene_rol(self, roles_permitidos):
        todos = self.roles | {self.rol}
        return bool(todos & set(roles_permitidos))


@dataclass(frozen=True)
class ExpedienteAprobado:
    """Resumen inmutable de la versión aprobada del expediente."""

    expediente_id: str
    version: int
    titular_ref: str
    nombre_titular: str
    programa: str
    expediente_sha256: str
    fecha_expediente_completo: str
    firma_valida: bool = True


@dataclass(frozen=True)
class ResultadoConciliacion:
    lote_id: int
    estado_lote: str
    conciliados: int
    rechazados: int
    discrepancias: int
    alertas: tuple[str, ...]


class ErrorEmision(Exception):
    """Error controlado del módulo de emisión y retiro."""


class AccesoDenegado(ErrorEmision):
    """Acción fuera del rol, recurso o separación de funciones."""


class ConflictoEstado(ErrorEmision):
    """Transición inválida, versión obsoleta o estado incompleto."""


class IntegridadInvalida(ErrorEmision):
    """Firma, huella o evidencia de integridad comprometida."""


# --- Reloj, validaciones y utilidades internas ----------------------------------------


def _ahora_dt():
    reloj = current_app.config.get("EMISION_RELOJ") or current_app.config.get("CONSULTA_RELOJ")
    if reloj is not None:
        return datetime.fromtimestamp(int(reloj()), tz=timezone.utc)
    return datetime.now(timezone.utc)


def _ahora_iso():
    return _ahora_dt().strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def _validar_ref(valor, nombre):
    if not isinstance(valor, str) or not _REF_RE.fullmatch(valor):
        raise ErrorEmision(f"{nombre} inválido.")
    return valor


def _validar_texto(valor, nombre, maximo=160):
    texto = " ".join((valor or "").split())
    if not 1 <= len(texto) <= maximo:
        raise ErrorEmision(f"{nombre} debe tener entre 1 y {maximo} caracteres.")
    return texto


def _sha256_texto(contenido):
    return hashlib.sha256(contenido.encode("utf-8")).hexdigest()


def _sumar_dias_laborables(inicio, dias):
    actual = inicio
    restantes = dias
    while restantes > 0:
        actual += timedelta(days=1)
        if actual.weekday() < 5:
            restantes -= 1
    return actual


def calcular_plazo_registro(fecha_acta_iso, fecha_expediente_iso, hoy=None):
    """Calcular días restantes usando ambas fechas (CES Art. 85 y ESPE) y la más exigente."""
    hoy_fecha = hoy or _ahora_dt().date()
    resultados = {}
    limites = []

    if fecha_acta_iso:
        inicio_acta = date.fromisoformat(fecha_acta_iso[:10])
        limite_ces = inicio_acta + timedelta(days=_DIAS_PLAZO_CES)
        resultados["fecha_limite_ces"] = limite_ces.isoformat()
        resultados["dias_restantes_ces"] = (limite_ces - hoy_fecha).days
        limites.append(limite_ces)
    else:
        resultados["fecha_limite_ces"] = None
        resultados["dias_restantes_ces"] = None

    if fecha_expediente_iso:
        inicio_exp = date.fromisoformat(fecha_expediente_iso[:10])
        limite_espe = _sumar_dias_laborables(inicio_exp, _DIAS_LABORABLES_ESPE)
        resultados["fecha_limite_espe"] = limite_espe.isoformat()
        resultados["dias_restantes_espe"] = (limite_espe - hoy_fecha).days
        limites.append(limite_espe)
    else:
        resultados["fecha_limite_espe"] = None
        resultados["dias_restantes_espe"] = None

    if limites:
        mas_exigente = min(limites)
        resultados["fecha_limite_exigente"] = mas_exigente.isoformat()
        resultados["dias_restantes"] = (mas_exigente - hoy_fecha).days
        resultados["vencido"] = resultados["dias_restantes"] < 0
    else:
        resultados["fecha_limite_exigente"] = None
        resultados["dias_restantes"] = None
        resultados["vencido"] = False
    return resultados


def actor_actual():
    proveedor = current_app.extensions.get("emision.actor_actual")
    if proveedor is not None:
        return proveedor()
    identidad = consulta.identidad_actual()
    if identidad:
        return Actor(actor_ref=identidad, rol="graduado")
    return None


def puede_ver_expediente(actor, expediente_id):
    """Comprobar sin auditar si el personal tiene asignado el expediente en el panel."""
    if actor is None or not actor.tiene_rol(PERMISOS_POR_ACCION["panel.personal"]):
        return False
    personalizado = current_app.extensions.get("emision.autorizar")
    if personalizado is not None:
        return bool(personalizado(actor, "panel.personal", expediente_id))
    return True


def _autorizar(actor, accion, expediente_id=None, roles_extra=None):
    if actor is None:
        raise AccesoDenegado("Se requiere una sesión autenticada.")
    _validar_ref(actor.actor_ref, "actor_ref")
    personalizado = current_app.extensions.get("emision.autorizar")
    if personalizado is not None:
        permitido = bool(personalizado(actor, accion, expediente_id)) and (
            roles_extra is None or actor.tiene_rol(roles_extra)
        )
    else:
        permitidos = PERMISOS_POR_ACCION.get(accion, frozenset())
        if roles_extra is not None:
            permitidos = set(permitidos) & set(roles_extra)
        permitido = actor.tiene_rol(permitidos)
    if not permitido:
        _auditar_independiente(actor.actor_ref, f"emision.{accion}", "denegado", expediente_id)
        raise AccesoDenegado("El rol actual no está autorizado para esta operación.")


def _auditar_independiente(actor_ref, accion, resultado, expediente_id=None):
    connection = get_db()
    with connection:
        registrar_evento(
            actor_ref=actor_ref,
            accion=accion,
            resultado=resultado,
            expediente_id=expediente_id,
        )


def _registrar_alerta(connection, *, tipo, detalle, registrado_por, expediente_id=None, lote_id=None):
    connection.execute(
        """
        INSERT INTO emision_alertas (tipo, expediente_id, lote_id, detalle, registrado_por)
        VALUES (?, ?, ?, ?, ?)
        """,
        (tipo, expediente_id, lote_id, detalle[:300], registrado_por),
    )


def _validar_clave_firmante(actor, rol_esperado):
    if not actor.clave_id:
        raise AccesoDenegado("La cuenta autenticada no tiene una clave de firma asignada.")
    politica = current_app.extensions.get("emision.claves_por_firmante")
    if callable(politica):
        if not politica(actor.actor_ref, rol_esperado, actor.clave_id):
            raise AccesoDenegado("La clave de firma no corresponde al firmante esperado.")
    elif isinstance(politica, dict):
        permitidas = politica.get(actor.actor_ref)
        if permitidas is not None and actor.clave_id not in permitidas:
            raise AccesoDenegado("La clave de firma no pertenece al firmante autenticado.")
    return actor.clave_id


def _leer_expediente_aprobado(expediente_id):
    proveedor = current_app.extensions.get("emision.expediente_aprobado")
    if proveedor is None:
        raise ConflictoEstado("El proveedor de expedientes aprobados no está disponible.")
    exp = proveedor(expediente_id)
    if exp is None:
        raise ConflictoEstado("No existe un expediente aprobado para este trámite.")
    if not exp.firma_valida:
        raise IntegridadInvalida("La firma del expediente aprobado no es válida.")
    return exp


# --- Payloads canónicos y verificación criptográfica (S07) ----------------------------


def _payload_firma_acta(acta, *, etapa, firmante_ref, rol):
    return {
        "tipo": "acta_consolidada",
        "acta_id": acta["id"],
        "expediente_id": acta["expediente_id"],
        "version": acta["version"],
        "titular_ref": acta["titular_ref"],
        "nombre_titular": acta["nombre_titular"],
        "programa": acta["programa"],
        "expediente_sha256": acta["expediente_sha256"],
        "fecha_expediente_completo": acta["fecha_expediente_completo"],
        "etapa": etapa,
        "firmante_ref": firmante_ref,
        "rol": rol,
    }


def _payload_firma_resolucion(resolucion, acta, *, firmante_ref):
    return {
        "tipo": "resolucion_autorizacion",
        "codigo_resolucion": resolucion["codigo_resolucion"],
        "expediente_id": resolucion["expediente_id"],
        "version": resolucion["version"],
        "acta_id": resolucion["acta_id"],
        "expediente_sha256": acta["expediente_sha256"],
        "titular_ref": acta["titular_ref"],
        "programa": acta["programa"],
        "firmante_ref": firmante_ref,
        "rol": "director_departamento",
    }


def _payload_firma_lote(lote, *, firmante_ref):
    return {
        "tipo": "autorizacion_lote_sniese",
        "lote_id": lote["id"],
        "codigo_lote": lote["codigo_lote"],
        "preparado_por": lote["preparado_por"],
        "archivo_sha256": lote["archivo_sha256"],
        "firmante_ref": firmante_ref,
        "rol": "director_registro",
    }


def _payload_firma_legalizacion(titulo, resolucion, *, etapa, firmante_ref, rol):
    return {
        "tipo": "legalizacion_titulo",
        "titulo_id": titulo["id"],
        "documento_ref": titulo["documento_ref"],
        "expediente_id": titulo["expediente_id"],
        "version": titulo["version"],
        "codigo_resolucion": resolucion["codigo_resolucion"],
        "titular_ref": titulo["titular_ref"],
        "nombre_titular": titulo["nombre_titular"],
        "programa": titulo["programa"],
        "etapa": etapa,
        "firmante_ref": firmante_ref,
        "rol": rol,
    }


def _verificar_registro_firma(fila_firma, payload_esperado):
    try:
        evidencia = json.loads(fila_firma["evidencia_json"])
    except (ValueError, TypeError):
        return False
    if evidencia.get("clave_id") != fila_firma["clave_id"]:
        return False
    datos_esperados = serializar_documento(payload_esperado)
    if fila_firma["payload_json"].encode("utf-8") != datos_esperados:
        return False
    return obtener_proveedor().verificar(datos_esperados, evidencia)


def verificar_firmas_acta(acta_id):
    """Comprobar que las tres suscripciones del art. 43 existen y verifican contra la tabla."""
    connection = get_db()
    acta = connection.execute(
        "SELECT * FROM emision_actas WHERE id = ?", (acta_id,)
    ).fetchone()
    if acta is None or acta["estado"] != "emitida":
        return False
    firmas = connection.execute(
        """
        SELECT * FROM emision_firmas
        WHERE tipo_documento = 'acta' AND documento_id = ?
        """,
        (acta_id,),
    ).fetchall()
    por_etapa = {f["etapa"]: f for f in firmas}
    if set(por_etapa) != set(ROLES_ACTA):
        return False
    for etapa in ROLES_ACTA:
        fila = por_etapa[etapa]
        if fila["rol"] != etapa:
            return False
        esperado = _payload_firma_acta(
            acta, etapa=etapa, firmante_ref=fila["firmante_ref"], rol=fila["rol"]
        )
        if not _verificar_registro_firma(fila, esperado):
            return False
    return True


def verificar_firma_resolucion(resolucion_id):
    connection = get_db()
    resolucion = connection.execute(
        "SELECT * FROM emision_resoluciones WHERE id = ?", (resolucion_id,)
    ).fetchone()
    if resolucion is None or resolucion["estado"] != "vigente":
        return False
    if not verificar_firmas_acta(resolucion["acta_id"]):
        return False
    acta = connection.execute(
        "SELECT * FROM emision_actas WHERE id = ?", (resolucion["acta_id"],)
    ).fetchone()
    fila = connection.execute(
        """
        SELECT * FROM emision_firmas
        WHERE tipo_documento = 'resolucion' AND documento_id = ? AND etapa = 'director_departamento'
        """,
        (resolucion_id,),
    ).fetchone()
    if fila is None or fila["firmante_ref"] != resolucion["autorizado_por"]:
        return False
    esperado = _payload_firma_resolucion(resolucion, acta, firmante_ref=fila["firmante_ref"])
    return _verificar_registro_firma(fila, esperado)


def verificar_firma_lote(lote_id):
    connection = get_db()
    lote = connection.execute(
        "SELECT * FROM emision_lotes WHERE id = ?", (lote_id,)
    ).fetchone()
    if lote is None or not lote["autorizado_por"]:
        return False
    if _sha256_texto(lote["archivo_contenido"]) != lote["archivo_sha256"]:
        return False
    fila = connection.execute(
        """
        SELECT * FROM emision_firmas
        WHERE tipo_documento = 'lote' AND documento_id = ? AND etapa = 'autorizacion_lote'
        """,
        (lote_id,),
    ).fetchone()
    if fila is None or fila["firmante_ref"] != lote["autorizado_por"]:
        return False
    esperado = _payload_firma_lote(lote, firmante_ref=fila["firmante_ref"])
    return _verificar_registro_firma(fila, esperado)


def verificar_integridad_titulo(titulo_id):
    """Validar acta, resolución, conciliación y firmas de legalización del título."""
    connection = get_db()
    titulo = connection.execute(
        "SELECT * FROM emision_titulos WHERE id = ?", (titulo_id,)
    ).fetchone()
    if titulo is None:
        return False
    if not verificar_firma_resolucion(titulo["resolucion_id"]):
        return False
    item = connection.execute(
        "SELECT * FROM emision_lote_items WHERE id = ?", (titulo["lote_item_id"],)
    ).fetchone()
    if item is None or item["estado_conciliacion"] != "conciliado":
        return False
    resolucion = connection.execute(
        "SELECT * FROM emision_resoluciones WHERE id = ?", (titulo["resolucion_id"],)
    ).fetchone()
    acta = connection.execute(
        "SELECT * FROM emision_actas WHERE id = ?", (resolucion["acta_id"],)
    ).fetchone()
    if (
        titulo["expediente_id"] != acta["expediente_id"]
        or titulo["version"] != acta["version"]
        or titulo["titular_ref"] != acta["titular_ref"]
        or titulo["nombre_titular"] != acta["nombre_titular"]
        or titulo["programa"] != acta["programa"]
    ):
        return False

    firmas = connection.execute(
        """
        SELECT * FROM emision_firmas
        WHERE tipo_documento = 'titulo_legalizacion' AND documento_id = ?
        """,
        (titulo_id,),
    ).fetchall()
    por_etapa = {f["etapa"]: f for f in firmas}

    if titulo["estado"] in ("emitido", "disponible_matriz", "entregado"):
        if set(por_etapa) != set(ETAPAS_LEGALIZACION):
            return False

    for etapa, fila in por_etapa.items():
        if etapa not in ROL_POR_ETAPA_LEGALIZACION:
            return False
        if fila["rol"] != ROL_POR_ETAPA_LEGALIZACION[etapa]:
            return False
        esperado = _payload_firma_legalizacion(
            titulo, resolucion, etapa=etapa, firmante_ref=fila["firmante_ref"], rol=fila["rol"]
        )
        if not _verificar_registro_firma(fila, esperado):
            return False
    return True


# --- 1. Acta consolidada e invalidación de versiones ----------------------------------


def elaborar_acta(*, actor, expediente_id, version_esperada=None):
    """Crear el acta consolidada vinculada a la versión aprobada del expediente."""
    _autorizar(actor, "acta.elaborar", expediente_id)
    exp = _leer_expediente_aprobado(expediente_id)
    if version_esperada is not None and exp.version != version_esperada:
        _auditar_independiente(actor.actor_ref, "emision.acta_elaborar", "denegado", expediente_id)
        raise ConflictoEstado("La versión esperada no coincide con el expediente aprobado.")

    connection = get_db()
    with connection:
        connection.execute("BEGIN IMMEDIATE")
        existente = connection.execute(
            "SELECT * FROM emision_actas WHERE expediente_id = ? AND version = ?",
            (expediente_id, exp.version),
        ).fetchone()
        if existente is not None:
            return dict(existente)

        # Invalidar versiones anteriores no emitidas (se conserva historial y firmas).
        connection.execute(
            """
            UPDATE emision_actas SET estado = 'invalidada'
            WHERE expediente_id = ? AND version < ? AND estado <> 'invalidada'
            """,
            (expediente_id, exp.version),
        )
        connection.execute(
            """
            UPDATE emision_resoluciones SET estado = 'invalidada'
            WHERE expediente_id = ? AND version < ? AND estado = 'vigente'
            """,
            (expediente_id, exp.version),
        )
        cursor = connection.execute(
            """
            INSERT INTO emision_actas
                (expediente_id, version, titular_ref, nombre_titular, programa,
                 expediente_sha256, fecha_expediente_completo, elaborado_por)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                expediente_id,
                exp.version,
                exp.titular_ref,
                exp.nombre_titular,
                exp.programa,
                exp.expediente_sha256,
                exp.fecha_expediente_completo,
                actor.actor_ref,
            ),
        )
        registrar_evento(
            actor_ref=actor.actor_ref,
            accion="emision.acta_elaborar",
            resultado="exito",
            expediente_id=expediente_id,
        )
        acta = connection.execute(
            "SELECT * FROM emision_actas WHERE id = ?", (cursor.lastrowid,)
        ).fetchone()
    return dict(acta)


def suscribir_acta(*, actor, acta_id, version_esperada, rol_firma=None):
    """Registrar una de las tres suscripciones independientes del art. 43."""
    rol = rol_firma or actor.rol
    if rol not in ROLES_ACTA:
        _auditar_independiente(actor.actor_ref, "emision.acta_suscribir", "denegado")
        raise AccesoDenegado("El rol indicado no corresponde a los suscriptores del acta.")

    connection = get_db()
    acta = connection.execute(
        "SELECT * FROM emision_actas WHERE id = ?", (acta_id,)
    ).fetchone()
    if acta is None:
        raise ConflictoEstado("Acta consolidada no encontrada.")

    _autorizar(actor, "acta.suscribir", acta["expediente_id"], roles_extra={rol})
    clave_id = _validar_clave_firmante(actor, rol)

    exp = _leer_expediente_aprobado(acta["expediente_id"])
    if (
        acta["estado"] == "invalidada"
        or acta["version"] != version_esperada
        or exp.version != acta["version"]
        or exp.expediente_sha256 != acta["expediente_sha256"]
    ):
        _auditar_independiente(
            actor.actor_ref, "emision.acta_suscribir", "denegado", acta["expediente_id"]
        )
        raise ConflictoEstado("El acta no corresponde a la versión vigente del expediente.")

    payload = _payload_firma_acta(
        acta, etapa=rol, firmante_ref=actor.actor_ref, rol=rol
    )
    datos = serializar_documento(payload)
    evidencia = obtener_proveedor().firmar(datos, clave_id)

    duplicada = False
    with connection:
        connection.execute("BEGIN IMMEDIATE")
        ya_firmada = connection.execute(
            """
            SELECT id FROM emision_firmas
            WHERE tipo_documento = 'acta' AND documento_id = ? AND etapa = ?
            """,
            (acta_id, rol),
        ).fetchone()
        if ya_firmada is not None:
            registrar_evento(
                actor_ref=actor.actor_ref,
                accion="emision.acta_suscribir",
                resultado="denegado",
                expediente_id=acta["expediente_id"],
            )
            duplicada = True
        else:
            connection.execute(
                """
                INSERT INTO emision_firmas
                    (tipo_documento, documento_id, expediente_id, version, etapa,
                     firmante_ref, rol, clave_id, payload_json, evidencia_json)
                VALUES ('acta', ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    acta_id,
                    acta["expediente_id"],
                    acta["version"],
                    rol,
                    actor.actor_ref,
                    rol,
                    clave_id,
                    datos.decode("utf-8"),
                    json.dumps(evidencia, sort_keys=True),
                ),
            )

            etapas_presentes = {
                fila["etapa"]
                for fila in connection.execute(
                    "SELECT etapa FROM emision_firmas WHERE tipo_documento = 'acta' AND documento_id = ?",
                    (acta_id,),
                )
            }
            if etapas_presentes == set(ROLES_ACTA):
                connection.execute(
                    """
                    UPDATE emision_actas
                    SET estado = 'emitida', fecha_emision_utc = ?
                    WHERE id = ? AND estado = 'pendiente_firmas'
                    """,
                    (_ahora_iso(), acta_id),
                )
            registrar_evento(
                actor_ref=actor.actor_ref,
                accion="emision.acta_suscribir",
                resultado="exito",
                expediente_id=acta["expediente_id"],
            )
            actualizada = connection.execute(
                "SELECT * FROM emision_actas WHERE id = ?", (acta_id,)
            ).fetchone()
    if duplicada:
        raise ConflictoEstado("Esta suscripción ya fue registrada en el acta.")
    return dict(actualizada)


def invalidar_version(*, actor, expediente_id, version_anterior):
    """Invalidar aprobaciones de una versión sustituida sin borrar firmas ni historial."""
    _autorizar(actor, "version.invalidar", expediente_id)
    connection = get_db()
    with connection:
        connection.execute("BEGIN IMMEDIATE")
        connection.execute(
            """
            UPDATE emision_actas SET estado = 'invalidada'
            WHERE expediente_id = ? AND version <= ? AND estado <> 'invalidada'
            """,
            (expediente_id, version_anterior),
        )
        connection.execute(
            """
            UPDATE emision_resoluciones SET estado = 'invalidada'
            WHERE expediente_id = ? AND version <= ? AND estado = 'vigente'
            """,
            (expediente_id, version_anterior),
        )
        registrar_evento(
            actor_ref=actor.actor_ref,
            accion="emision.version_invalidar",
            resultado="exito",
            expediente_id=expediente_id,
        )


# --- 2. Resolución única de Departamento ----------------------------------------------


def autorizar_emision(*, actor, expediente_id, version_esperada):
    """Generar y firmar la resolución única de Departamento para una versión exacta."""
    _autorizar(actor, "resolucion.autorizar", expediente_id)
    clave_id = _validar_clave_firmante(actor, "director_departamento")

    connection = get_db()
    exp = _leer_expediente_aprobado(expediente_id)
    if exp.version != version_esperada:
        _auditar_independiente(actor.actor_ref, "emision.resolucion_autorizar", "denegado", expediente_id)
        raise ConflictoEstado("No se puede autorizar una versión distinta a la vigente.")

    acta = connection.execute(
        "SELECT * FROM emision_actas WHERE expediente_id = ? AND version = ?",
        (expediente_id, version_esperada),
    ).fetchone()
    if acta is None or acta["estado"] != "emitida":
        _auditar_independiente(actor.actor_ref, "emision.resolucion_autorizar", "denegado", expediente_id)
        raise ConflictoEstado("El acta consolidada debe contar con las tres firmas del art. 43.")

    if acta["elaborado_por"] == actor.actor_ref:
        _auditar_independiente(actor.actor_ref, "emision.resolucion_autorizar", "denegado", expediente_id)
        raise AccesoDenegado("Separación de funciones: quien elaboró el acta no puede emitir la resolución.")

    if not verificar_firmas_acta(acta["id"]):
        with connection:
            _registrar_alerta(
                connection,
                tipo="firma_invalida",
                expediente_id=expediente_id,
                detalle="Bloqueo de resolución: firma o contenido del acta alterado.",
                registrado_por=actor.actor_ref,
            )
            registrar_evento(
                actor_ref=actor.actor_ref,
                accion="emision.resolucion_autorizar",
                resultado="denegado",
                expediente_id=expediente_id,
            )
        raise IntegridadInvalida("Las firmas del acta consolidada no verifican; emisión bloqueada.")

    with connection:
        connection.execute("BEGIN IMMEDIATE")
        existente = connection.execute(
            "SELECT * FROM emision_resoluciones WHERE expediente_id = ? AND version = ?",
            (expediente_id, version_esperada),
        ).fetchone()
        if existente is not None:
            if existente["estado"] != "vigente" or not verificar_firma_resolucion(existente["id"]):
                raise IntegridadInvalida("La resolución existente no es válida.")
            registrar_evento(
                actor_ref=actor.actor_ref,
                accion="emision.resolucion_idempotente",
                resultado="exito",
                expediente_id=expediente_id,
            )
            return dict(existente)

        anio = _ahora_dt().year
        codigo = f"RES-ESPE-{anio}-{expediente_id}-V{version_esperada}"
        cursor = connection.execute(
            """
            INSERT INTO emision_resoluciones
                (codigo_resolucion, expediente_id, version, acta_id, autorizado_por)
            VALUES (?, ?, ?, ?, ?)
            """,
            (codigo, expediente_id, version_esperada, acta["id"], actor.actor_ref),
        )
        resolucion = connection.execute(
            "SELECT * FROM emision_resoluciones WHERE id = ?", (cursor.lastrowid,)
        ).fetchone()
        payload = _payload_firma_resolucion(resolucion, acta, firmante_ref=actor.actor_ref)
        datos = serializar_documento(payload)
        evidencia = obtener_proveedor().firmar(datos, clave_id)
        connection.execute(
            """
            INSERT INTO emision_firmas
                (tipo_documento, documento_id, expediente_id, version, etapa,
                 firmante_ref, rol, clave_id, payload_json, evidencia_json)
            VALUES ('resolucion', ?, ?, ?, 'director_departamento', ?, 'director_departamento', ?, ?, ?)
            """,
            (
                resolucion["id"],
                expediente_id,
                version_esperada,
                actor.actor_ref,
                clave_id,
                datos.decode("utf-8"),
                json.dumps(evidencia, sort_keys=True),
            ),
        )
        registrar_evento(
            actor_ref=actor.actor_ref,
            accion="emision.resolucion_autorizar",
            resultado="exito",
            expediente_id=expediente_id,
        )
    return dict(resolucion)


# --- 3. Lote SNIESE, autorización separada, carga y conciliación (S06, S13, S14, S15) -


def _construir_archivo_lote(filas):
    registros = [
        {
            "expediente_id": fila["expediente_id"],
            "version": fila["version"],
            "codigo_resolucion": fila["codigo_resolucion"],
            "titular_ref": fila["titular_ref"],
            "nombre_titular": fila["nombre_titular"],
            "programa": fila["programa"],
            "expediente_sha256": fila["expediente_sha256"],
        }
        for fila in sorted(filas, key=lambda item: (item["expediente_id"], item["version"]))
    ]
    return serializar_documento({"registros": registros}).decode("utf-8")


def preparar_lote(*, actor, resolucion_ids):
    """Preparar un lote de registro SNIESE con huella SHA-256 sin autorizarlo."""
    _autorizar(actor, "lote.preparar")
    if not resolucion_ids:
        raise ErrorEmision("Debe incluir al menos una resolución vigente en el lote.")

    connection = get_db()
    filas_validadas = []
    for resolucion_id in dict.fromkeys(resolucion_ids):
        fila = connection.execute(
            """
            SELECT r.id AS resolucion_id, r.codigo_resolucion, r.expediente_id, r.version,
                   r.estado AS resolucion_estado, a.titular_ref, a.nombre_titular,
                   a.programa, a.expediente_sha256
            FROM emision_resoluciones r
            JOIN emision_actas a ON a.id = r.acta_id
            WHERE r.id = ?
            """,
            (resolucion_id,),
        ).fetchone()
        if fila is None or fila["resolucion_estado"] != "vigente":
            raise ConflictoEstado("Solo se pueden incluir resoluciones vigentes en el lote.")
        _autorizar(actor, "lote.preparar", fila["expediente_id"])
        exp = _leer_expediente_aprobado(fila["expediente_id"])
        if exp.version != fila["version"] or exp.expediente_sha256 != fila["expediente_sha256"]:
            raise ConflictoEstado("La resolución pertenece a una versión sustituida del expediente.")
        if not verificar_firma_resolucion(resolucion_id):
            raise IntegridadInvalida("La firma de la resolución o del acta no verifica.")
        filas_validadas.append(fila)

    contenido = _construir_archivo_lote(filas_validadas)
    huella = _sha256_texto(contenido)

    with connection:
        connection.execute("BEGIN IMMEDIATE")
        siguiente = connection.execute("SELECT coalesce(max(id), 0) + 1 FROM emision_lotes").fetchone()[0]
        codigo_lote = f"LOTE-SNIESE-{_ahora_dt().year}-{siguiente:04d}"
        cursor = connection.execute(
            """
            INSERT INTO emision_lotes
                (codigo_lote, preparado_por, archivo_contenido, archivo_sha256)
            VALUES (?, ?, ?, ?)
            """,
            (codigo_lote, actor.actor_ref, contenido, huella),
        )
        lote_id = cursor.lastrowid
        for fila in filas_validadas:
            connection.execute(
                """
                INSERT INTO emision_lote_items (lote_id, expediente_id, version, resolucion_id)
                VALUES (?, ?, ?, ?)
                """,
                (lote_id, fila["expediente_id"], fila["version"], fila["resolucion_id"]),
            )
            registrar_evento(
                actor_ref=actor.actor_ref,
                accion="emision.lote_preparar",
                resultado="exito",
                expediente_id=fila["expediente_id"],
            )
        lote = connection.execute("SELECT * FROM emision_lotes WHERE id = ?", (lote_id,)).fetchone()
    return dict(lote)


def autorizar_lote(*, actor, lote_id, aprobar=True, motivo=None):
    """Autorizar o devolver un lote preparado. Exige separación de funciones con quien preparó."""
    _autorizar(actor, "lote.autorizar")
    connection = get_db()
    lote = connection.execute("SELECT * FROM emision_lotes WHERE id = ?", (lote_id,)).fetchone()
    if lote is None:
        raise ConflictoEstado("Lote no encontrado.")
    if lote["estado"] != "preparado":
        raise ConflictoEstado("El lote no está pendiente de autorización.")
    if lote["preparado_por"] == actor.actor_ref:
        _auditar_independiente(actor.actor_ref, "emision.lote_autorizar", "denegado")
        raise AccesoDenegado("Separación de funciones: quien preparó el lote no puede autorizarlo.")

    items_lote = connection.execute(
        "SELECT expediente_id, resolucion_id FROM emision_lote_items WHERE lote_id = ?", (lote_id,)
    ).fetchall()
    for item in items_lote:
        _autorizar(actor, "lote.autorizar", item["expediente_id"])

    if not aprobar:
        motivo_limpio = _validar_texto(motivo, "motivo de devolución", maximo=240)
        with connection:
            connection.execute("BEGIN IMMEDIATE")
            connection.execute(
                """
                UPDATE emision_lotes
                SET estado = 'devuelto', motivo_estado = ?
                WHERE id = ? AND estado = 'preparado'
                """,
                (motivo_limpio, lote_id),
            )
            registrar_evento(
                actor_ref=actor.actor_ref,
                accion="emision.lote_devolver",
                resultado="exito",
            )
            devuelto = connection.execute("SELECT * FROM emision_lotes WHERE id = ?", (lote_id,)).fetchone()
        return dict(devuelto)

    clave_id = _validar_clave_firmante(actor, "director_registro")
    if _sha256_texto(lote["archivo_contenido"]) != lote["archivo_sha256"]:
        _auditar_independiente(actor.actor_ref, "emision.lote_autorizar", "denegado")
        raise IntegridadInvalida("El archivo del lote fue alterado antes de su autorización.")

    items = connection.execute(
        "SELECT resolucion_id FROM emision_lote_items WHERE lote_id = ?", (lote_id,)
    ).fetchall()
    for item in items:
        if not verificar_firma_resolucion(item["resolucion_id"]):
            raise IntegridadInvalida("Una resolución del lote perdió validez criptográfica.")

    payload = _payload_firma_lote(lote, firmante_ref=actor.actor_ref)
    datos = serializar_documento(payload)
    evidencia = obtener_proveedor().firmar(datos, clave_id)

    with connection:
        connection.execute("BEGIN IMMEDIATE")
        connection.execute(
            """
            UPDATE emision_lotes
            SET estado = 'autorizado', autorizado_por = ?, autorizado_utc = ?, motivo_estado = NULL
            WHERE id = ? AND estado = 'preparado'
            """,
            (actor.actor_ref, _ahora_iso(), lote_id),
        )
        connection.execute(
            """
            INSERT INTO emision_firmas
                (tipo_documento, documento_id, expediente_id, version, etapa,
                 firmante_ref, rol, clave_id, payload_json, evidencia_json)
            VALUES ('lote', ?, NULL, 1, 'autorizacion_lote', ?, 'director_registro', ?, ?, ?)
            """,
            (
                lote_id,
                actor.actor_ref,
                clave_id,
                datos.decode("utf-8"),
                json.dumps(evidencia, sort_keys=True),
            ),
        )
        registrar_evento(
            actor_ref=actor.actor_ref,
            accion="emision.lote_autorizar",
            resultado="exito",
        )
        autorizado = connection.execute("SELECT * FROM emision_lotes WHERE id = ?", (lote_id,)).fetchone()
    return dict(autorizado)


def cargar_y_conciliar_sniese(*, actor, lote_id, respuesta_sniese):
    """Cargar el lote autorizado al SNIESE simulado y conciliar cada registro."""
    _autorizar(actor, "lote.cargar_sniese")
    connection = get_db()
    lote = connection.execute("SELECT * FROM emision_lotes WHERE id = ?", (lote_id,)).fetchone()
    if lote is None:
        raise ConflictoEstado("Lote no encontrado.")
    if lote["estado"] not in ("autorizado", "rechazado"):
        raise ConflictoEstado("Solo se puede cargar un lote autorizado o pendiente de reintento.")
    if lote["autorizado_por"] == actor.actor_ref:
        _auditar_independiente(actor.actor_ref, "emision.sniese_cargar", "denegado")
        raise AccesoDenegado("Separación de funciones: quien autorizó el lote no puede cargarlo.")

    # S14: recalcular SHA-256 y verificar firma del Director antes de cargar.
    if not verificar_firma_lote(lote_id):
        with connection:
            _registrar_alerta(
                connection,
                tipo="sniese_alterado",
                lote_id=lote_id,
                detalle="El archivo o la firma de autorización del lote no coinciden; carga bloqueada.",
                registrado_por=actor.actor_ref,
            )
            registrar_evento(
                actor_ref=actor.actor_ref,
                accion="emision.sniese_cargar",
                resultado="denegado",
            )
        raise IntegridadInvalida("El archivo del lote cambió después de ser autorizado.")

    aceptado = bool(respuesta_sniese.get("aceptado"))
    motivo = (respuesta_sniese.get("motivo") or "").strip() or "Rechazo del SNIESE simulado"
    registros = list(respuesta_sniese.get("registros") or [])

    items = connection.execute(
        """
        SELECT i.*, a.titular_ref, a.nombre_titular, a.programa
        FROM emision_lote_items i
        JOIN emision_resoluciones r ON r.id = i.resolucion_id
        JOIN emision_actas a ON a.id = r.acta_id
        WHERE i.lote_id = ?
        """,
        (lote_id,),
    ).fetchall()
    for item in items:
        _autorizar(actor, "lote.cargar_sniese", item["expediente_id"])
    por_expediente = {item["expediente_id"]: item for item in items}

    alertas = []
    conciliados = 0
    rechazados = 0
    discrepancias = 0

    with connection:
        connection.execute("BEGIN IMMEDIATE")
        ahora = _ahora_iso()
        if not aceptado:
            connection.execute(
                """
                UPDATE emision_lotes
                SET estado = 'rechazado', cargado_por = ?, cargado_utc = ?,
                    motivo_estado = ?, intentos_carga = intentos_carga + 1
                WHERE id = ?
                """,
                (actor.actor_ref, ahora, motivo[:240], lote_id),
            )
            for item in items:
                connection.execute(
                    """
                    UPDATE emision_lote_items
                    SET estado_conciliacion = 'rechazado', detalle_conciliacion = ?
                    WHERE id = ? AND estado_conciliacion <> 'conciliado'
                    """,
                    (motivo[:240], item["id"]),
                )
                rechazados += 1
                registrar_evento(
                    actor_ref=actor.actor_ref,
                    accion="emision.sniese_rechazado",
                    resultado="error",
                    expediente_id=item["expediente_id"],
                )
            return ResultadoConciliacion(
                lote_id=lote_id,
                estado_lote="rechazado",
                conciliados=0,
                rechazados=rechazados,
                discrepancias=0,
                alertas=(),
            )

        vistos = set()
        for reg in registros:
            evento_id = (reg.get("evento_id") or "").strip()
            exp_id = (reg.get("expediente_id") or "").strip()
            numero_registro = (reg.get("numero_registro") or "").strip()

            if evento_id:
                ya_procesado = connection.execute(
                    "SELECT id FROM emision_lote_items WHERE sniese_evento_id = ?",
                    (evento_id,),
                ).fetchone()
                if ya_procesado is not None:
                    vistos.add(exp_id)
                    conciliados += 1
                    continue

            item = por_expediente.get(exp_id)
            if item is None:
                # S13: título en SNIESE que no pertenece al lote autorizado.
                detalle = f"Registro SNIESE sin lote autorizado ({numero_registro or 'sin código'})."
                _registrar_alerta(
                    connection,
                    tipo="sniese_ajeno",
                    lote_id=lote_id,
                    detalle=detalle,
                    registrado_por=actor.actor_ref,
                )
                registrar_evento(
                    actor_ref=actor.actor_ref,
                    accion="emision.sniese_alerta_ajeno",
                    resultado="denegado",
                )
                alertas.append(detalle)
                discrepancias += 1
                continue

            vistos.add(exp_id)
            version_ok = int(reg.get("version", -1)) == item["version"]
            titular_ok = reg.get("titular_ref") == item["titular_ref"]
            programa_ok = reg.get("programa") == item["programa"]
            numero_ok = bool(numero_registro) and 4 <= len(numero_registro) <= 64

            if not (version_ok and titular_ok and programa_ok and numero_ok):
                detalle = f"Discrepancia en conciliación SNIESE para {exp_id}."
                connection.execute(
                    """
                    UPDATE emision_lote_items
                    SET estado_conciliacion = 'discrepancia', detalle_conciliacion = ?
                    WHERE id = ?
                    """,
                    (detalle, item["id"]),
                )
                _registrar_alerta(
                    connection,
                    tipo="sniese_alterado",
                    expediente_id=exp_id,
                    lote_id=lote_id,
                    detalle=detalle,
                    registrado_por=actor.actor_ref,
                )
                registrar_evento(
                    actor_ref=actor.actor_ref,
                    accion="emision.sniese_discrepancia",
                    resultado="denegado",
                    expediente_id=exp_id,
                )
                alertas.append(detalle)
                discrepancias += 1
                continue

            connection.execute(
                """
                UPDATE emision_lote_items
                SET estado_conciliacion = 'conciliado',
                    numero_registro_sniese = ?,
                    sniese_evento_id = ?,
                    detalle_conciliacion = 'Conciliado con lote autorizado'
                WHERE id = ?
                """,
                (numero_registro, evento_id or None, item["id"]),
            )
            connection.execute(
                """
                INSERT INTO emision_titulos
                    (documento_ref, expediente_id, version, resolucion_id, lote_item_id,
                     titular_ref, nombre_titular, programa, estado)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'en_legalizacion')
                ON CONFLICT(expediente_id, version) DO NOTHING
                """,
                (
                    numero_registro,
                    item["expediente_id"],
                    item["version"],
                    item["resolucion_id"],
                    item["id"],
                    item["titular_ref"],
                    item["nombre_titular"],
                    item["programa"],
                ),
            )
            registrar_evento(
                actor_ref=actor.actor_ref,
                accion="emision.sniese_conciliado",
                resultado="exito",
                expediente_id=exp_id,
            )
            conciliados += 1

        # Verificar faltantes en el lote autorizado.
        for exp_id, item in por_expediente.items():
            if exp_id not in vistos:
                detalle = f"Registro faltante en respuesta SNIESE para {exp_id}."
                connection.execute(
                    """
                    UPDATE emision_lote_items
                    SET estado_conciliacion = 'discrepancia', detalle_conciliacion = ?
                    WHERE id = ?
                    """,
                    (detalle, item["id"]),
                )
                _registrar_alerta(
                    connection,
                    tipo="sniese_faltante",
                    expediente_id=exp_id,
                    lote_id=lote_id,
                    detalle=detalle,
                    registrado_por=actor.actor_ref,
                )
                registrar_evento(
                    actor_ref=actor.actor_ref,
                    accion="emision.sniese_faltante",
                    resultado="denegado",
                    expediente_id=exp_id,
                )
                alertas.append(detalle)
                discrepancias += 1

        estado_lote = "conciliado" if discrepancias == 0 else "con_discrepancia"
        connection.execute(
            """
            UPDATE emision_lotes
            SET estado = ?, cargado_por = ?, cargado_utc = ?,
                motivo_estado = ?, intentos_carga = intentos_carga + 1
            WHERE id = ?
            """,
            (
                estado_lote,
                actor.actor_ref,
                ahora,
                None if discrepancias == 0 else "; ".join(alertas)[:240],
                lote_id,
            ),
        )
    return ResultadoConciliacion(
        lote_id=lote_id,
        estado_lote=estado_lote,
        conciliados=conciliados,
        rechazados=rechazados,
        discrepancias=discrepancias,
        alertas=tuple(alertas),
    )


# --- 4. Legalización, cadena de custodia y emisión atómica (S19, S23, S24) ------------


def registrar_traspaso(*, actor, titulo_id, etapa, observacion=None):
    """Registrar el traspaso físico de un título durante legalización o custodia (S23)."""
    if etapa not in ETAPAS_TRASPASO:
        raise ErrorEmision("Etapa de traspaso no válida.")
    connection = get_db()
    titulo = connection.execute("SELECT * FROM emision_titulos WHERE id = ?", (titulo_id,)).fetchone()
    if titulo is None:
        raise ConflictoEstado("Título no encontrado.")
    _autorizar(actor, "titulo.traspaso", titulo["expediente_id"])

    obs = " ".join((observacion or "").split())[:200] or None
    with connection:
        connection.execute("BEGIN IMMEDIATE")
        connection.execute(
            """
            INSERT INTO emision_traspasos (titulo_id, etapa, responsable_ref, observacion)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(titulo_id, etapa) DO NOTHING
            """,
            (titulo_id, etapa, actor.actor_ref, obs),
        )
        registrar_evento(
            actor_ref=actor.actor_ref,
            accion="emision.traspaso_registrar",
            resultado="exito",
            expediente_id=titulo["expediente_id"],
        )


def legalizar_etapa(*, actor, titulo_id, etapa, observacion_traspaso=None):
    """Legalizar una de las cuatro instancias en orden y emitir al completar la cuarta."""
    if etapa not in ETAPAS_LEGALIZACION:
        raise ErrorEmision("Etapa de legalización no reconocida.")

    connection = get_db()
    titulo = connection.execute("SELECT * FROM emision_titulos WHERE id = ?", (titulo_id,)).fetchone()
    if titulo is None:
        raise ConflictoEstado("Título no encontrado.")

    rol_requerido = ROL_POR_ETAPA_LEGALIZACION[etapa]
    _autorizar(actor, "titulo.legalizar", titulo["expediente_id"], roles_extra={rol_requerido})
    clave_id = _validar_clave_firmante(actor, rol_requerido)

    if titulo["estado"] != "en_legalizacion":
        _auditar_independiente(actor.actor_ref, "emision.legalizar", "denegado", titulo["expediente_id"])
        raise ConflictoEstado("El título no se encuentra en etapa de legalización.")

    item = connection.execute(
        "SELECT * FROM emision_lote_items WHERE id = ?", (titulo["lote_item_id"],)
    ).fetchone()
    if item is None or item["estado_conciliacion"] != "conciliado":
        _auditar_independiente(actor.actor_ref, "emision.legalizar", "denegado", titulo["expediente_id"])
        raise ConflictoEstado("No se puede legalizar un título sin registro SNIESE conciliado.")

    if not verificar_integridad_titulo(titulo_id):
        with connection:
            _registrar_alerta(
                connection,
                tipo="firma_invalida",
                expediente_id=titulo["expediente_id"],
                detalle="Bloqueo de legalización: evidencia previa alterada o inválida.",
                registrado_por=actor.actor_ref,
            )
            registrar_evento(
                actor_ref=actor.actor_ref,
                accion="emision.legalizar",
                resultado="denegado",
                expediente_id=titulo["expediente_id"],
            )
        raise IntegridadInvalida("Las firmas previas o los datos del título no verifican.")

    indice = ETAPAS_LEGALIZACION.index(etapa)
    etapas_previas = set(ETAPAS_LEGALIZACION[:indice])
    firmadas = {
        fila["etapa"]
        for fila in connection.execute(
            """
            SELECT etapa FROM emision_firmas
            WHERE tipo_documento = 'titulo_legalizacion' AND documento_id = ?
            """,
            (titulo_id,),
        )
    }
    if etapa in firmadas:
        raise ConflictoEstado("Esta instancia ya legalizó el título.")
    if not etapas_previas.issubset(firmadas):
        raise ConflictoEstado("Debe completarse la legalización en el orden institucional establecido.")

    resolucion = connection.execute(
        "SELECT * FROM emision_resoluciones WHERE id = ?", (titulo["resolucion_id"],)
    ).fetchone()
    payload = _payload_firma_legalizacion(
        titulo, resolucion, etapa=etapa, firmante_ref=actor.actor_ref, rol=rol_requerido
    )
    datos = serializar_documento(payload)
    evidencia = obtener_proveedor().firmar(datos, clave_id)

    caducar_constancia = current_app.extensions.get("emision.caducar_constancia")
    obs = " ".join((observacion_traspaso or "").split())[:200] or None

    with connection:
        connection.execute("BEGIN IMMEDIATE")
        connection.execute(
            """
            INSERT INTO emision_firmas
                (tipo_documento, documento_id, expediente_id, version, etapa,
                 firmante_ref, rol, clave_id, payload_json, evidencia_json)
            VALUES ('titulo_legalizacion', ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                titulo_id,
                titulo["expediente_id"],
                titulo["version"],
                etapa,
                actor.actor_ref,
                rol_requerido,
                clave_id,
                datos.decode("utf-8"),
                json.dumps(evidencia, sort_keys=True),
            ),
        )
        connection.execute(
            """
            INSERT INTO emision_traspasos (titulo_id, etapa, responsable_ref, observacion)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(titulo_id, etapa) DO NOTHING
            """,
            (titulo_id, etapa, actor.actor_ref, obs),
        )
        registrar_evento(
            actor_ref=actor.actor_ref,
            accion=f"emision.legalizar_{etapa}",
            resultado="exito",
            expediente_id=titulo["expediente_id"],
        )

        # Al completar la 4.ª instancia (rectorado): emitir título, caducar constancia y registrar QR atómicamente.
        if firmadas | {etapa} == set(ETAPAS_LEGALIZACION):
            connection.execute(
                """
                UPDATE emision_titulos
                SET estado = 'emitido', emitido_utc = ?
                WHERE id = ? AND estado = 'en_legalizacion'
                """,
                (_ahora_iso(), titulo_id),
            )
            if caducar_constancia is not None:
                ok = caducar_constancia(
                    titulo["expediente_id"], titulo["version"], titulo["documento_ref"]
                )
                if not ok:
                    raise ConflictoEstado("No se pudo caducar la constancia temporal en la misma transacción.")
            codigo_qr = consulta.registrar_documento(
                tipo="titulo",
                documento_ref=titulo["documento_ref"],
                expediente_id=titulo["expediente_id"],
            )
            registrar_evento(
                actor_ref=actor.actor_ref,
                accion="emision.titulo_emitido",
                resultado="exito",
                expediente_id=titulo["expediente_id"],
            )
        else:
            codigo_qr = None

        actualizado = connection.execute(
            "SELECT * FROM emision_titulos WHERE id = ?", (titulo_id,)
        ).fetchone()
    resultado = dict(actualizado)
    resultado["codigo_qr"] = codigo_qr
    return resultado


def confirmar_custodia_y_avisar(*, actor, titulo_id, observacion=None):
    """Confirmar custodia física en matriz tras todos los traspasos y emitir aviso único."""
    connection = get_db()
    titulo = connection.execute("SELECT * FROM emision_titulos WHERE id = ?", (titulo_id,)).fetchone()
    if titulo is None:
        raise ConflictoEstado("Título no encontrado.")
    _autorizar(actor, "titulo.custodia", titulo["expediente_id"])

    if titulo["estado"] == "disponible_matriz" and titulo["aviso_disponible_utc"]:
        # Idempotente: Registro avisa una sola vez (README Sec. 7).
        return dict(titulo)
    if titulo["estado"] != "emitido":
        raise ConflictoEstado("El título debe estar completamente legalizado antes de avisar retiro.")
    if not verificar_integridad_titulo(titulo_id):
        raise IntegridadInvalida("Las firmas del título no verifican; no se puede habilitar el retiro.")

    traspasos = {
        fila["etapa"]
        for fila in connection.execute(
            "SELECT etapa FROM emision_traspasos WHERE titulo_id = ?", (titulo_id,)
        )
    }
    if not set(ETAPAS_LEGALIZACION).issubset(traspasos):
        raise ConflictoEstado("Faltan registros de traspaso físico en legalización (control S23).")

    obs = " ".join((observacion or "").split())[:200] or "Recibido en custodia en Matriz"
    with connection:
        connection.execute("BEGIN IMMEDIATE")
        connection.execute(
            """
            INSERT INTO emision_traspasos (titulo_id, etapa, responsable_ref, observacion)
            VALUES (?, 'custodia_matriz', ?, ?)
            ON CONFLICT(titulo_id, etapa) DO NOTHING
            """,
            (titulo_id, actor.actor_ref, obs),
        )
        connection.execute(
            """
            UPDATE emision_titulos
            SET estado = 'disponible_matriz',
                en_custodia_matriz = 1,
                aviso_disponible_utc = coalesce(aviso_disponible_utc, ?)
            WHERE id = ? AND estado = 'emitido'
            """,
            (_ahora_iso(), titulo_id),
        )
        registrar_evento(
            actor_ref=actor.actor_ref,
            accion="emision.disponible_matriz",
            resultado="exito",
            expediente_id=titulo["expediente_id"],
        )
        actualizado = connection.execute(
            "SELECT * FROM emision_titulos WHERE id = ?", (titulo_id,)
        ).fetchone()
    return dict(actualizado)


def aviso_generico_disponibilidad(titulo):
    """Mensaje genérico sin datos académicos, cédula ni enlaces de pago (S24 · MED-13)."""
    if not titulo or not titulo.get("aviso_disponible_utc"):
        return None
    return (
        "Su documento se encuentra disponible para retiro presencial en Matriz. "
        "Ingrese directamente al portal institucional para revisar los requisitos."
    )


# --- 5. Retiro presencial en matriz: personal, delegado y revocación (S21, S22) -------


def registrar_autorizacion_delegado(*, actor, titulo_id, delegado_ref, delegado_nombre, codigo_totp=None):
    """Registrar referencia de persona autorizada sin cargar copias de cédulas (README d46e0d8)."""
    connection = get_db()
    titulo = connection.execute("SELECT * FROM emision_titulos WHERE id = ?", (titulo_id,)).fetchone()
    if titulo is None:
        raise ConflictoEstado("Título no encontrado.")
    _autorizar(actor, "retiro.delegar", titulo["expediente_id"])
    if titulo["titular_ref"] != actor.actor_ref:
        _auditar_independiente(actor.actor_ref, "emision.retiro_delegar", "denegado", titulo["expediente_id"])
        raise AccesoDenegado("Solo el titular puede registrar una autorización sobre su título.")
    if titulo["estado"] in ("entregado", "anulado"):
        raise ConflictoEstado("El título ya fue entregado o anulado.")

    delegado_ref = _validar_ref(delegado_ref, "delegado_ref")
    delegado_nombre = _validar_texto(delegado_nombre, "nombre del delegado", maximo=160)

    validar_totp = current_app.extensions.get("consulta.totp")
    exigir_totp = bool(current_app.config.get("EMISION_EXIGIR_TOTP_DELEGADO"))
    if exigir_totp and validar_totp is None:
        raise ConflictoEstado("La verificación TOTP no está disponible para registrar delegados.")

    totp_valido = True
    autorizacion = None
    with connection:
        connection.execute("BEGIN IMMEDIATE")
        if exigir_totp:
            if not re.fullmatch(r"\d{6}", codigo_totp or "") or not validar_totp(actor.actor_ref, codigo_totp):
                registrar_evento(
                    actor_ref=actor.actor_ref,
                    accion="emision.retiro_delegar",
                    resultado="denegado",
                    expediente_id=titulo["expediente_id"],
                )
                totp_valido = False

        if totp_valido:
            connection.execute(
                """
                UPDATE emision_autorizaciones_retiro
                SET estado = 'revocada', motivo_revocacion = 'Reemplazada por nueva designación',
                    revocado_utc = ?
                WHERE titulo_id = ? AND estado = 'vigente'
                """,
                (_ahora_iso(), titulo_id),
            )
            cursor = connection.execute(
                """
                INSERT INTO emision_autorizaciones_retiro
                    (titulo_id, titular_ref, delegado_ref, delegado_nombre)
                VALUES (?, ?, ?, ?)
                """,
                (titulo_id, actor.actor_ref, delegado_ref, delegado_nombre),
            )
            registrar_evento(
                actor_ref=actor.actor_ref,
                accion="emision.retiro_delegar",
                resultado="exito",
                expediente_id=titulo["expediente_id"],
            )
            autorizacion = connection.execute(
                "SELECT * FROM emision_autorizaciones_retiro WHERE id = ?", (cursor.lastrowid,)
            ).fetchone()
    if not totp_valido:
        raise AccesoDenegado("Código TOTP inválido o ya utilizado.")
    return dict(autorizacion)


def revocar_autorizacion_delegado(*, actor, autorizacion_id, motivo="Revocada por el titular"):
    """Revocar una autorización delegada con efecto inmediato en ventanilla (S22)."""
    connection = get_db()
    fila = connection.execute(
        """
        SELECT a.*, t.expediente_id
        FROM emision_autorizaciones_retiro a
        JOIN emision_titulos t ON t.id = a.titulo_id
        WHERE a.id = ?
        """,
        (autorizacion_id,),
    ).fetchone()
    if fila is None:
        raise ConflictoEstado("Autorización de retiro no encontrada.")

    _autorizar(actor, "retiro.revocar", fila["expediente_id"])
    if actor.rol == "graduado" and fila["titular_ref"] != actor.actor_ref:
        _auditar_independiente(actor.actor_ref, "emision.retiro_revocar", "denegado", fila["expediente_id"])
        raise AccesoDenegado("No puede revocar una autorización de otro titular.")
    if fila["estado"] != "vigente":
        raise ConflictoEstado("La autorización ya no está vigente.")

    motivo_limpio = _validar_texto(motivo, "motivo de revocación", maximo=200)
    with connection:
        connection.execute("BEGIN IMMEDIATE")
        connection.execute(
            """
            UPDATE emision_autorizaciones_retiro
            SET estado = 'revocada', motivo_revocacion = ?, revocado_utc = ?
            WHERE id = ? AND estado = 'vigente'
            """,
            (motivo_limpio, _ahora_iso(), autorizacion_id),
        )
        registrar_evento(
            actor_ref=actor.actor_ref,
            accion="emision.retiro_revocar",
            resultado="exito",
            expediente_id=fila["expediente_id"],
        )
        actualizada = connection.execute(
            "SELECT * FROM emision_autorizaciones_retiro WHERE id = ?", (autorizacion_id,)
        ).fetchone()
    return dict(actualizada)


def registrar_entrega(
    *,
    actor,
    titulo_id,
    modalidad,
    receptor_ref,
    cotejo_conforme=True,
    autorizacion_id=None,
    motivo_bloqueo=None,
):
    """Registrar el resultado del cotejo presencial en matriz y una única entrega."""
    if modalidad not in ("personal", "delegado"):
        raise ErrorEmision("La modalidad debe ser personal o delegado.")
    receptor_ref = _validar_ref(receptor_ref, "receptor_ref")

    connection = get_db()
    with connection:
        connection.execute("BEGIN IMMEDIATE")
        titulo = connection.execute("SELECT * FROM emision_titulos WHERE id = ?", (titulo_id,)).fetchone()
        if titulo is None:
            raise ConflictoEstado("Título no encontrado.")
        _autorizar(actor, "retiro.entregar", titulo["expediente_id"])

        if titulo["estado"] == "entregado":
            _auditar_independiente(actor.actor_ref, "emision.entrega_duplicada", "denegado", titulo["expediente_id"])
            raise ConflictoEstado("El título ya registró una entrega previa.")
        if titulo["estado"] != "disponible_matriz" or titulo["en_custodia_matriz"] != 1:
            _auditar_independiente(actor.actor_ref, "emision.entrega_bloqueada", "denegado", titulo["expediente_id"])
            raise ConflictoEstado("El título aún no está disponible para retiro en matriz.")
        if not verificar_integridad_titulo(titulo_id):
            raise IntegridadInvalida("Las firmas del título no verifican; entrega bloqueada.")

        def bloquear(motivo):
            with connection:
                _registrar_alerta(
                    connection,
                    tipo="retiro_bloqueado",
                    expediente_id=titulo["expediente_id"],
                    detalle=motivo,
                    registrado_por=actor.actor_ref,
                )
                registrar_evento(
                    actor_ref=actor.actor_ref,
                    accion="emision.entrega_bloqueada",
                    resultado="denegado",
                    expediente_id=titulo["expediente_id"],
                )
            raise AccesoDenegado(motivo)

        if not cotejo_conforme:
            bloquear(motivo_bloqueo or "Cotejo presencial de cédula o autorización no conforme.")

        autorizacion = None
        if modalidad == "personal":
            if receptor_ref != titulo["titular_ref"]:
                bloquear("La cédula original presentada no coincide con el titular del título.")
        else:
            if autorizacion_id is not None:
                autorizacion = connection.execute(
                    "SELECT * FROM emision_autorizaciones_retiro WHERE id = ? AND titulo_id = ?",
                    (autorizacion_id, titulo_id),
                ).fetchone()
            else:
                autorizacion = connection.execute(
                    """
                    SELECT * FROM emision_autorizaciones_retiro
                    WHERE titulo_id = ?
                    ORDER BY id DESC LIMIT 1
                    """,
                    (titulo_id,),
                ).fetchone()

            if autorizacion is None:
                bloquear("No existe autorización de retiro registrada para entrega delegada.")
            if autorizacion["estado"] == "revocada":
                bloquear("Entrega bloqueada: la autorización delegada fue revocada.")
            if autorizacion["estado"] != "vigente":
                bloquear("Entrega bloqueada: la autorización delegada no está vigente.")
            if autorizacion["delegado_ref"] != receptor_ref:
                bloquear("La cédula original presentada no coincide con la persona autorizada.")

        try:
            cursor = connection.execute(
                """
                INSERT INTO emision_entregas
                    (titulo_id, expediente_id, punto_entrega, modalidad, receptor_ref,
                     autorizacion_id, cotejo_resultado, operador_ref)
                VALUES (?, ?, 'matriz', ?, ?, ?, 'conforme', ?)
                """,
                (
                    titulo_id,
                    titulo["expediente_id"],
                    modalidad,
                    receptor_ref,
                    autorizacion["id"] if autorizacion else None,
                    actor.actor_ref,
                ),
            )
        except sqlite3.IntegrityError as error:
            raise ConflictoEstado("El título ya fue entregado.") from error

        if autorizacion is not None:
            utilizada = connection.execute(
                "UPDATE emision_autorizaciones_retiro SET estado = 'utilizada' "
                "WHERE id = ? AND estado = 'vigente'",
                (autorizacion["id"],),
            )
            if utilizada.rowcount != 1:
                raise ConflictoEstado("La autorización ya no está vigente.")
        actualizado = connection.execute(
            "UPDATE emision_titulos SET estado = 'entregado' "
            "WHERE id = ? AND estado = 'disponible_matriz' AND en_custodia_matriz = 1",
            (titulo_id,),
        )
        if actualizado.rowcount != 1:
            raise ConflictoEstado("El título ya no está disponible en matriz.")
        registrar_evento(
            actor_ref=actor.actor_ref,
            accion="emision.entrega_registrada",
            resultado="exito",
            expediente_id=titulo["expediente_id"],
        )
        entrega = connection.execute(
            "SELECT * FROM emision_entregas WHERE id = ?", (cursor.lastrowid,)
        ).fetchone()
    return dict(entrega)


# --- 6. Lecturas para vistas y proveedor público para Danny (consulta-qr) -------------


def consultar_titulo_publico(documento_ref):
    """Proveedor de solo lectura para ``consulta.proveedores['titulo']``."""
    connection = get_db()
    titulo = connection.execute(
        "SELECT * FROM emision_titulos WHERE documento_ref = ?", (documento_ref,)
    ).fetchone()
    if titulo is None:
        return None
    estado_publico = ESTADOS_TITULO_A_PUBLICO.get(titulo["estado"])
    if estado_publico is None:
        return None
    firma_valida = verificar_integridad_titulo(titulo["id"])
    return consulta.DocumentoConsultable(
        titular_ref=titulo["titular_ref"],
        version=titulo["version"],
        estado=estado_publico,
        emisor=EMISOR_INSTITUCIONAL,
        nombre_titular=titulo["nombre_titular"],
        programa=titulo["programa"],
        identificador_visible=titulo["documento_ref"],
        firma_valida=firma_valida,
        evidencia_actual=True,
    )


def resumen_expediente(expediente_id):
    """Recopilar el estado completo de emisión, plazos, firmas, custodia y retiro."""
    connection = get_db()
    exp = connection.execute(
        "SELECT * FROM expedientes WHERE id = ?", (expediente_id,)
    ).fetchone()
    if exp is None:
        return None

    actas = [
        dict(f)
        for f in connection.execute(
            "SELECT * FROM emision_actas WHERE expediente_id = ? ORDER BY version DESC",
            (expediente_id,),
        )
    ]
    for acta in actas:
        acta["firmas"] = [
            dict(f)
            for f in connection.execute(
                """
                SELECT etapa, firmante_ref, rol, clave_id, firmado_utc
                FROM emision_firmas
                WHERE tipo_documento = 'acta' AND documento_id = ?
                ORDER BY id
                """,
                (acta["id"],),
            )
        ]
        acta["plazo"] = calcular_plazo_registro(
            acta["fecha_emision_utc"], acta["fecha_expediente_completo"]
        )
        acta["integridad_ok"] = verificar_firmas_acta(acta["id"]) if acta["estado"] == "emitida" else None

    resoluciones = [
        dict(f)
        for f in connection.execute(
            "SELECT * FROM emision_resoluciones WHERE expediente_id = ? ORDER BY version DESC",
            (expediente_id,),
        )
    ]
    for res in resoluciones:
        res["integridad_ok"] = verificar_firma_resolucion(res["id"])

    titulos = [
        dict(f)
        for f in connection.execute(
            "SELECT * FROM emision_titulos WHERE expediente_id = ? ORDER BY version DESC",
            (expediente_id,),
        )
    ]
    for tit in titulos:
        tit["firmas_legalizacion"] = [
            dict(f)
            for f in connection.execute(
                """
                SELECT etapa, firmante_ref, rol, clave_id, firmado_utc
                FROM emision_firmas
                WHERE tipo_documento = 'titulo_legalizacion' AND documento_id = ?
                ORDER BY id
                """,
                (tit["id"],),
            )
        ]
        tit["traspasos"] = [
            dict(f)
            for f in connection.execute(
                "SELECT * FROM emision_traspasos WHERE titulo_id = ? ORDER BY id",
                (tit["id"],),
            )
        ]
        tit["autorizaciones"] = [
            dict(f)
            for f in connection.execute(
                "SELECT * FROM emision_autorizaciones_retiro WHERE titulo_id = ? ORDER BY id DESC",
                (tit["id"],),
            )
        ]
        entrega = connection.execute(
            "SELECT * FROM emision_entregas WHERE titulo_id = ?", (tit["id"],)
        ).fetchone()
        tit["entrega"] = dict(entrega) if entrega else None
        tit["integridad_ok"] = verificar_integridad_titulo(tit["id"])
        tit["aviso"] = aviso_generico_disponibilidad(tit)
        qr_fila = connection.execute(
            "SELECT codigo_publico FROM consulta_documentos WHERE tipo = 'titulo' AND documento_ref = ?",
            (tit["documento_ref"],),
        ).fetchone()
        tit["codigo_qr"] = qr_fila["codigo_publico"] if qr_fila else None

    alertas = [
        dict(f)
        for f in connection.execute(
            "SELECT * FROM emision_alertas WHERE expediente_id = ? ORDER BY id DESC",
            (expediente_id,),
        )
    ]
    return {
        "expediente": dict(exp),
        "actas": actas,
        "resoluciones": resoluciones,
        "titulos": titulos,
        "alertas": alertas,
    }


def listar_lotes():
    connection = get_db()
    lotes = [
        dict(f)
        for f in connection.execute("SELECT * FROM emision_lotes ORDER BY id DESC")
    ]
    for lote in lotes:
        lote["items"] = [
            dict(i)
            for i in connection.execute(
                "SELECT * FROM emision_lote_items WHERE lote_id = ? ORDER BY id",
                (lote["id"],),
            )
        ]
        lote["integridad_archivo_ok"] = (
            _sha256_texto(lote["archivo_contenido"]) == lote["archivo_sha256"]
        )
    return lotes


def listar_alertas():
    connection = get_db()
    return [
        dict(f)
        for f in connection.execute("SELECT * FROM emision_alertas ORDER BY id DESC LIMIT 50")
    ]


def titulos_del_titular(titular_ref):
    connection = get_db()
    filas = [
        dict(f)
        for f in connection.execute(
            "SELECT * FROM emision_titulos WHERE titular_ref = ? ORDER BY id DESC",
            (titular_ref,),
        )
    ]
    for tit in filas:
        tit["aviso"] = aviso_generico_disponibilidad(tit)
        tit["autorizaciones"] = [
            dict(a)
            for a in connection.execute(
                "SELECT * FROM emision_autorizaciones_retiro WHERE titulo_id = ? ORDER BY id DESC",
                (tit["id"],),
            )
        ]
        entrega = connection.execute(
            "SELECT * FROM emision_entregas WHERE titulo_id = ?", (tit["id"],)
        ).fetchone()
        tit["entrega"] = dict(entrega) if entrega else None
        qr_fila = connection.execute(
            "SELECT codigo_publico FROM consulta_documentos WHERE tipo = 'titulo' AND documento_ref = ?",
            (tit["documento_ref"],),
        ).fetchone()
        tit["codigo_qr"] = qr_fila["codigo_publico"] if qr_fila else None
    return filas


def registrar_proveedor_consulta(app):
    """Conectar el proveedor real de títulos con consulta-qr respetando respaldos de demo."""
    proveedores = app.extensions.setdefault("consulta.proveedores", {})
    anterior = proveedores.get("titulo")

    def proveedor_compuesto(documento_ref):
        real = consultar_titulo_publico(documento_ref)
        if real is not None:
            return real
        return anterior(documento_ref) if anterior is not None else None

    proveedores["titulo"] = proveedor_compuesto
