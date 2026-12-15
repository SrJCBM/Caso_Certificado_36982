"""Pruebas de red local de la demo (README 5.1). Solo usa la biblioteca estándar.

Ejecutar desde otro equipo de la LAN, o desde la laptop, con la demo levantada:

    python scripts/probar_red_local.py --modo laptop
    python scripts/probar_red_local.py --modo lan --host 192.168.1.50 [--ca root.crt]

Imprime una tabla de resultados que sirve como evidencia sin secretos.
"""

import argparse
import socket
import ssl
import sys
import urllib.error
import urllib.request

CABECERAS = {
    "Cache-Control": "no-store",
    "Referrer-Policy": "no-referrer",
    "X-Content-Type-Options": "nosniff",
}


def puerto_abierto(host, puerto, espera=2.0):
    try:
        with socket.create_connection((host, puerto), timeout=espera):
            return True
    except OSError:
        return False


class SinRedireccion(urllib.request.HTTPRedirectHandler):
    """Ver la respuesta real (302/401) en lugar de seguir la redirección."""

    def redirect_request(self, *args, **kwargs):
        return None


def solicitar(url, contexto, datos=None, cabeceras=None):
    pedido = urllib.request.Request(url, data=datos, headers=cabeceras or {})
    abridor = urllib.request.build_opener(
        SinRedireccion, urllib.request.HTTPSHandler(context=contexto)
    )
    try:
        with abridor.open(pedido, timeout=5) as respuesta:
            return respuesta.status, dict(respuesta.headers), respuesta.read().decode("utf-8")
    except urllib.error.HTTPError as error:
        return error.code, dict(error.headers), error.read().decode("utf-8", "replace")


def main():
    sys.stdout.reconfigure(errors="replace")
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--modo", choices=["laptop", "lan"], required=True)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--ca", help="Certificado raíz de Caddy para validar HTTPS.")
    args = parser.parse_args()

    if args.modo == "laptop":
        base, contexto = "http://127.0.0.1:8080", None
    else:
        base = f"https://{args.host}"
        contexto = ssl.create_default_context(cafile=args.ca)
        if not args.ca:
            contexto.check_hostname = False
            contexto.verify_mode = ssl.CERT_NONE

    pruebas = []

    def registrar(nombre, ok, detalle=""):
        pruebas.append((nombre, ok, detalle))

    estado, _, cuerpo = solicitar(f"{base}/salud", contexto)
    registrar("La aplicación responde en la ruta publicada", estado == 200 and "disponible" in cuerpo,
              f"{base}/salud -> {estado}")

    estado, cabeceras, _ = solicitar(f"{base}/verificar?codigo=codigo-inexistente-000", contexto)
    faltan = [c for c, v in CABECERAS.items() if cabeceras.get(c) != v]
    registrar("El verificador envía cabeceras de seguridad", estado == 200 and not faltan,
              "faltan: " + ", ".join(faltan) if faltan else "no-store, no-referrer, nosniff")

    datos = b"referencia=invalida&nombre=x&programa=x&identificador=x"
    estado, _, cuerpo = solicitar(f"{base}/cotejo", contexto, datos=datos)
    registrar("Una referencia inválida no revela datos", estado == 200 and "no disponible" in cuerpo,
              f"POST /cotejo -> {estado}")

    estado, _, _ = solicitar(f"{base}/consulta/mis-documentos", contexto)
    registrar("Las páginas del titular exigen sesión", estado in (302, 401),
              f"/consulta/mis-documentos -> {estado}")

    if args.modo == "lan":
        registrar("El puerto 8080 de la aplicación no está publicado en la LAN",
                  not puerto_abierto(args.host, 8080), f"{args.host}:8080")
        if args.host in _ips_locales() | {"127.0.0.1", "localhost"}:
            registrar("Tampoco está publicado en la propia laptop",
                      not puerto_abierto("127.0.0.1", 8080), "127.0.0.1:8080")
        try:
            estado, _, _ = solicitar(f"http://{args.host}/salud", None)
            registrar("HTTP sin cifrar no entrega la aplicación", estado != 200, f"puerto 80 -> {estado}")
        except OSError:
            registrar("HTTP sin cifrar no entrega la aplicación", True, "puerto 80 cerrado")
        if args.ca:
            registrar("El certificado HTTPS valida con la CA de la demo", True, args.ca)
    else:
        registrar("La aplicación solo escucha en 127.0.0.1",
                  not any(puerto_abierto(ip, 8080) for ip in _ips_locales()),
                  "8080 cerrado en las IP de la LAN")

    ancho = max(len(n) for n, _, _ in pruebas)
    for nombre, ok, detalle in pruebas:
        print(f"[{'OK ' if ok else 'FALLA'}] {nombre.ljust(ancho)}  {detalle}")
    return 0 if all(ok for _, ok, _ in pruebas) else 1


def _ips_locales():
    ips = set()
    for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
        if not info[4][0].startswith("127."):
            ips.add(info[4][0])
    return ips


if __name__ == "__main__":
    sys.exit(main())
