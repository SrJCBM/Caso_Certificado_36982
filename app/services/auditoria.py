"""Bitácora interna. El llamador controla la transacción."""

import re

from ..db import get_db


def registrar_evento(*, actor_ref, accion, resultado, expediente_id=None):
    """Registrar referencias internas y una acción fija, sin adjuntos ni datos de sesión."""
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", actor_ref):
        raise ValueError("actor_ref debe ser un identificador interno.")
    if not re.fullmatch(r"[a-z][a-z0-9_.-]{0,63}", accion):
        raise ValueError("accion debe ser un código de evento.")

    get_db().execute(
        """
        INSERT INTO auditoria (actor_ref, accion, expediente_id, resultado)
        VALUES (?, ?, ?, ?)
        """,
        (actor_ref, accion, expediente_id, resultado),
    )
