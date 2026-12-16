"""Expediente versionado, revisión de Registro y constancia temporal de UREG.

Contratos con otros módulos. Cada uno se registra en ``app.extensions``:

``expedientes.actor``
    ``callable() -> Actor | None`` provisto por David. Identidad y roles del personal
    tomados de la sesión, nunca de un campo enviado por el navegador. Roles admitidos:
    ``carrera``, ``secretaria``, ``registro`` y ``ureg``.
``expedientes.autorizar``
    Opcional. ``callable(actor, accion, expediente_id) -> bool`` provisto por David para
    comprobar la asignación del expediente. Sin él solo se comprueba el rol.

Operaciones que este módulo entrega:

- Danny: ``proveedor_constancia`` queda registrado en ``consulta.proveedores["constancia"]``.
- Jordy: ``expediente_para_emision`` queda registrado en ``emision.expediente_aprobado`` y
  ``caducar_constancia_por_titulo`` en ``emision.caducar_constancia``, con las firmas que
  consume ``app/services/emision.py``. ``version_aprobada`` y ``reemplazar_constancia``
  siguen disponibles como operaciones internas del módulo.
"""

from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3

from flask import current_app

from ..db import get_db
from . import consulta
from .auditoria import registrar_evento
from .crypto_provider import obtener_proveedor, serializar_documento


ECUADOR = timezone(timedelta(hours=-5), "UTC−5")

ROLES = {
    "carrera": "Director de carrera",
    "secretaria": "Secretaría Académica",
    "registro": "Técnico de Registro",
    "ureg": "Firmante UREG habilitado",
}
TIPOS_FIRMA = {
    "carrera": "expediente.informe_carrera",
    "secretaria": "expediente.conformacion",
    "registro": "expediente.revision_registro",
}
REQUISITOS_ACADEMICOS = {
    "malla": "Aprobó todas las asignaturas de la malla curricular",
    "practicas": "Completó las prácticas preprofesionales",
    "vinculacion": "Completó la vinculación con la sociedad",
    "titulacion": "Aprobó la unidad de integración curricular",
    "idioma": "Acreditó la suficiencia en idioma extranjero",
}
REQUISITOS_ADMINISTRATIVOS = {
    "sin_deudas": "No registra obligaciones económicas pendientes",
    "documentos": "Documentación personal completa",
    "grado_registrado": "Grado registrado en el sistema académico",
}
ESTADOS = {
    "sin_informe": "Sin informe de Carrera",
    "pendiente_conformacion": "Pendiente de conformación por Secretaría Académica",
    "en_revision": "En revisión por Registro",
    "observada": "Observada por Registro · constancia pendiente",
    "aprobada": "Aprobada por Registro · constancia por emitir",
    "constancia_vigente": "Constancia emitida y vigente",
    "constancia_reemplazada": "Constancia reemplazada por el título",
    "sustituida": "Sustituida por una corrección",
}
ACCION_PENDIENTE = {
    "sin_informe": "carrera",
    "observada": "carrera",
    "pendiente_conformacion": "secretaria",
    "en_revision": "registro",
    "aprobada": "ureg",
}
EMISOR_CONSTANCIA = "Unidad de Registro (UREG) · ESPE · prototipo"
ESTADO_PUBLICO_CONSTANCIA = {"vigente": "vigente", "reemplazada": "reemplazado", "anulada": "anulado"}
# Emisión registra en la misma transacción su propio evento con la persona que legaliza.
ACTOR_EMISION = "modulo-emision"

LIMITE_RESPALDO_BYTES = 2 * 1024 * 1024
MAXIMO_RESPALDOS = 5
_EXPEDIENTE = re.compile(r"[A-Za-z0-9_-]{1,32}")
_SHA256 = re.compile(r"[0-9a-f]{64}")
_CLAVE = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9_-]{0,63}")


@dataclass(frozen=True)
class Actor:
    """Personal autenticado. ``ref`` es el identificador interno que va a la bitácora."""

    ref: str
    roles: frozenset = frozenset()
    nombre: str | None = None


@dataclass(frozen=True)
class Respaldo:
    nombre: str
    contenido: bytes


@dataclass(frozen=True)
class VersionAprobada:
    """Lo que Jordy recibe para el acta: versión vigente con revisión favorable verificada."""

    expediente_id: str
    version: int
    huella_sha256: str
    contenido: dict
    revision_id: int


@dataclass(frozen=True)
class ExpedienteParaEmision:
    """Forma de ``emision.ExpedienteAprobado``: emisión lee estos atributos por nombre."""

    expediente_id: str
    version: int
    titular_ref: str
    nombre_titular: str
    programa: str
    expediente_sha256: str
    fecha_expediente_completo: str
    firma_valida: bool


@dataclass
class FirmaVerificada:
    fila: sqlite3.Row
    valida: bool


@dataclass
class Evaluacion:
    """Versión con su contenido, integridad, firmas y estado calculado."""

    fila: sqlite3.Row
    contenido: dict | None
    problemas: list = field(default_factory=list)
    firmas: dict = field(default_factory=dict)
    respaldos: list = field(default_factory=list)
    cambios: list = field(default_factory=list)
    constancia: sqlite3.Row | None = None
    estado: str = "sustituida"

    @property
    def verificada(self):
        return not self.problemas and all(f.valida for f in self.firmas.values())


class OperacionDenegada(Exception):
    """Motivo visible solo para el personal que intentó la operación."""


class _Rechazo(Exception):
    def __init__(self, motivo, resultado="denegado"):
        super().__init__(motivo)
        self.motivo = motivo
        self.resultado = resultado


# --- Utilidades ---------------------------------------------------------------------


def _ahora():
    return datetime.now(timezone.utc)


def _iso(momento):
    return momento.isoformat(timespec="milliseconds").replace("+00:00", "Z")


def _canonico(documento):
    return serializar_documento(documento).decode("utf-8")


def _huella(texto):
    return hashlib.sha256(texto.encode("utf-8")).hexdigest()


def _texto(valor, nombre, maximo=120):
    valor = " ".join((valor or "").split())
    if not 1 <= len(valor) <= maximo:
        raise OperacionDenegada(f"Completa {nombre} (máximo {maximo} caracteres).")
    return valor


def _motivo(valor, obligatorio):
    valor = " ".join((valor or "").split())
    if not valor:
        if obligatorio:
            raise OperacionDenegada("Indica el motivo.")
        return None
    if len(valor) > 500:
        raise OperacionDenegada("El motivo admite hasta 500 caracteres.")
    return valor


def _directorio_respaldos():
    configurado = current_app.config.get("EXPEDIENTES_RESPALDOS")
    return Path(configurado or Path(current_app.config["DATABASE"]).parent / "respaldos")


def _nombre_archivo(nombre):
    nombre = Path((nombre or "").replace("\\", "/")).name
    nombre = re.sub(r"[^\w .,()-]", "", nombre).strip()[:100]
    return nombre or "respaldo.pdf"


# --- Identidad y permisos -----------------------------------------------------------


def actor_actual():
    obtener = current_app.extensions.get("expedientes.actor")
    return obtener() if obtener else None


def expediente(expediente_id):
    if not isinstance(expediente_id, str) or not _EXPEDIENTE.fullmatch(expediente_id):
        return None
    return get_db().execute(
        "SELECT id, alumno_ref, descripcion FROM expedientes WHERE id = ?", (expediente_id,)
    ).fetchone()


def _auditar(actor, accion, resultado, expediente_id):
    actor_ref = actor.ref if actor is not None else "anonimo"
    connection = get_db()
    with connection:
        registrar_evento(
            actor_ref=actor_ref, accion=accion, resultado=resultado,
            expediente_id=expediente_id if expediente(expediente_id) else None,
        )


def _permitido(actor, accion, expediente_id, roles):
    if actor is None or not (set(roles) & set(actor.roles)) or expediente(expediente_id) is None:
        return False
    comprobar = current_app.extensions.get("expedientes.autorizar")
    return comprobar is None or bool(comprobar(actor, accion, expediente_id))


def _autorizar(actor, accion, expediente_id, rol):
    """Denegar por defecto y dejar el intento rechazado en la bitácora."""
    if not _permitido(actor, accion, expediente_id, (rol,)):
        _auditar(actor, accion, "denegado", expediente_id)
        raise OperacionDenegada("No tienes permiso para esta operación sobre el expediente.")


def puede_ver(actor, expediente_id):
    if _permitido(actor, "expediente.ver", expediente_id, ROLES):
        return True
    _auditar(actor, "expediente.ver", "denegado", expediente_id)
    return False


# --- Claves de firma por persona y rol ----------------------------------------------


def clave_habilitada(actor_ref, rol):
    fila = get_db().execute(
        """
        SELECT clave_id FROM expediente_claves
        WHERE actor_ref = ? AND rol = ? AND retirada_utc IS NULL
        ORDER BY habilitada_utc DESC, rowid DESC LIMIT 1
        """,
        (actor_ref, rol),
    ).fetchone()
    return fila["clave_id"] if fila else None


def habilitar_firmante(actor_ref, rol, clave_id):
    """Asociar una clave pública existente a una persona y un rol. Retira la anterior.

    Las firmas hechas con claves retiradas siguen verificando: el registro se conserva.
    """
    if rol not in ROLES:
        raise ValueError("Rol no admitido.")
    if not isinstance(clave_id, str) or not _CLAVE.fullmatch(clave_id):
        raise ValueError("Identificador de clave inválido.")
    if not (Path(obtener_proveedor().directorio) / "publicas" / f"{clave_id}.pem").exists():
        raise ValueError("No existe la clave pública de ese identificador.")
    connection = get_db()
    with connection:
        connection.execute("BEGIN IMMEDIATE")
        existente = connection.execute(
            "SELECT actor_ref, rol FROM expediente_claves WHERE clave_id = ?", (clave_id,)
        ).fetchone()
        if existente is not None:
            if (existente["actor_ref"], existente["rol"]) != (actor_ref, rol):
                raise ValueError("La clave ya pertenece a otra persona o rol.")
            return False
        connection.execute(
            """
            UPDATE expediente_claves SET retirada_utc = ?
            WHERE actor_ref = ? AND rol = ? AND retirada_utc IS NULL
            """,
            (_iso(_ahora()), actor_ref, rol),
        )
        connection.execute(
            "INSERT INTO expediente_claves (clave_id, actor_ref, rol) VALUES (?, ?, ?)",
            (clave_id, actor_ref, rol),
        )
        registrar_evento(actor_ref="consola", accion="firmante.habilitar", resultado="exito")
    return True


# --- Respaldos ----------------------------------------------------------------------


def _preparar_respaldo(respaldo):
    datos = respaldo.contenido
    if len(datos) > LIMITE_RESPALDO_BYTES:
        raise OperacionDenegada("Cada respaldo admite hasta 2 MB.")
    if not datos.startswith(b"%PDF-"):
        raise OperacionDenegada("Solo se admiten respaldos en PDF.")
    descriptor = {
        "nombre": _nombre_archivo(respaldo.nombre),
        "sha256": hashlib.sha256(datos).hexdigest(),
        "bytes": len(datos),
    }
    return descriptor, datos


def _guardar_respaldo(huella, datos):
    """Almacén por contenido, fuera de la carpeta pública. Nunca se entrega la ruta."""
    directorio = _directorio_respaldos()
    directorio.mkdir(parents=True, exist_ok=True)
    ruta = directorio / f"{huella}.pdf"
    if ruta.exists():
        return
    temporal = ruta.with_suffix(".tmp")
    temporal.write_bytes(datos)
    os.replace(temporal, ruta)


def _respaldo_integro(descriptor):
    huella = descriptor.get("sha256", "")
    if not _SHA256.fullmatch(huella):
        return False
    try:
        datos = (_directorio_respaldos() / f"{huella}.pdf").read_bytes()
    except OSError:
        return False
    return hashlib.sha256(datos).hexdigest() == huella


# --- Lectura y verificación ---------------------------------------------------------


def _versiones(expediente_id):
    return get_db().execute(
        "SELECT * FROM expediente_versiones WHERE expediente_id = ? ORDER BY version",
        (expediente_id,),
    ).fetchall()


def _version_vigente(expediente_id):
    return get_db().execute(
        "SELECT * FROM expediente_versiones WHERE expediente_id = ? ORDER BY version DESC LIMIT 1",
        (expediente_id,),
    ).fetchone()


def _verificar_firma(fila, *, rol, esperado):
    """Firma válida, clave del firmante esperado y documento ligado a los datos actuales."""
    try:
        documento = json.loads(fila["documento"])
        evidencia = json.loads(fila["evidencia"])
    except (TypeError, ValueError):
        return False
    if not isinstance(documento, dict) or not isinstance(evidencia, dict):
        return False
    if evidencia.get("clave_id") != fila["clave_id"]:
        return False
    clave = get_db().execute(
        "SELECT actor_ref, rol FROM expediente_claves WHERE clave_id = ?", (fila["clave_id"],)
    ).fetchone()
    if clave is None or (clave["actor_ref"], clave["rol"]) != (fila["actor_ref"], rol):
        return False
    esperado = {"rol": rol, "firmante": fila["actor_ref"], **esperado}
    if any(documento.get(campo) != valor for campo, valor in esperado.items()):
        return False
    return obtener_proveedor().verificar(fila["documento"].encode("utf-8"), evidencia)


def _cambios(anterior, actual):
    """Campos que Registro debe volver a revisar tras una corrección."""
    if anterior is None or actual is None:
        return []
    cambios = []
    for campo, etiqueta in (("nombre_titular", "Nombre del titular"), ("programa", "Programa")):
        if anterior.get(campo) != actual.get(campo):
            cambios.append(f"{etiqueta}: «{anterior.get(campo)}» → «{actual.get(campo)}»")
    antes = {r["sha256"]: r["nombre"] for r in anterior.get("respaldos", [])}
    ahora = {r["sha256"]: r["nombre"] for r in actual.get("respaldos", [])}
    cambios += [f"Respaldo agregado: {ahora[h]}" for h in ahora.keys() - antes.keys()]
    cambios += [f"Respaldo retirado: {antes[h]}" for h in antes.keys() - ahora.keys()]
    return cambios


def evaluar_version(fila, *, es_vigente=True, anterior=None):
    contenido = None
    problemas = []
    if _huella(fila["contenido"]) != fila["huella_sha256"]:
        problemas.append("El contenido no coincide con la huella registrada de la versión.")
    try:
        contenido = json.loads(fila["contenido"])
    except ValueError:
        problemas.append("El contenido de la versión no se puede leer.")
    if contenido is not None and (
        contenido.get("id_expediente") != fila["expediente_id"]
        or contenido.get("version") != fila["version"]
    ):
        problemas.append("El contenido no corresponde a este expediente y versión.")

    respaldos = []
    for descriptor in (contenido or {}).get("respaldos", []):
        integro = _respaldo_integro(descriptor)
        respaldos.append({**descriptor, "integro": integro})
        if not integro:
            problemas.append(f"El respaldo «{descriptor.get('nombre')}» falta o fue alterado.")

    firmas = {}
    for firma in get_db().execute(
        "SELECT * FROM expediente_firmas WHERE version_id = ? ORDER BY id", (fila["id"],)
    ):
        esperado = {
            "tipo": TIPOS_FIRMA[firma["rol"]],
            "id_expediente": fila["expediente_id"],
            "version": fila["version"],
            "huella_version": fila["huella_sha256"],
            "decision": firma["decision"],
            "motivo": firma["motivo"],
            "fecha_utc": firma["fecha_utc"],
        }
        firmas[firma["rol"]] = FirmaVerificada(
            firma, _verificar_firma(firma, rol=firma["rol"], esperado=esperado)
        )

    constancia = get_db().execute(
        "SELECT * FROM constancias WHERE version_id = ?", (fila["id"],)
    ).fetchone()
    evaluacion = Evaluacion(
        fila=fila, contenido=contenido, problemas=problemas, firmas=firmas,
        respaldos=respaldos, cambios=_cambios(anterior, contenido), constancia=constancia,
    )
    evaluacion.estado = _estado(evaluacion, es_vigente)
    return evaluacion


def _estado(evaluacion, es_vigente):
    if not es_vigente:
        return "sustituida"
    if evaluacion.constancia is not None:
        return f"constancia_{evaluacion.constancia['estado']}"
    revision = evaluacion.firmas.get("registro")
    if revision is not None:
        return "aprobada" if revision.fila["decision"] == "aprobada" else "observada"
    if "secretaria" in evaluacion.firmas:
        return "en_revision"
    return "pendiente_conformacion"


def historial(expediente_id):
    """Todas las versiones, de la más reciente a la primera, con su verificación."""
    filas = _versiones(expediente_id)
    evaluaciones = []
    anterior = None
    for indice, fila in enumerate(filas):
        evaluacion = evaluar_version(fila, es_vigente=indice == len(filas) - 1, anterior=anterior)
        evaluaciones.append(evaluacion)
        anterior = evaluacion.contenido
    return list(reversed(evaluaciones))


def estado_actual(expediente_id):
    versiones = historial(expediente_id)
    return versiones[0].estado if versiones else "sin_informe"


def bandeja(actor):
    """Expedientes visibles para el actor con la acción que le corresponde."""
    filas = get_db().execute("SELECT id, alumno_ref FROM expedientes ORDER BY id").fetchall()
    resultado = []
    for fila in filas:
        if not _permitido(actor, "expediente.ver", fila["id"], ROLES):
            continue
        estado = estado_actual(fila["id"])
        rol = ACCION_PENDIENTE.get(estado)
        resultado.append({
            "id": fila["id"],
            "alumno_ref": fila["alumno_ref"],
            "estado": estado,
            "etiqueta": ESTADOS[estado],
            "pendiente_para_mi": rol in actor.roles,
            "responsable": ROLES.get(rol),
        })
    return resultado


# --- Operaciones del personal -------------------------------------------------------


def _operacion(actor, accion, expediente_id, trabajo):
    """Ejecutar el cambio y su evento de bitácora en una sola transacción."""
    connection = get_db()
    try:
        with connection:
            connection.execute("BEGIN IMMEDIATE")
            resultado = trabajo(connection)
            registrar_evento(actor_ref=actor.ref, accion=accion, resultado="exito",
                             expediente_id=expediente_id)
        return resultado
    except _Rechazo as rechazo:
        _auditar(actor, accion, rechazo.resultado, expediente_id)
        raise OperacionDenegada(rechazo.motivo) from None
    except sqlite3.IntegrityError:
        _auditar(actor, accion, "denegado", expediente_id)
        raise OperacionDenegada(
            "Otra solicitud ya registró esta operación. Vuelve a cargar el expediente."
        ) from None
    except (OSError, ValueError):
        current_app.logger.exception("No se pudo firmar %s", accion)
        _auditar(actor, accion, "error", expediente_id)
        raise OperacionDenegada(
            "No se pudo firmar con tu clave. No se guardó ningún cambio."
        ) from None


def _clave_o_rechazo(actor, rol):
    clave_id = clave_habilitada(actor.ref, rol)
    if clave_id is None:
        raise _Rechazo("No tienes una clave de firma habilitada para este rol.")
    return clave_id


def _firmar(connection, version, *, rol, decision, motivo, actor, clave_id, extra=None):
    fecha = _iso(_ahora())
    documento = _canonico({
        "tipo": TIPOS_FIRMA[rol],
        "id_expediente": version["expediente_id"],
        "version": version["version"],
        "huella_version": version["huella_sha256"],
        "rol": rol,
        "firmante": actor.ref,
        "decision": decision,
        "motivo": motivo,
        "fecha_utc": fecha,
        **(extra or {}),
    })
    evidencia = obtener_proveedor().firmar(documento.encode("utf-8"), clave_id)
    connection.execute(
        """
        INSERT INTO expediente_firmas
            (version_id, rol, decision, motivo, actor_ref, clave_id, documento, evidencia, fecha_utc)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (version["id"], rol, decision, motivo, actor.ref, clave_id, documento,
         _canonico(evidencia), fecha),
    )


def _vigente_o_rechazo(expediente_id, version):
    fila = _version_vigente(expediente_id)
    if fila is None or fila["version"] != version:
        raise _Rechazo("La versión ya no es la vigente. Vuelve a cargar el expediente.")
    return fila


def registrar_informe(actor, expediente_id, *, nombre_titular, programa, requisitos,
                      respaldos=(), conservar=(), motivo=None, version_base=None):
    """Carrera registra y firma el informe. Si ya hay versiones, crea una corrección.

    ``version_base`` es la versión que la persona tenía a la vista (``None`` si no había
    ninguna). Si otra solicitud cambió el expediente, se rechaza en lugar de sobrescribir.

    La corrección deja sin efecto las firmas y la aprobación de la versión anterior para
    emitir y anula la constancia vigente, en la misma transacción.
    """
    _autorizar(actor, "expediente.informe", expediente_id, "carrera")
    nombre = _texto(nombre_titular, "el nombre del titular")
    programa = _texto(programa, "el programa")
    if not all(requisitos.get(clave) for clave in REQUISITOS_ACADEMICOS):
        raise OperacionDenegada(
            "El informe se firma solo cuando se cumplen todos los requisitos académicos."
        )
    nuevos = [_preparar_respaldo(r) for r in respaldos if r.contenido]

    anterior = _version_vigente(expediente_id)
    if (anterior["version"] if anterior is not None else None) != version_base:
        _auditar(actor, "expediente.informe", "denegado", expediente_id)
        raise OperacionDenegada("El expediente cambió mientras lo editabas. Vuelve a cargarlo.")
    conservados = []
    correccion = None
    if anterior is not None:
        motivo = _motivo(motivo, obligatorio=True)
        previos = json.loads(anterior["contenido"]).get("respaldos", [])
        conservados = [r for r in previos if r["sha256"] in set(conservar)]
        correccion = {
            "version_anterior": anterior["version"],
            "huella_anterior": anterior["huella_sha256"],
            "motivo": motivo,
        }
    else:
        motivo = None

    lista = {r["sha256"]: r for r in conservados}
    for descriptor, _ in nuevos:
        lista.setdefault(descriptor["sha256"], descriptor)
    if not lista:
        raise OperacionDenegada("Adjunta al menos un respaldo en PDF.")
    if len(lista) > MAXIMO_RESPALDOS:
        raise OperacionDenegada(f"Se admiten hasta {MAXIMO_RESPALDOS} respaldos por versión.")
    for descriptor, datos in nuevos:
        _guardar_respaldo(descriptor["sha256"], datos)

    alumno_ref = expediente(expediente_id)["alumno_ref"]
    esperado_anterior = anterior["id"] if anterior is not None else None

    def trabajo(connection):
        actual = _version_vigente(expediente_id)
        if (actual["id"] if actual is not None else None) != esperado_anterior:
            raise _Rechazo("El expediente cambió mientras lo editabas. Vuelve a cargarlo.")
        if actual is not None and connection.execute(
            "SELECT 1 FROM constancias WHERE expediente_id = ? AND estado = 'reemplazada'",
            (expediente_id,),
        ).fetchone():
            raise _Rechazo("El título ya fue emitido. La corrección requiere el procedimiento "
                           "formal de rectificación.")
        clave_id = _clave_o_rechazo(actor, "carrera")
        numero = actual["version"] + 1 if actual is not None else 1
        contenido = _canonico({
            "tipo": "expediente",
            "id_expediente": expediente_id,
            "version": numero,
            "titular_ref": alumno_ref,
            "nombre_titular": nombre,
            "programa": programa,
            "requisitos_academicos": {clave: True for clave in REQUISITOS_ACADEMICOS},
            "respaldos": sorted(lista.values(), key=lambda r: (r["nombre"], r["sha256"])),
            "correccion": correccion,
        })
        cursor = connection.execute(
            """
            INSERT INTO expediente_versiones
                (expediente_id, version, contenido, huella_sha256, creado_por, creado_utc)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (expediente_id, numero, contenido, _huella(contenido), actor.ref, _iso(_ahora())),
        )
        version = connection.execute(
            "SELECT * FROM expediente_versiones WHERE id = ?", (cursor.lastrowid,)
        ).fetchone()
        _firmar(connection, version, rol="carrera", decision="cumple", motivo=motivo,
                actor=actor, clave_id=clave_id)
        connection.execute(
            """
            UPDATE constancias
            SET estado = 'anulada', cerrada_utc = ?, motivo_cierre = 'correccion_expediente'
            WHERE expediente_id = ? AND estado = 'vigente'
            """,
            (_iso(_ahora()), expediente_id),
        )
        return numero

    accion = "expediente.correccion" if anterior is not None else "expediente.informe"
    return _operacion(actor, accion, expediente_id, trabajo)


def _firmantes(evaluacion):
    return {f.fila["actor_ref"] for f in evaluacion.firmas.values()}


def _exigir_evidencia(evaluacion, roles):
    faltan = [ROLES[rol] for rol in roles if rol not in evaluacion.firmas]
    if faltan:
        raise _Rechazo("Falta la firma de: " + ", ".join(faltan) + ".")
    if not evaluacion.verificada:
        raise _Rechazo(
            "La evidencia de la versión no verifica. Se bloqueó la operación y quedó "
            "registrada. Carrera debe registrar una corrección."
        )


def conformar(actor, expediente_id, *, version, requisitos):
    """Secretaría Académica conforma la versión firmada por Carrera."""
    _autorizar(actor, "expediente.conformar", expediente_id, "secretaria")
    if not all(requisitos.get(clave) for clave in REQUISITOS_ADMINISTRATIVOS):
        raise OperacionDenegada("Se conforma solo con todos los requisitos administrativos.")

    def trabajo(connection):
        evaluacion = evaluar_version(_vigente_o_rechazo(expediente_id, version))
        if "secretaria" in evaluacion.firmas:
            raise _Rechazo("La versión ya fue conformada.")
        _exigir_evidencia(evaluacion, ("carrera",))
        if actor.ref in _firmantes(evaluacion):
            raise _Rechazo("Cada firma de una versión corresponde a una persona distinta.")
        _firmar(connection, evaluacion.fila, rol="secretaria", decision="conforme", motivo=None,
                actor=actor, clave_id=_clave_o_rechazo(actor, "secretaria"),
                extra={"requisitos_administrativos": {c: True for c in REQUISITOS_ADMINISTRATIVOS}})

    _operacion(actor, "expediente.conformar", expediente_id, trabajo)


def revisar(actor, expediente_id, *, version, decision, motivo=None):
    """El Técnico de Registro coteja la versión conformada y firma su decisión."""
    _autorizar(actor, "expediente.revision", expediente_id, "registro")
    if decision not in ("aprobada", "observada"):
        raise OperacionDenegada("Elige aprobar u observar la versión.")
    motivo = _motivo(motivo, obligatorio=decision == "observada")

    def trabajo(connection):
        evaluacion = evaluar_version(_vigente_o_rechazo(expediente_id, version))
        if "registro" in evaluacion.firmas:
            raise _Rechazo("La versión ya tiene una decisión de Registro.")
        _exigir_evidencia(evaluacion, ("carrera", "secretaria"))
        if actor.ref in _firmantes(evaluacion):
            raise _Rechazo("Cada firma de una versión corresponde a una persona distinta.")
        _firmar(connection, evaluacion.fila, rol="registro", decision=decision, motivo=motivo,
                actor=actor, clave_id=_clave_o_rechazo(actor, "registro"))

    _operacion(actor, "expediente.revision", expediente_id, trabajo)


def _id_constancia(expediente_id, version, momento):
    digitos = re.sub(r"\D", "", expediente_id)
    numero = digitos.zfill(4) if digitos else expediente_id.upper()
    base = f"UREG-CT-{momento.astimezone(ECUADOR).year}-{numero}"
    return base if version == 1 else f"{base}-V{version}"


def emitir_constancia(actor, expediente_id):
    """El firmante UREG emite la constancia sobre la versión vigente aprobada.

    Idempotente por versión: una segunda solicitud devuelve la constancia existente.
    """
    _autorizar(actor, "constancia.emitir", expediente_id, "ureg")

    def trabajo(connection):
        fila = _version_vigente(expediente_id)
        if fila is None:
            raise _Rechazo("El expediente no tiene informe de Carrera.")
        existente = connection.execute(
            "SELECT id FROM constancias WHERE version_id = ?", (fila["id"],)
        ).fetchone()
        if existente is not None:
            return existente["id"]
        evaluacion = evaluar_version(fila)
        revision = evaluacion.firmas.get("registro")
        if revision is None or revision.fila["decision"] != "aprobada":
            raise _Rechazo("La constancia queda pendiente: la versión vigente no tiene una "
                           "revisión favorable de Registro.")
        _exigir_evidencia(evaluacion, ("carrera", "secretaria", "registro"))
        if actor.ref in _firmantes(evaluacion):
            raise _Rechazo("Quien firmó el expediente o su revisión no puede emitir la constancia.")
        clave_id = _clave_o_rechazo(actor, "ureg")

        momento = _ahora()
        identificador = _id_constancia(expediente_id, fila["version"], momento)
        contenido = evaluacion.contenido
        documento = _canonico({
            "tipo": "constancia_temporal",
            "id_constancia": identificador,
            "id_expediente": expediente_id,
            "version": fila["version"],
            "huella_version": fila["huella_sha256"],
            "revision_registro": {
                "id": revision.fila["id"],
                "huella": _huella(revision.fila["documento"]),
            },
            "titular_ref": contenido["titular_ref"],
            "nombre_titular": contenido["nombre_titular"],
            "programa": contenido["programa"],
            "acredita": "Cumplimiento académico y administrativo de la versión revisada",
            "emisor": EMISOR_CONSTANCIA,
            "rol": "ureg",
            "firmante": actor.ref,
            "fecha_utc": _iso(momento),
        })
        evidencia = obtener_proveedor().firmar(documento.encode("utf-8"), clave_id)
        connection.execute(
            """
            INSERT INTO constancias
                (id, expediente_id, version_id, revision_id, actor_ref, clave_id,
                 documento, evidencia, emitida_utc)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (identificador, expediente_id, fila["id"], revision.fila["id"], actor.ref,
             clave_id, documento, _canonico(evidencia), _iso(momento)),
        )
        consulta.registrar_documento(
            tipo="constancia", documento_ref=identificador, expediente_id=expediente_id
        )
        return identificador

    return _operacion(actor, "constancia.emitir", expediente_id, trabajo)


# --- Contratos con Jordy y Danny ----------------------------------------------------


def version_aprobada(expediente_id):
    """Versión vigente con revisión favorable y firmas verificadas. Solo lectura."""
    fila = _version_vigente(expediente_id) if expediente(expediente_id) else None
    if fila is None:
        return None
    evaluacion = evaluar_version(fila)
    revision = evaluacion.firmas.get("registro")
    if (
        revision is None
        or revision.fila["decision"] != "aprobada"
        or not {"carrera", "secretaria"} <= evaluacion.firmas.keys()
        or not evaluacion.verificada
    ):
        return None
    return VersionAprobada(
        expediente_id=expediente_id,
        version=fila["version"],
        huella_sha256=fila["huella_sha256"],
        contenido=evaluacion.contenido,
        revision_id=revision.fila["id"],
    )


def reemplazar_constancia(expediente_id, *, actor_ref):
    """Caducar la constancia vigente al confirmar la emisión del título.

    Jordy la llama dentro de la transacción que confirma la legalización. No confirma ni
    revierte: si su transacción falla, la constancia sigue vigente.
    """
    cursor = get_db().execute(
        """
        UPDATE constancias
        SET estado = 'reemplazada', cerrada_utc = ?, motivo_cierre = 'titulo_emitido'
        WHERE expediente_id = ? AND estado = 'vigente'
        """,
        (_iso(_ahora()), expediente_id),
    )
    if cursor.rowcount:
        registrar_evento(actor_ref=actor_ref, accion="constancia.reemplazar",
                         resultado="exito", expediente_id=expediente_id)
    return cursor.rowcount == 1


def _fecha_local(iso):
    momento = datetime.fromisoformat(iso.replace("Z", "+00:00"))
    return momento.astimezone(ECUADOR).date().isoformat()


def expediente_para_emision(expediente_id):
    """``emision.expediente_aprobado``: versión vigente con revisión favorable de Registro.

    Devuelve ``None`` mientras la versión vigente no tenga una revisión favorable. Si la
    versión aprobada ya no verifica (copia o respaldo alterados, firma inválida), entrega
    ``firma_valida=False`` para que emisión bloquee la operación y la registre.
    ``fecha_expediente_completo`` es el día, en hora de Ecuador, de la revisión favorable.
    """
    titular = expediente(expediente_id)
    fila = _version_vigente(expediente_id) if titular is not None else None
    if fila is None:
        return None
    evaluacion = evaluar_version(fila)
    revision = evaluacion.firmas.get("registro")
    if revision is None or revision.fila["decision"] != "aprobada":
        return None
    contenido = evaluacion.contenido or {}
    return ExpedienteParaEmision(
        expediente_id=expediente_id,
        version=fila["version"],
        titular_ref=titular["alumno_ref"],
        nombre_titular=str(contenido.get("nombre_titular", "")),
        programa=str(contenido.get("programa", "")),
        expediente_sha256=fila["huella_sha256"],
        fecha_expediente_completo=_fecha_local(revision.fila["fecha_utc"]),
        firma_valida=(
            evaluacion.verificada
            and {"carrera", "secretaria"} <= evaluacion.firmas.keys()
            and contenido.get("titular_ref") == titular["alumno_ref"]
        ),
    )


def caducar_constancia_por_titulo(expediente_id, version, titulo_ref):
    """``emision.caducar_constancia``: se llama en la transacción que emite el título.

    No confirma ni revierte. Devuelve ``False`` si el título no corresponde a la versión
    vigente del expediente, y emisión revierte la operación. Si no hay constancia vigente
    devuelve ``True``: la constancia es opcional y su ausencia no impide emitir el título.
    ``titulo_ref`` no se guarda aquí; emisión conserva el vínculo entre título y versión.
    """
    vigente = _version_vigente(expediente_id) if expediente(expediente_id) else None
    if vigente is None or vigente["version"] != version:
        return False
    reemplazar_constancia(expediente_id, actor_ref=ACTOR_EMISION)
    return True


def verificar_constancia(fila):
    """Comprobar la firma UREG y su vínculo con la versión del expediente."""
    version = get_db().execute(
        "SELECT * FROM expediente_versiones WHERE id = ?", (fila["version_id"],)
    ).fetchone()
    titular = expediente(fila["expediente_id"])
    if version is None or titular is None:
        return False
    if _huella(version["contenido"]) != version["huella_sha256"]:
        return False
    esperado = {
        "tipo": "constancia_temporal",
        "id_constancia": fila["id"],
        "id_expediente": fila["expediente_id"],
        "version": version["version"],
        "huella_version": version["huella_sha256"],
        "titular_ref": titular["alumno_ref"],
        "fecha_utc": fila["emitida_utc"],
    }
    return _verificar_firma(fila, rol="ureg", esperado=esperado)


def proveedor_constancia(documento_ref):
    """``consulta.proveedores["constancia"]``: estado y verificación para el módulo QR."""
    if not isinstance(documento_ref, str) or len(documento_ref) > 64:
        return None
    fila = get_db().execute("SELECT * FROM constancias WHERE id = ?", (documento_ref,)).fetchone()
    if fila is None:
        return None
    try:
        documento = json.loads(fila["documento"])
        nombre, programa = documento["nombre_titular"], documento["programa"]
        version = int(documento["version"])
    except (TypeError, ValueError, KeyError):
        return None
    vigente = _version_vigente(fila["expediente_id"])
    actual = fila["estado"] != "vigente" or (vigente is not None and vigente["id"] == fila["version_id"])
    return consulta.DocumentoConsultable(
        titular_ref=expediente(fila["expediente_id"])["alumno_ref"],
        version=version,
        estado=ESTADO_PUBLICO_CONSTANCIA[fila["estado"]],
        emisor=EMISOR_CONSTANCIA,
        nombre_titular=nombre,
        programa=programa,
        identificador_visible=fila["id"],
        firma_valida=verificar_constancia(fila),
        evidencia_actual=actual,
    )


def constancias(expediente_id):
    filas = get_db().execute(
        """
        SELECT c.*, v.version, d.codigo_publico
        FROM constancias c
        JOIN expediente_versiones v ON v.id = c.version_id
        LEFT JOIN consulta_documentos d ON d.tipo = 'constancia' AND d.documento_ref = c.id
        WHERE c.expediente_id = ? ORDER BY v.version DESC
        """,
        (expediente_id,),
    ).fetchall()
    return [{"fila": fila, "firma_valida": verificar_constancia(fila)} for fila in filas]
