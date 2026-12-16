# Módulo de consulta por QR

Responsable: Danny · rama `consulta-qr`. Implementa el apartado 4.2 del README: QR estable de la constancia y del título, QR temporal de cotejo autorizado con Google Authenticator y verificador público con respuestas mínimas.

## Qué hay en el código

| Archivo | Función |
|---|---|
| `app/services/consulta.py` | Reglas: código opaco, estado mínimo, permiso temporal, revocación y cotejo de uso único. |
| `app/routes/consulta.py` | Verificador público (`/verificar`, `/cotejo`) y páginas del titular (`/consulta/...`). |
| `app/services/consulta_demo.py` | Respuestas de prueba mientras se integran expedientes y emisión. La sesión y el TOTP son los de [acceso](acceso.md). Solo con `CASE36982_CONSULTA_DEMO=1`. |
| `app/sql/consulta_documentos.sql` | Código opaco por documento. Sin nombre, cédula ni ruta de archivo. |
| `app/sql/consulta_permisos.sql` | Permisos temporales. Guarda la huella SHA-256 de la referencia, nunca la referencia. |
| `tests/test_consulta.py` | Pruebas del módulo, incluida la consulta simultánea. |
| `compose.lan.yaml` y `deploy/Caddyfile` | Modo LAN: proxy HTTPS en TCP 443 y aplicación en red interna sin puerto publicado. |
| `scripts/probar_red_local.py` | Pruebas de red local en modo laptop y LAN. |
| `presentacion/caso36982-exposicion.pptx` | Presentación del equipo unificada: una diapositiva por integrante (decisión y prueba observada, tomadas de la guía y las pruebas de cada módulo), las de consulta y la topología. |

## Contratos con los demás módulos

Cada módulo registra su implementación en `app.extensions` dentro de `create_app`. Mientras falten, el modo demo usa las respuestas de prueba y las implementaciones reales las reemplazan sin tocar este módulo.

| Clave | Quién la provee | Firma y condición |
|---|---|---|
| `consulta.proveedores["constancia"]` | Doménica | `f(documento_ref) -> DocumentoConsultable \| None`. Solo lectura. |
| `consulta.proveedores["titulo"]` | Jordy | Igual que el anterior. `firma_valida` resulta de verificar la firma de la versión vigente. |
| `consulta.totp` | David | `f(titular_ref, codigo) -> bool`. Valida y reserva el intervalo con `get_db()` **sin confirmar**. La consulta confirma la reserva junto con el permiso en la misma transacción. |
| `consulta.identidad` | David | `f() -> titular_ref \| None`. Identidad tomada de la sesión. |

`DocumentoConsultable` contiene `titular_ref`, `version`, `estado` (`en_tramite`, `vigente`, `emitido`, `reemplazado` o `anulado`), `emisor`, `nombre_titular`, `programa`, `identificador_visible`, `firma_valida` y `evidencia_actual`. Si falta evidencia o la fuente está desactualizada, el verificador responde «No se pudo validar».

Al emitir la constancia o el título, el módulo emisor llama dentro de su transacción a:

```python
from app.services.consulta import registrar_documento
codigo = registrar_documento(tipo="constancia", documento_ref=id_constancia, expediente_id="EXP-017")
```

El código es aleatorio (128 bits), es idempotente por documento y es lo que se imprime en el QR estable (`/verificar?codigo=...`).

## Reglas de seguridad implementadas

- **QR estable.** Responde con tipo, emisor, estado y fecha de consulta. Nunca devuelve nombre, cédula, expediente ni archivos. Límite de consultas por dirección de origen.
- **QR temporal.** Solo el titular, con un documento vigente o emitido y un TOTP válido no usado. La referencia tiene 256 bits y viaja en el fragmento (`/cotejo#...`), por lo que el servidor no la recibe al abrir la página. Abrir la página no consume el permiso. Vence a los 5 minutos.
- **Uso único.** El cotejo consume el permiso con una actualización condicional dentro de `BEGIN IMMEDIATE`. De dos solicitudes simultáneas, solo una lo obtiene.
- **Revalidación.** Al cotejar se vuelve a leer el documento. Si cambió la versión, dejó de estar vigente o la firma no verifica, no hay coincidencia.
- **Respuesta mínima.** No indica qué campo falló. Las entradas del tercero no se guardan ni pasan por la bitácora. La bitácora registra actor, acción, expediente y resultado.
- **Revocación.** El titular puede anular la consulta desde «Mis documentos» antes de que se use. El documento conserva su vigencia.
- **Cabeceras.** `Cache-Control: no-store`, `Referrer-Policy: no-referrer`, CSP sin scripts en línea y CSRF en los formularios del titular.

## Ensayo de la demostración

### 1. Preparar

Con Python local:

```powershell
$env:CASE36982_CONSULTA_DEMO = "1"
.\.venv\Scripts\python.exe -m flask --app app cargar-demo
.\.venv\Scripts\python.exe -m flask --app app acceso-demo
.\.venv\Scripts\python.exe -m flask --app app consulta-demo
.\.venv\Scripts\python.exe -m flask --app app run --port 8080
```

Con Docker Compose:

```powershell
$env:CASE36982_CONSULTA_DEMO = "1"
docker compose up --build --wait
docker compose exec app flask --app app cargar-demo
docker compose exec app flask --app app acceso-demo
docker compose exec app flask --app app consulta-demo
```

`acceso-demo` muestra una sola vez las contraseñas de prueba. El titular entra con `ana.quishpe`, abre «Vincular Authenticator» y escanea el QR con el teléfono del expositor. Ver la [guía de acceso](acceso.md).

### 2. Dos perfiles de navegador

| Perfil | Papel | Cómo abrirlo |
|---|---|---|
| Titular | Graduada de EXP-017 | Perfil normal. Entrar en `http://127.0.0.1:8080/acceso/entrar`. |
| Tercero | Empresa que verifica | Ventana InPrivate o un segundo perfil sin sesión. |

### 3. Guion

1. **Titular.** Entrar como `ana.quishpe`. Mostrar la constancia vigente, su QR estable y el título en trámite.
2. **Tercero.** Abrir el enlace del QR estable. Resultado: «Constancia temporal: Vigente», sin nombre ni expediente.
3. **Titular.** «Compartir verificación» e ingresar el código de Authenticator. Aparece el QR temporal con vencimiento.
4. **Titular.** Intentar de nuevo con el mismo código. Resultado: rechazado.
5. **Tercero.** Abrir el enlace del QR temporal e ingresar `Ana María Quishpe Ruiz`, `Ingeniería de Software` y `UREG-CT-2026-0017`. Resultado: «Los datos coinciden».
6. **Tercero.** Enviar otra vez el formulario. Resultado: «Consulta no disponible».
7. **Titular.** Generar otro QR (con el código siguiente) y anularlo. El tercero obtiene «Consulta no disponible».
8. **Titular.** Generar otro QR. El tercero ingresa un nombre alterado. Resultado: «No se pudo validar», sin indicar el campo.
9. **Simular la legalización** en la terminal: `flask --app app consulta-demo-legalizar`. El QR estable de la constancia muestra «Reemplazado» y el título aparece «Emitido».

Otros eventos: `flask --app app consulta-demo-estado ALU-DEMO-017 constancia anulado` o `--nueva-version` para mostrar que un QR compartido deja de coincidir tras una corrección.

### 4. Escaneo desde el teléfono

Con `127.0.0.1:8080` el QR solo funciona en la laptop. En el modo LAN del apartado 5.1, Caddy publica TCP 443 únicamente en la IP de prueba elegida y la aplicación queda en una red interna de Compose sin puerto publicado.

```powershell
ipconfig                                   # anotar la IPv4 de la laptop en la Wi-Fi de prueba
$env:CASE36982_CONSULTA_DEMO = "1"
$env:CASE36982_LAN_HOST = "192.168.1.50"   # esa IPv4
docker compose -f compose.yaml -f compose.lan.yaml up --build --wait
docker compose -f compose.yaml -f compose.lan.yaml exec app flask --app app cargar-demo
docker compose -f compose.yaml -f compose.lan.yaml exec app flask --app app acceso-demo
docker compose -f compose.yaml -f compose.lan.yaml exec app flask --app app consulta-demo
docker compose -f compose.yaml -f compose.lan.yaml cp proxy:/data/caddy/pki/authorities/local/root.crt .
```

- Los QR apuntan a `https://<IP>/...` porque `compose.lan.yaml` define `CASE36982_URL_BASE`.
- El certificado lo emite la CA local de Caddy. Instala y habilita su certificado raíz `root.crt` solo en el dispositivo de prueba. Verifica que el navegador confíe en HTTPS antes de usar el QR y retira esa confianza al terminar.
- Windows puede pedir permiso de firewall para Docker en la red privada la primera vez.
- En Linux con UFW, el teléfono puede quedarse cargando. Permitir solo su IP: `sudo ufw allow proto tcp from <IP del teléfono> to <IP de la laptop> port 443`. Al terminar, retirar la regla con `sudo ufw delete` y el mismo texto desde `allow`.
- Al terminar: `docker compose -f compose.yaml -f compose.lan.yaml down`.

### 5. Pruebas de red local

`scripts/probar_red_local.py` usa solo la biblioteca estándar y deja una tabla de evidencia sin secretos.

```powershell
python scripts/probar_red_local.py --modo laptop
python scripts/probar_red_local.py --modo lan --host 192.168.1.50 --ca root.crt
```

Resultado observado el 15/12/2026 en la laptop de Danny:

| Modo | Comprobación | Resultado |
|---|---|---|
| Laptop | La aplicación responde en `127.0.0.1:8080` | OK |
| Laptop | El puerto 8080 está cerrado en las IP de la LAN | OK |
| Ambos | El verificador envía `no-store`, `no-referrer` y `nosniff` | OK |
| Ambos | Una referencia inválida responde «no disponible» | OK |
| Ambos | Las páginas del titular exigen sesión (302 o 401) | OK |
| LAN | `https://<IP>/salud` responde y el certificado valida con la CA de la demo | OK |
| LAN | Los puertos 8080 y 80 están cerrados desde la LAN y 8080 también en la laptop | OK |
| LAN | Flujo completo por HTTPS: sesión con cookie `Secure`, QR temporal con URL HTTPS y cotejo correcto | OK |

#### Prueba desde un teléfono

**Con los módulos integrados.** Resultado observado por David el 16/12/2026 a las 18:33 con un Redmi en la misma Wi-Fi, en modo LAN, con el código de `main` (`7de2b93`) y los modos demo apagados. La constancia y el título de EXP-017 se emitieron con el flujo integrado.

| Escaneo con la cámara | Resultado |
|---|---|
| QR estable de la constancia `UREG-CT-2026-0017-V2`, después de emitir el título | «Reemplazado» |
| QR estable del título `1027-2026-EXP-017-V2` | «Emitido» |
| Apertura por HTTPS con la CA de la demo instalada en el teléfono | Sin aviso de seguridad |

La bitácora local registró las consultas públicas. Antes del escaneo, un recorrido automatizado por HTTPS con las nueve cuentas del personal y la graduada completó 48 comprobaciones sin fallos. Cubrió la corrección a la versión 2, la constancia «Vigente» antes de legalizar, el cotejo de ambos documentos con QR temporal, el bloqueo del delegado revocado y la entrega única.

Para el ensayo, vincular las cuentas con anticipación: el acceso admite 20 envíos por IP cada 5 minutos y cada alta usa dos.

**Antes de la integración.** Resultado observado por David el mismo día con el Redmi. Se usó la rama `acceso` (`ffc81de`), con sesión real, Google Authenticator y los documentos de `consulta-demo`.

| Comprobación | Resultado |
|---|---|
| Vincular Google Authenticator con el QR de alta | OK |
| Escanear el QR estable: «Vigente», sin datos personales | OK |
| Escanear el QR temporal y enviar los datos correctos: «Los datos coinciden» | OK |
| Repetir el cotejo con el mismo QR: «Consulta no disponible» | OK |

La bitácora local registró el cotejo correcto y el rechazo del segundo uso.

Si no se monta el modo LAN, la demostración usa el segundo perfil del navegador y así se declara.

## Topología para la exposición

Separar siempre lo que **se probó** de lo que **se diseñó**.

**Lo que se probó (laptop con Compose).** Un contenedor `app` con el monolito Flask y SQLite en un volumen privado. En modo laptop el puerto se publica solo en `127.0.0.1:8080`, así que nadie en la red local llega a la aplicación. En modo LAN, el único puerto expuesto es el 443 del proxy HTTPS y la aplicación vive en una red interna sin salida. Los dos perfiles del navegador representan al titular y al tercero. Authenticator funciona sin red en el teléfono y el servidor valida el TOTP localmente, sin Google ni SNIESE.

**Lo que se diseñó (despliegue institucional, apartado 5.2).** El tercero que escanea el QR llega por Internet al firewall, que hace DNAT de TCP 443 únicamente al portal público en la DMZ (VLAN 20). El portal habla con la aplicación (VLAN 30) por TCP 8443 con TLS mutuo. La aplicación es la única que llega a la base (VLAN 40), a la bóveda (VLAN 50), al servicio de firma (VLAN 60) y a la auditoría (VLAN 70). El personal entra por la VPN al portal interno (VLAN 21) y la API rechaza operaciones de funcionarios que lleguen por el proxy público. Todo el tráfico entre VLAN pasa por el firewall con denegación por defecto.

**Por qué importa para el QR.** El verificador público es la superficie expuesta (riesgo T1190 del README). Por eso responde solo estado mínimo, limita intentos, no recibe la referencia hasta el envío y no tiene ruta hacia los adjuntos. Aunque el portal público se vea comprometido, el firewall no le permite llegar a la base ni a la bóveda.

**Pendiente declarado.** El aislamiento entre VLAN, la VPN y el filtrado solo se demuestran con una maqueta segmentada. En la laptop se prueban roles, rutas y exposición local.

## Limitaciones conocidas

- El límite de intentos vive en memoria: sirve para un proceso. En modo LAN, `CASE36982_PROXY=1` activa `ProxyFix` con un único salto confiable para obtener la IP real del cliente. No activarlo sin proxy delante, porque el cliente podría falsear `X-Forwarded-For`.
- El cotejo es simulado y lo indica en pantalla. La consulta oficial de títulos se ofrece aparte.
