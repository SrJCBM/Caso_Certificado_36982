"""Consulta externa por QR: código estable del documento y permiso temporal de cotejo.

Contratos con otros módulos. Cada uno se registra en ``app.extensions``:

``consulta.proveedores``
    Diccionario ``tipo -> callable(documento_ref) -> DocumentoConsultable | None``.
    Doménica registra ``"constancia"`` y Jordy registra ``"titulo"``. Es una lectura:
    el módulo de consulta nunca modifica el documento.
``consulta.totp``
    ``callable(titular_ref, codigo) -> bool`` provisto por David. Debe validar el código
    y reservar su intervalo con ``get_db()`` sin confirmar la transacción. La consulta
    confirma esa reserva junto con el permiso, de modo que ambas cosas ocurren o ninguna.
``consulta.identidad``
    ``callable() -> titular_ref | None`` provisto por David. Lee la identidad de la
    sesión, nunca de un campo enviado por el navegador.

Los emisores llaman a ``registrar_documento`` dentro de su propia transacción para
obtener el código opaco que se imprime en el QR estable.
"""

from dataclasses import dataclass
import hashlib
import hmac
import re
import secrets
import threading
import time
from collections import deque
import unicodedata

from flask import current_app

from ..db import get_db
from .auditoria import registrar_evento


VIGENCIA_PERMISO_SEGUNDOS = 300
ACTOR_PUBLICO = "tercero-publico"

ESTADOS_PUBLICOS = {
    "en_tramite": "En trámite",
    "vigente": "Vigente",
    "emitido": "Emitido",
    "reemplazado": "Reemplazado",
    "anulado": "Anulado",
}
ESTADOS_COMPARTIBLES = frozenset({"vigente", "emitido"})
TIPOS = {"constancia": "Constancia temporal", "titulo": "Título universitario"}

_CODIGO = re.compile(r"[A-Za-z0-9_-]{16,64}")
_REFERENCIA = re.compile(r"[A-Za-z0-9_-]{43}")


@dataclass(frozen=True)
class DocumentoConsultable:
    """Lo que un proveedor entrega sobre la versión vigente de un documento."""

    titular_ref: str
    version: int
    estado: str
    emisor: str
    nombre_titular: str
    programa: str
    identificador_visible: str
    firma_valida: bool
    evidencia_actual: bool = True


@dataclass(frozen=True)
class ResultadoEstado:
    valido: bool
    tipo: str | None = None
    estado: str | None = None
    etiqueta: str | None = None
    emisor: str | None = None


@dataclass(frozen=True)
class ResultadoCotejo:
    disponible: bool
    coincide: bool = False
    tipo: str | None = None
    emisor: str | None = None


@dataclass(frozen=True)
class PermisoEmitido:
    id: int
    referencia: str
    expira_epoch: int


class ConsultaDenegada(Exception):
    """Motivo visible solo para el titular."""


class LimiteIntentos:
    """Ventana deslizante en memoria. Basta para el monolito de un solo proceso."""

    def __init__(self, maximo, ventana_segundos):
        self.maximo = maximo
        self.ventana = ventana_segundos
        self._eventos = {}
        self._lock = threading.Lock()

    def permitir(self, clave, ahora=None):
        ahora = time.monotonic() if ahora is None else ahora
        with self._lock:
            cola = self._eventos.setdefault(clave, deque())
            while cola and cola[0] <= ahora - self.ventana:
                cola.popleft()
            if len(cola) >= self.maximo:
                return False
            cola.append(ahora)
            return True


def _ahora():
    return int(current_app.config.get("CONSULTA_RELOJ", time.time)())


def _huella(referencia):
    return hashlib.sha256(referencia.encode("ascii")).hexdigest()


def normalizar(texto):
    """Comparación tolerante a mayúsculas, tildes y espacios repetidos."""
    texto = unicodedata.normalize("NFKD", texto or "")
    texto = "".join(c for c in texto if not unicodedata.combining(c))
    return " ".join(texto.casefold().split())


def _iguales(a, b):
    return hmac.compare_digest(normalizar(a).encode(), normalizar(b).encode())


def _proveedor(tipo):
    return current_app.extensions.get("consulta.proveedores", {}).get(tipo)


def _leer_documento(tipo, documento_ref):
    proveedor = _proveedor(tipo)
    if proveedor is None:
        return None
    try:
        return proveedor(documento_ref)
    except Exception:  # Una fuente caída deja la consulta indeterminada.
        current_app.logger.exception("Proveedor de %s no disponible", tipo)
        return None


def _evidencia_suficiente(doc):
    return (
        doc is not None
        and doc.firma_valida
        and doc.evidencia_actual
        and doc.estado in ESTADOS_PUBLICOS
    )


def identidad_actual():
    obtener = current_app.extensions.get("consulta.identidad")
    return obtener() if obtener else None


# --- Operaciones para los módulos emisores ------------------------------------------


def registrar_documento(*, tipo, documento_ref, expediente_id):
    """Asignar un código opaco al documento. Idempotente. El llamador confirma."""
    if tipo not in TIPOS:
        raise ValueError("tipo de documento no admitido")
    connection = get_db()
    connection.execute(
        """
        INSERT INTO consulta_documentos (codigo_publico, tipo, documento_ref, expediente_id)
        VALUES (?, ?, ?, ?)
        ON CONFLICT(tipo, documento_ref) DO NOTHING
        """,
        (secrets.token_urlsafe(16), tipo, documento_ref, expediente_id),
    )
    return connection.execute(
        "SELECT codigo_publico FROM consulta_documentos WHERE tipo = ? AND documento_ref = ?",
        (tipo, documento_ref),
    ).fetchone()["codigo_publico"]


# --- QR estable ---------------------------------------------------------------------


def consultar_estado(codigo):
    """Estado mínimo de un documento por su código opaco, sin datos personales."""
    connection = get_db()
    fila = None
    if codigo and _CODIGO.fullmatch(codigo):
        fila = connection.execute(
            "SELECT tipo, documento_ref, expediente_id FROM consulta_documentos "
            "WHERE codigo_publico = ?",
            (codigo,),
        ).fetchone()

    doc = _leer_documento(fila["tipo"], fila["documento_ref"]) if fila else None
    valido = _evidencia_suficiente(doc)
    with connection:
        registrar_evento(
            actor_ref=ACTOR_PUBLICO,
            accion="consulta.estado",
            resultado="exito" if valido else "denegado",
            expediente_id=fila["expediente_id"] if fila else None,
        )
    if not valido:
        return ResultadoEstado(valido=False)
    return ResultadoEstado(
        valido=True,
        tipo=fila["tipo"],
        estado=doc.estado,
        etiqueta=ESTADOS_PUBLICOS[doc.estado],
        emisor=doc.emisor,
    )


# --- Operaciones del titular ----------------------------------------------------------


def documentos_del_titular(titular_ref):
    connection = get_db()
    filas = connection.execute(
        "SELECT codigo_publico, tipo, documento_ref FROM consulta_documentos ORDER BY tipo"
    ).fetchall()
    documentos = []
    for fila in filas:
        doc = _leer_documento(fila["tipo"], fila["documento_ref"])
        if doc is not None and doc.titular_ref == titular_ref:
            documentos.append((fila, doc))
    return documentos


def permisos_activos(titular_ref):
    return get_db().execute(
        """
        SELECT p.id, p.codigo_publico, p.expira_epoch, d.tipo
        FROM consulta_permisos p JOIN consulta_documentos d USING (codigo_publico)
        WHERE p.titular_ref = ? AND p.estado = 'disponible' AND p.expira_epoch > ?
        ORDER BY p.expira_epoch
        """,
        (titular_ref, _ahora()),
    ).fetchall()


def autorizar_consulta(*, titular_ref, codigo_publico, codigo_totp):
    """Validar el TOTP y crear el permiso temporal en una sola transacción."""
    connection = get_db()
    fila = connection.execute(
        "SELECT tipo, documento_ref, expediente_id FROM consulta_documentos "
        "WHERE codigo_publico = ?",
        (codigo_publico,),
    ).fetchone()
    doc = _leer_documento(fila["tipo"], fila["documento_ref"]) if fila else None
    expediente_id = fila["expediente_id"] if fila else None

    def denegar(motivo):
        with connection:
            registrar_evento(
                actor_ref=titular_ref, accion="consulta.compartir",
                resultado="denegado", expediente_id=expediente_id,
            )
        raise ConsultaDenegada(motivo)

    if doc is None or doc.titular_ref != titular_ref:
        denegar("El documento no está disponible para tu cuenta.")
    if doc.estado not in ESTADOS_COMPARTIBLES or not _evidencia_suficiente(doc):
        denegar("El documento no está vigente. No se puede compartir.")

    validar_totp = current_app.extensions.get("consulta.totp")
    if validar_totp is None:
        denegar("La verificación con Authenticator no está disponible.")
    if not re.fullmatch(r"\d{6}", codigo_totp or ""):
        denegar("El código debe tener seis dígitos.")

    referencia = secrets.token_urlsafe(32)
    ahora = _ahora()
    with connection:
        connection.execute("BEGIN IMMEDIATE")
        if not validar_totp(titular_ref, codigo_totp):
            registrar_evento(
                actor_ref=titular_ref, accion="consulta.compartir",
                resultado="denegado", expediente_id=expediente_id,
            )
            aceptado = False
        else:
            cursor = connection.execute(
                """
                INSERT INTO consulta_permisos
                    (referencia_sha256, codigo_publico, version, titular_ref,
                     creado_epoch, expira_epoch)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (_huella(referencia), codigo_publico, doc.version, titular_ref,
                 ahora, ahora + VIGENCIA_PERMISO_SEGUNDOS),
            )
            registrar_evento(
                actor_ref=titular_ref, accion="consulta.compartir",
                resultado="exito", expediente_id=expediente_id,
            )
            aceptado = True
    if not aceptado:
        raise ConsultaDenegada("Código no válido o ya utilizado. Espera el siguiente código.")
    return PermisoEmitido(cursor.lastrowid, referencia, ahora + VIGENCIA_PERMISO_SEGUNDOS)


def revocar_permiso(*, titular_ref, permiso_id):
    connection = get_db()
    with connection:
        cursor = connection.execute(
            """
            UPDATE consulta_permisos SET estado = 'revocado', cerrado_epoch = ?
            WHERE id = ? AND titular_ref = ? AND estado = 'disponible'
            """,
            (_ahora(), permiso_id, titular_ref),
        )
        revocado = cursor.rowcount == 1
        expediente = connection.execute(
            "SELECT d.expediente_id FROM consulta_permisos p "
            "JOIN consulta_documentos d USING (codigo_publico) "
            "WHERE p.id = ? AND p.titular_ref = ?",
            (permiso_id, titular_ref),
        ).fetchone()
        registrar_evento(
            actor_ref=titular_ref, accion="consulta.revocar",
            resultado="exito" if revocado else "denegado",
            expediente_id=expediente["expediente_id"] if expediente else None,
        )
    return revocado


# --- QR temporal: cotejo del tercero --------------------------------------------------


def cotejar(*, referencia, nombre, programa, identificador):
    """Consumir el permiso una sola vez y comparar los datos declarados.

    Las entradas del tercero no se guardan ni se registran, y la respuesta no indica
    qué campo falló.
    """
    connection = get_db()
    if not referencia or not _REFERENCIA.fullmatch(referencia):
        with connection:
            registrar_evento(actor_ref=ACTOR_PUBLICO, accion="consulta.cotejo",
                             resultado="denegado")
        return ResultadoCotejo(disponible=False)

    huella = _huella(referencia)
    ahora = _ahora()
    with connection:
        connection.execute("BEGIN IMMEDIATE")
        consumido = connection.execute(
            """
            UPDATE consulta_permisos SET estado = 'consumido', cerrado_epoch = ?
            WHERE referencia_sha256 = ? AND estado = 'disponible' AND expira_epoch > ?
            """,
            (ahora, huella, ahora),
        ).rowcount == 1
        fila = connection.execute(
            """
            SELECT p.version, p.titular_ref, d.tipo, d.documento_ref, d.expediente_id
            FROM consulta_permisos p JOIN consulta_documentos d USING (codigo_publico)
            WHERE p.referencia_sha256 = ?
            """,
            (huella,),
        ).fetchone()
        expediente_id = fila["expediente_id"] if fila else None

        if not consumido:
            registrar_evento(actor_ref=ACTOR_PUBLICO, accion="consulta.cotejo",
                             resultado="denegado", expediente_id=expediente_id)
            return ResultadoCotejo(disponible=False)

        doc = _leer_documento(fila["tipo"], fila["documento_ref"])
        coincide = (
            _evidencia_suficiente(doc)
            and doc.estado in ESTADOS_COMPARTIBLES
            and doc.titular_ref == fila["titular_ref"]
            and doc.version == fila["version"]
            and all([
                _iguales(nombre, doc.nombre_titular),
                _iguales(programa, doc.programa),
                _iguales(identificador, doc.identificador_visible),
            ])
        )
        registrar_evento(actor_ref=ACTOR_PUBLICO, accion="consulta.cotejo",
                         resultado="exito" if coincide else "denegado",
                         expediente_id=expediente_id)
    return ResultadoCotejo(
        disponible=True,
        coincide=coincide,
        tipo=fila["tipo"],
        emisor=doc.emisor if coincide else None,
    )
