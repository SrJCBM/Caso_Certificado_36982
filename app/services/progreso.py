"""Avance del trámite de un expediente para la barra superior de la interfaz.

Solo lectura y sin efectos: resume en ocho etapas el estado que guardan los módulos de
expedientes y emisión. Quien llama ya autorizó el acceso al expediente.
"""

from ..db import get_db
from . import expedientes

ETAPAS = (
    ("informe", "Informe", "Carrera"),
    ("conformacion", "Conformación", "Secretaría"),
    ("revision", "Revisión", "Registro"),
    ("constancia", "Constancia", "UREG"),
    ("acta", "Acta y resolución", "Autoridades"),
    ("sniese", "Registro SNIESE", "Registro"),
    ("legalizacion", "Legalización", "Autoridades"),
    ("retiro", "Retiro", "Matriz"),
)

_LOTE = {
    "preparado": "Lote preparado",
    "autorizado": "Lote autorizado",
    "devuelto": "Lote devuelto",
    "cargado": "Cargado, sin conciliar",
    "rechazado": "Carga rechazada",
    "conciliado": "Conciliado",
    "con_discrepancia": "Con discrepancia",
}


def expediente_del_titular(titular_ref):
    """Expediente propio del graduado, o ``None``."""
    if not titular_ref:
        return None
    fila = get_db().execute(
        "SELECT id FROM expedientes WHERE alumno_ref = ? ORDER BY id LIMIT 1", (titular_ref,)
    ).fetchone()
    return fila["id"] if fila else None


def _uno(sql, *args):
    return get_db().execute(sql, args).fetchone()


def del_expediente(expediente_id):
    """Etapas con su estado (``hecho``, ``actual``, ``alerta`` o ``pendiente``)."""
    if expedientes.expediente(expediente_id) is None:
        return None
    estado = expedientes.estado_actual(expediente_id)
    con_constancia = estado in ("constancia_vigente", "constancia_reemplazada")
    aprobada = estado == "aprobada" or con_constancia

    acta = _uno(
        """
        SELECT a.estado, (SELECT COUNT(*) FROM emision_firmas f
                          WHERE f.tipo_documento = 'acta' AND f.documento_id = a.id) AS firmas
        FROM emision_actas a WHERE a.expediente_id = ? AND a.estado != 'invalidada'
        ORDER BY a.version DESC, a.id DESC LIMIT 1
        """, expediente_id)
    resolucion = _uno(
        "SELECT 1 FROM emision_resoluciones WHERE expediente_id = ? AND estado = 'vigente'",
        expediente_id)
    lote = _uno(
        """
        SELECT l.estado, i.estado_conciliacion FROM emision_lote_items i
        JOIN emision_lotes l ON l.id = i.lote_id
        WHERE i.expediente_id = ? ORDER BY i.id DESC LIMIT 1
        """, expediente_id)
    titulo = _uno(
        """
        SELECT t.id, t.estado, (SELECT COUNT(*) FROM emision_firmas f
                                WHERE f.tipo_documento = 'titulo_legalizacion'
                                AND f.documento_id = t.id) AS firmas
        FROM emision_titulos t WHERE t.expediente_id = ? AND t.estado != 'anulado'
        ORDER BY t.version DESC, t.id DESC LIMIT 1
        """, expediente_id)
    entregado = titulo is not None and (
        titulo["estado"] == "entregado"
        or _uno("SELECT 1 FROM emision_entregas WHERE titulo_id = ?", titulo["id"]) is not None)
    legalizado = titulo is not None and titulo["estado"] in ("emitido", "disponible_matriz", "entregado")

    hecho = {
        "informe": estado != "sin_informe",
        "conformacion": estado not in ("sin_informe", "pendiente_conformacion"),
        "revision": aprobada,
        "constancia": con_constancia,
        "acta": acta is not None and acta["estado"] == "emitida" and resolucion is not None,
        "sniese": titulo is not None or (lote is not None and lote["estado_conciliacion"] == "conciliado"),
        "legalizacion": legalizado,
        "retiro": entregado,
    }
    detalle = {
        "informe": "Firmado" if hecho["informe"] else "Por registrar",
        "conformacion": "Conforme" if hecho["conformacion"] else "Por conformar",
        "revision": "Aprobada" if aprobada else ("Observada" if estado == "observada" else "Por revisar"),
        "constancia": {"constancia_vigente": "Vigente", "constancia_reemplazada": "Reemplazada"}.get(
            estado, "Por emitir"),
        "acta": ("Acta y resolución" if hecho["acta"] else
                 "Falta resolución" if acta is not None and acta["estado"] == "emitida" else
                 f"{acta['firmas']}/3 firmas" if acta is not None else "Por elaborar"),
        "sniese": ("Conciliado" if hecho["sniese"] else
                   _LOTE.get(lote["estado"], lote["estado"]) if lote is not None else "Sin lote"),
        "legalizacion": ("Legalizado" if legalizado else
                         f"{titulo['firmas']}/4 firmas" if titulo is not None else "Pendiente"),
        "retiro": ("Entregado" if entregado else
                   "Disponible" if titulo is not None and titulo["estado"] == "disponible_matriz"
                   else "Pendiente"),
    }
    alerta = {
        "revision": estado == "observada",
        "sniese": lote is not None and not hecho["sniese"] and (
            lote["estado"] in ("devuelto", "rechazado", "con_discrepancia")
            or lote["estado_conciliacion"] in ("rechazado", "discrepancia")),
    }

    etapas, actual_marcada = [], False
    for clave, titulo_etapa, responsable in ETAPAS:
        if hecho[clave]:
            situacion = "hecho"
        elif alerta.get(clave):
            situacion, actual_marcada = "alerta", True
        elif not actual_marcada:
            situacion, actual_marcada = "actual", True
        else:
            situacion = "pendiente"
        etapas.append({"clave": clave, "titulo": titulo_etapa, "responsable": responsable,
                       "detalle": detalle[clave], "estado": situacion})
    hechas = sum(1 for etapa in etapas if etapa["estado"] == "hecho")
    return {"expediente_id": expediente_id, "etapas": etapas, "hechas": hechas,
            "total": len(etapas), "completo": hechas == len(etapas)}
