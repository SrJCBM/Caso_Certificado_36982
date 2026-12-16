# Sesión, permisos y Authenticator

Responsable: David · rama `acceso`. Implementa los apartados 3.2, 4.1 y 4.2 del README, y las medidas MED-01 y MED-02 de la matriz de seguridad en lo que corresponde a este módulo.

## Probarlo

```powershell
$env:CASE36982_CONSULTA_DEMO = "1"
docker compose up --build --wait
docker compose exec app flask --app app cargar-demo
docker compose exec app flask --app app acceso-demo
docker compose exec app flask --app app consulta-demo
```

`acceso-demo` crea las cuentas que falten y muestra sus contraseñas **una sola vez**. Abrir `http://127.0.0.1:8080/acceso/entrar`. Si se pierde una contraseña o el teléfono sin códigos de recuperación, verificar la identidad y ejecutar `flask --app app acceso-restablecer USUARIO`.

| Usuario | Rol en el código | Expediente |
|---|---|---|
| `ana.quishpe` | `graduado` (`ALU-DEMO-017`) | EXP-017, propio |
| `luis.andrade` | `graduado` (`ALU-DEMO-018`) | EXP-018, propio |
| `carrera-demo` | `director_carrera` | EXP-017 |
| `secretaria-demo` | `secretario_academico` | EXP-017 |
| `registro-demo` | `tecnico_registro` | EXP-017 |
| `ureg-demo` | `firmante_ureg` | EXP-017 |
| `dir-ureg-01` | `director_registro` | EXP-017 |
| `dir-dept-01` | `director_departamento` | EXP-017 |
| `sec-gen-01`, `vicerrec-01`, `rector-01` | `secretaria_general`, `vicerrectorado`, `rectorado` | EXP-017 |

Una base nueva genera nueve cuentas de personal y dos de graduados. Para revisar el expediente, preparar y cargar el lote, confirmar custodia y registrar la entrega, usa `registro-demo`. La autorización del lote corresponde por separado a `dir-ureg-01`. Las cuentas de pruebas creadas en una base anterior conservan su historial. Para ensayar con el nuevo conjunto, usa una instancia de Compose con volúmenes nuevos.

Las referencias y las claves de firma coinciden con las que crean `expedientes-demo` y `emision-demo`.

## Contratos registrados en `app.extensions`

| Clave | Consume | Comportamiento |
|---|---|---|
| `consulta.identidad` | Danny | Referencia del graduado con sesión. |
| `consulta.totp` | Danny y Jordy | Valida y reserva el intervalo sin confirmar. |
| `expedientes.actor` | Doménica | Actor de la sesión completa, con `ref`, `roles` y `nombre`. |
| `expedientes.autorizar` | Doménica | Asignación vigente del expediente. |
| `emision.actor_actual` | Jordy | El mismo actor, con `actor_ref`, `rol` y `clave_id`. |
| `emision.autorizar` | Jordy | `PERMISOS_POR_ACCION` de emisión más la asignación del expediente. |

## Usarlo desde otro módulo

```python
from app.services.acceso import autorizar, requiere, usuario_actual, validar_totp

@bp.get("/expedientes/<expediente_id>")
@requiere("director_carrera", "tecnico_registro")   # debajo de la ruta
def ver(expediente_id):
    actor = usuario_actual()["ref"]                 # para auditoría y clave_id de firma
```

- El parámetro de la ruta **debe llamarse `expediente_id`**. Con otro nombre solo se comprueba el rol.
- Si la URL trae el ID de un acta, título o lote, buscar su expediente y llamar a `autorizar("rol", expediente_id=...)` antes de abrir la transacción.
- Sin sesión responde 401 con el formulario de entrada. Sin permiso responde 403, igual para un expediente ajeno y uno inexistente, y lo anota en la bitácora.
- La clave de firma de la cuenta está en `usuario_actual()["clave_id"]`.
- **Etapa y separación de funciones** las comprueba el módulo que guarda el estado. Para que quien prepara un lote no lo autorice, comparar `usuario_actual()["ref"]` con el autor guardado.
- **TOTP opcional al designar a quien retira (Jordy).** Si se activa el requisito en la configuración de Emisión, dentro de la transacción de la designación, llamar a `validar_totp(ref, codigo)`. Si devuelve `False`, no designar, pero **confirmar** la transacción para conservar el conteo de fallos. Lanzar la excepción dentro de `with connection:` lo revierte.
- Los formularios incluyen `<input type="hidden" name="csrf" value="{{ consulta_csrf() }}">` y la ruta llama a `_verificar_csrf()` de `app/routes/consulta.py`.

## Integrar con `expedientes` y `emision-retiro`

Ensayado el 16/12/2026 en una copia local con las ramas `expedientes` (9e125c2) y `emision-retiro` (8247f8f): 96 pruebas correctas tras los ajustes siguientes.

1. En `create_app`, llamar a `acceso.init_app(app)` antes que a los demás módulos.
2. En `MIGRATIONS`, conservar las de todas las ramas. El orden queda fijo con la primera fusión. Una base creada en otra rama tiene otra numeración: borrar el volumen de prueba con `docker compose down -v`.
3. Las pruebas de cada módulo usan actores sin cuenta. Después de crear la aplicación, retirar `expedientes.autorizar` o `emision.autorizar` de `app.extensions`. En las pruebas del modo demo, asignar también `actor_demo` o `_actor_demo`.
4. Dejar `CASE36982_EXPEDIENTES_DEMO` y `CASE36982_EMISION_DEMO` en 0. La sesión real reemplaza sus selectores de actor sin contraseña. Los comandos `expedientes-demo` y `emision-demo` siguen disponibles para crear las claves.

Emisión filtra el panel por asignación y conserva el conteo de fallos de TOTP cuando se habilita el refuerzo para la designación. El flag inicial del retiro delegado está desactivado. El QR se [probó desde un teléfono en la LAN](consulta-qr.md#prueba-desde-un-teléfono) el 16/12/2026.

## Decisiones de seguridad

| Control | Implementación |
|---|---|
| Contraseñas | Argon2id, 64 MiB, 3 iteraciones, 4 carriles y sal única. |
| Sesión | Token de 256 bits. La base guarda su SHA-256. Cookie `HttpOnly` y `SameSite=Lax`, con `Secure` detrás del proxy HTTPS. Salir la invalida en el servidor. |
| Caducidad | Inactividad de 15 min para personal y 30 min para graduados. Máximo 8 horas. |
| Segundo factor | El personal lo presenta al entrar. El graduado, al compartir un QR temporal. Seis dígitos, 30 s y un intervalo de tolerancia. |
| Repetición | El último intervalo usado se guarda en la base con una actualización condicional, en la misma transacción que la operación. |
| Fuerza bruta | 5 fallos bloquean la cuenta 15 min. 20 envíos por origen cada 5 min. Mensaje genérico. |
| Semillas | Cifradas con Fernet. La clave vive en `acceso.key`, en el volumen `claves` de Compose, separado de la base. |
| Recuperación | 8 códigos de un solo uso, guardados como SHA-256. Usar uno retira el teléfono anterior y cierra las sesiones. |

No se agregaron dependencias: Argon2id, TOTP y Fernet vienen en `cryptography`.

## Limitaciones conocidas

- El primer teléfono del personal se vincula solo con la contraseña. En producción, entregar un código de activación en persona.
- El bloqueo por cuenta permite que un tercero bloquee a alguien 15 minutos. El límite por origen lo reduce.
- El límite por origen vive en memoria y sirve para un solo proceso. El bloqueo por cuenta sí persiste.
- TOTP no resiste phishing. Para firmantes, evaluar llaves de seguridad.
- Si se pierde `acceso.key`, las semillas no se pueden descifrar y hay que restablecer las cuentas. Excluirla del ZIP de entrega.
