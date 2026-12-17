# Trabajo compartido en el caso 36982

Antes de implementar, lee los apartados 2, 4, 7 y 8 del README. Crea la rama asignada cuando empieces tu módulo. Julio coordina la integración en `main`.

## Estructura del proyecto

| Ubicación | Qué va ahí |
|---|---|
| `app/__init__.py` | Configuración de Flask y registro de Blueprints. |
| `app/routes/` | Un archivo por módulo para recibir solicitudes y devolver páginas o respuestas. |
| `app/services/` | Reglas de negocio por módulo. Crear la carpeta al incorporar el primer servicio. |
| `app/templates/` | HTML. Agrupar las vistas nuevas en una subcarpeta por módulo. Cada vista extiende la `base.html` de su módulo, que hereda `layout.html` (menú por rol, barra superior y avance del trámite). |
| `app/static/ui/` y `app/templates/ui/` | Estilo común en `app.css`, íconos SVG con la macro `icono()` de `iconos.html` y piezas compartidas de la interfaz. |
| `app/db.py` y `app/sql/` | Conexión a SQLite y scripts del esquema. |
| `tests/` y `.github/workflows/ci.yml` | Pruebas de la base y verificación en GitHub Actions. |
| `Dockerfile` y `compose.yaml` | Construcción, arranque local y volumen de datos. |

## Progreso de integración

| Integrante | Rama | Estado en main | Última entrega integrada | Evidencia y siguiente paso |
|---|---|---|---|---|
| Julio | `base-integracion` | Integrado | Arranque, migraciones, bitácora, CI y proveedor común de firma P-256 con pruebas. | [Ejecuciones de CI](https://github.com/SrJCBM/Caso_Certificado_36982/actions/workflows/ci.yml). Doménica y Jordy conectan sus documentos al contrato del README. |
| David | `acceso` | Integrado | Sesión, asignaciones, TOTP, recuperación y adaptadores de identidad. | [PR #4](https://github.com/SrJCBM/Caso_Certificado_36982/pull/4). [QR probado desde un teléfono en la LAN](docs/consulta-qr.md#prueba-desde-un-teléfono) el 16/12/2026 con la constancia y el título emitidos por el flujo integrado. |
| Doménica | `expedientes` | Integrado | Versionado, revisión de Registro, constancia UREG y caducidad conectada a Emisión. | [PR #3](https://github.com/SrJCBM/Caso_Certificado_36982/pull/3). Pruebas de emisión con y sin constancia y reversión ante fallo al crear el QR. |
| Danny | `consulta-qr` | Integrado | QR estable y temporal, proveedores de documentos, presentación unificada y portada ajustada al retiro presencial. | [PR #5](https://github.com/SrJCBM/Caso_Certificado_36982/pull/5). [Verificación desde un teléfono](docs/consulta-qr.md#prueba-desde-un-teléfono) completada por David. |
| Jordy | `emision-retiro` | Integrado | Acta, lote, legalización, entrega y revocación transaccional. TOTP de designación opcional. | [PR #2](https://github.com/SrJCBM/Caso_Certificado_36982/pull/2). [Ensayo integrado](docs/emision-retiro.md#ensayo-con-los-módulos-integrados). |

Quien integra actualiza su fila en el mismo PR o commit. Usar «Integración parcial» si quedan tareas del módulo. Al completar la entrega, marcar «Integrado» y enlazar el PR o indicar la referencia verificable de la integración y el resultado de las pruebas. Actualizar la fila en cada entrega posterior.

## Qué entrega cada integrante

### Julio · Base e integración

**Rama:** `base-integracion`. Archivos compartidos en `app/__init__.py`, `app/db.py`, `app/sql/` y la configuración de Compose.

1. Acordar con el equipo identificadores, estados, tablas y qué módulo modifica cada dato. Recibir e integrar cambios de esquema que conserven la base existente.
2. Preparar EXP-017 para el trámite completo y EXP-018 para probar restricciones de acceso. Mantener el comando de carga repetible.
3. Acordar un registro de auditoría común con usuario, acción, expediente, fecha y resultado. Excluir códigos TOTP, contraseñas, copias de cédulas y referencias privadas de consulta.
4. Registrar los Blueprints, revisar las integraciones y ensayar el caso completo desde Compose.
5. Mantener `app/services/crypto_provider.py` y su contrato en la sección 4.1 del README. Verificar compatibilidad de firmas al integrar cambios de claves o algoritmos.

**Entrega comprobable.** Desde una copia limpia, la aplicación arranca, carga ambos expedientes una sola vez y los conserva tras reiniciar.

### David · Sesión, permisos y Authenticator

**Rama:** `acceso`. Archivos sugeridos en `app/routes/acceso.py`, `app/services/acceso.py` y `app/templates/acceso/`.

1. Implementar cuentas de prueba, contraseñas protegidas, entrada y salida de sesión.
2. Proveer una comprobación reutilizable de rol y acceso al recurso. El graduado accede a su propio caso y el personal a los expedientes que le corresponden.
3. Implementar alta y confirmación de Authenticator con TOTP local, límite de intentos y rechazo de repetición. Mantener las semillas fuera de bitácoras y del repositorio.
4. Entregar a Danny la validación de TOTP para generar el QR temporal y a Doménica y Jordy la comprobación de permisos.

**Entrega comprobable.** Un usuario sin permiso recibe una denegación, el titular de EXP-017 no accede a EXP-018 y un código aceptado no se vuelve a usar.

### Doménica · Expediente y constancia temporal

**Rama:** `expedientes`. Archivos sugeridos en `app/routes/expedientes.py`, `app/services/expedientes.py` y `app/templates/expedientes/`.

1. Crear las pantallas para registrar el informe de Carrera y conformar el expediente desde Secretaría Académica. Usar datos ficticios.
2. Conservar el historial de versiones y las evidencias. Una corrección crea una versión nueva y obliga a revisar de nuevo los datos afectados.
3. Implementar la bandeja para que el Técnico de Registro revise la versión firmada y documente su decisión. Tras una revisión favorable, un firmante UREG habilitado puede emitir la constancia. El acta puede avanzar en paralelo.
4. Usar `obtener_proveedor()` y `serializar_documento()` para firmar versiones del expediente y constancias. Guardar la evidencia con cada versión y comprobar el firmante esperado al verificar. Compartir con Jordy la versión aprobada y con Danny el estado y el resultado de la verificación de la constancia.

**Entrega comprobable.** Un expediente observado deja la constancia pendiente. Aprobar la versión firmada permite emitirla. La aprobación anterior no autoriza una constancia sobre una versión corregida.

### Jordy · Emisión, registro y retiro

**Rama:** `emision-retiro`. Archivos sugeridos en `app/routes/emision.py`, `app/services/emision.py` y `app/templates/emision/`.

1. Usar `obtener_proveedor()` y `serializar_documento()` para firmar el acta, la resolución y el título. Guardar cada evidencia con la versión aprobada y verificar la clave esperada de cada firmante. Compartir el estado y el resultado de la verificación del título con Danny.
2. Separar la preparación y la autorización del lote, simular su registro en SNIESE y conciliar el resultado. Una discrepancia bloquea la legalización del título afectado.
3. Completar la legalización después del registro. Actualizar en la misma transacción la emisión del título y la caducidad de la constancia.
4. Implementar el aviso de disponibilidad y el cierre presencial en matriz. Para retiro delegado, facilitar el formato y registrar solo el resultado del cotejo realizado por Registro. Mantener la autorización y las copias en la vía presencial. Usar referencias ficticias en la demo. Sedes y token de retiro quedan como alternativas de análisis.

**Entrega comprobable.** Un acta incompleta no habilita la autorización. Si el registro falla, la constancia no caduca por ese rechazo. Una autorización revocada bloquea la entrega al tercero.

### Danny · Consulta por QR y exposición

**Rama:** `consulta-qr`. Archivos sugeridos en `app/routes/consulta.py`, `app/services/consulta.py` y `app/templates/consulta/`.

1. Habilitar el QR estable de la constancia y del título. El verificador muestra el estado mínimo con un identificador opaco.
2. Habilitar el QR temporal de cotejo con el TOTP de David. Vincularlo a la versión vigente y controlar caducidad, revocación y uso único.
3. Consultar el estado provisto por Doménica y Jordy. Mantener fuera de la respuesta pública el expediente, las cédulas y los archivos originales.
4. Preparar dos perfiles de navegador para la demostración y explicar la topología institucional de forma separada al montaje local con Compose.

**Entrega comprobable.** El QR estable muestra cuándo la constancia fue reemplazada. De dos solicitudes simultáneas con el mismo QR temporal, solo una puede completar el cotejo.

## Crear una rama y publicar cambios

Desde una copia con el árbol limpio, actualiza `main` y crea la rama de tu módulo. Este ejemplo usa `expedientes`.

```powershell
git switch main
git pull --ff-only origin main
git switch -c expedientes
```

Con el primer commit del módulo listo, publícalo con `git push -u origin expedientes` y abre un PR hacia `main` al completar el trabajo.

## Acuerdos de integración

- Mantén tus rutas y plantillas en los archivos de tu módulo. Registra las rutas como Blueprint y acuerda con Julio su incorporación a `create_app`.
- La CSP no permite `style="..."` ni `<style>` o `<script>` en línea. Usa las clases de `app/static/ui/app.css` y agrega ahí las que falten, sin hojas de estilo por módulo. Ocultar un botón según el rol es solo de interfaz: el servidor sigue validando rol, etapa y separación de funciones.
- Usa `get_db()` para la conexión por solicitud. Entrega a Julio los cambios de esquema que requiera tu módulo. Conserva los datos existentes al integrar.
- Propón una migración nueva con una sentencia SQL por archivo. Julio registra los archivos en orden dentro de `MIGRATIONS` en `app/db.py`. Los cambios sobre bases existentes se hacen con migraciones nuevas.
- Usa `registrar_evento` de `app/services/auditoria.py` dentro de la misma transacción que el cambio. Pasa el identificador interno del actor, una acción fija del módulo, el ID de expediente cuando corresponda y un resultado (`exito`, `denegado` o `error`).
- Acuerda primero los límites entre módulos. David define la identidad de sesión y la validación TOTP con Danny. Doménica comparte firma y verificación con Jordy. Jordy comparte consulta de estado y vigencia con Danny.
- Usa EXP-017 y EXP-018 con datos ficticios. Guarda claves, semillas TOTP y archivos privados fuera del repositorio. Mantén las rutas de expedientes detrás de autorización.
- Abre un PR hacia `main` con instrucciones para probarlo y el resultado observado. David y Danny se revisan entre sí. Doménica y Jordy hacen lo mismo. Julio revisa el esquema y coordina la fusión.
- Ejecuta `python -m unittest discover -s tests -v` con las dependencias instaladas. La [CI](https://github.com/SrJCBM/Caso_Certificado_36982/actions/workflows/ci.yml) también comprueba el arranque con Compose y la carga de los datos de prueba.
- Si tu código depende de una rama pendiente, acuerda la interfaz y prueba tu módulo con datos de prueba. Al integrar, comprueba el flujo con la implementación real de los demás módulos.

Orden de integración propuesto. Julio y David dejan listo el arranque y el acceso. Doménica incorpora el expediente y la constancia. Jordy integra esos datos con el acta, registro, legalización y retiro. Danny puede avanzar en paralelo con respuestas de prueba y conectar luego los estados de los documentos y el TOTP.
