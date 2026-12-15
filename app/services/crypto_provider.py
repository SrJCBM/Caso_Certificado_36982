"""Firma documental compartida con claves y algoritmos elegidos en servidor."""

import base64
import json
import os
import re
from pathlib import Path

import click
from cryptography.exceptions import InvalidSignature, UnsupportedAlgorithm
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from flask import current_app
from flask.cli import with_appcontext

ALGORITMO_DEMO = "ecdsa-p256-sha256"
FORMATO = 1
_DOMINIO = b"caso36982:firma-documental\x00"
_CLAVE_ID = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9_-]{0,63}")
_CAMPOS = {"algoritmo", "clave_id", "formato", "firma"}


def serializar_documento(documento):
    """Serializar el contenido versionado y sin campos de evidencia."""
    return json.dumps(
        documento, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False
    ).encode("utf-8")


def _mensaje(datos, metadatos):
    if not isinstance(datos, bytes):
        raise TypeError("El documento se debe entregar como bytes.")
    return _DOMINIO + serializar_documento(metadatos) + b"\x00" + datos


class EcdsaP256:
    """Adaptador ECDSA P-256 con SHA-256 sobre firmas DER."""

    @staticmethod
    def firmar(clave_pem, mensaje):
        clave = serialization.load_pem_private_key(clave_pem, password=None)
        if not isinstance(clave, ec.EllipticCurvePrivateKey) or not isinstance(clave.curve, ec.SECP256R1):
            raise ValueError("Se requiere una clave privada P-256.")
        return clave.sign(mensaje, ec.ECDSA(hashes.SHA256()))

    @staticmethod
    def verificar(clave_pem, mensaje, firma):
        clave = serialization.load_pem_public_key(clave_pem)
        if not isinstance(clave, ec.EllipticCurvePublicKey) or not isinstance(clave.curve, ec.SECP256R1):
            raise ValueError("Se requiere una clave pública P-256.")
        clave.verify(firma, mensaje, ec.ECDSA(hashes.SHA256()))


class ProveedorFirmas:
    """Consultar un almacén de PEM sin recibir claves ni rutas desde HTTP."""

    def __init__(self, directorio, *, algoritmos=None, algoritmos_por_clave=None):
        self.directorio = Path(directorio)
        self.algoritmos = {ALGORITMO_DEMO: EcdsaP256()} if algoritmos is None else dict(algoritmos)
        self.algoritmos_por_clave = dict(algoritmos_por_clave or {})

    def _ruta(self, tipo, clave_id):
        if not isinstance(clave_id, str) or not _CLAVE_ID.fullmatch(clave_id):
            raise ValueError("Identificador de clave inválido.")
        return self.directorio / tipo / f"{clave_id}.pem"

    def _seleccionar(self, clave_id):
        algoritmo = self.algoritmos_por_clave.get(clave_id, ALGORITMO_DEMO)
        if algoritmo not in self.algoritmos:
            raise ValueError("Algoritmo de firma fuera de la política del servidor.")
        return algoritmo, self.algoritmos[algoritmo]

    def firmar(self, datos_canonicos, clave_id):
        ruta = self._ruta("privadas", clave_id)
        algoritmo, adaptador = self._seleccionar(clave_id)
        metadatos = {"algoritmo": algoritmo, "clave_id": clave_id, "formato": FORMATO}
        mensaje = _mensaje(datos_canonicos, metadatos)
        firma = adaptador.firmar(ruta.read_bytes(), mensaje)
        adaptador.verificar(self._ruta("publicas", clave_id).read_bytes(), mensaje, firma)
        return {**metadatos, "firma": base64.b64encode(firma).decode("ascii")}

    def verificar(self, datos_canonicos, evidencia):
        if not isinstance(evidencia, dict) or evidencia.keys() != _CAMPOS:
            return False
        if type(evidencia["formato"]) is not int or evidencia["formato"] != FORMATO:
            return False
        texto_firma = evidencia["firma"]
        if not isinstance(texto_firma, str) or not 1 <= len(texto_firma) <= 16384:
            return False

        clave_id = evidencia["clave_id"]
        try:
            ruta = self._ruta("publicas", clave_id)
            algoritmo, adaptador = self._seleccionar(clave_id)
            if evidencia["algoritmo"] != algoritmo:
                return False
            firma = base64.b64decode(texto_firma, validate=True)
            metadatos = {"algoritmo": algoritmo, "clave_id": clave_id, "formato": FORMATO}
            adaptador.verificar(ruta.read_bytes(), _mensaje(datos_canonicos, metadatos), firma)
        except (InvalidSignature, UnsupportedAlgorithm, OSError, ValueError, TypeError):
            return False
        return True

    def crear_clave_demo(self, clave_id):
        privada = self._ruta("privadas", clave_id)
        publica = self._ruta("publicas", clave_id)
        algoritmo, _ = self._seleccionar(clave_id)
        if algoritmo != ALGORITMO_DEMO:
            raise ValueError("La generación de prueba solo admite claves P-256.")
        if privada.exists() or publica.exists():
            raise FileExistsError("El identificador ya está en uso. Elige otro para rotar.")
        clave = ec.generate_private_key(ec.SECP256R1())
        privada.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        publica.parent.mkdir(parents=True, exist_ok=True)
        privada_pem = clave.private_bytes(
            serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
            serialization.NoEncryption(),
        )
        publica_pem = clave.public_key().public_bytes(
            serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo,
        )
        _guardar_pem(privada, privada_pem, opener=_abrir_privada)
        try:
            _guardar_pem(publica, publica_pem)
        except OSError:
            privada.unlink()
            raise


def _guardar_pem(ruta, contenido, *, opener=None):
    archivo = open(ruta, "xb", opener=opener)
    try:
        with archivo:
            archivo.write(contenido)
    except OSError:
        ruta.unlink()
        raise


def _abrir_privada(ruta, opciones):
    return os.open(ruta, opciones, 0o600)


@click.command("crear-clave-firma-demo")
@click.argument("clave_id")
@with_appcontext
def crear_clave_firma_demo(clave_id):
    """Crear una clave P-256 local de prueba con un identificador nuevo."""
    try:
        obtener_proveedor().crear_clave_demo(clave_id)
    except (OSError, ValueError) as error:
        raise click.ClickException(str(error)) from error
    click.echo(f"Clave de firma de prueba creada para {clave_id}.")


def obtener_proveedor():
    return current_app.extensions["firmas"]


def init_app(app):
    directorio = app.config.get("FIRMAS_DIRECTORIO") or Path(app.config["DATABASE"]).parent / "firmas"
    app.extensions["firmas"] = ProveedorFirmas(
        directorio, algoritmos=app.config.get("FIRMAS_ALGORITMOS"),
        algoritmos_por_clave=app.config.get("FIRMAS_ALGORITMOS_POR_CLAVE"),
    )
    app.cli.add_command(crear_clave_firma_demo)
