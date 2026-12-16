# Módulo de emisión, registro SNIESE simulado, legalización y retiro

Responsable: Jordy · rama `emision-retiro`. Implementa los apartados 2.1 (acta y resolución), 2.2 (lote SNIESE, conciliación, legalización, custodia y retiro presencial en Matriz) y 4.1 (uso de `crypto_provider.py`).

## Qué hay en el código

| Archivo | Función |
|---|---|
| `app/services/emision.py` | Reglas de negocio: acta (3 firmas), resolución única, lote SNIESE con huella SHA-256, conciliación, legalización en 4 instancias, traspasos, caducidad atómica de constancia, retiro personal/delegado y proveedor de títulos para QR. |
| `app/routes/emision.py` | Panel de personal (`/emision`), portal de retiro del graduado (`/emision/retiro`) y formato imprimible (`/emision/formato-autorizacion`). |
| `app/services/emision_demo.py` | Respaldos provisionales mientras se integran `acceso` y `expedientes`. Apagado por defecto; se activa solo con `CASE36982_EMISION_DEMO=1`. |
| `app/sql/emision_*.sql` | 10 migraciones (una sentencia SQL por archivo) registradas en `app/db.py`. |
| `tests/test_emision.py` | Pruebas unitarias y de integración HTTP cubriendo integridad, separación de funciones, conciliación SNIESE, atomicidad y retiro. |

## Contratos con los demás módulos (`app.extensions`)

| Clave | Dirección | Firma y condición |
|---|---|---|
| `consulta.proveedores["titulo"]` | **Provee a Danny** | Registrado automáticamente en `create_app`. Revalida firmas P-256 de acta, resolución y legalización en cada lectura. |
| `consulta.registrar_documento` | **Consume de Danny** | Se llama dentro de la misma transacción `BEGIN IMMEDIATE` al completar la 4.ª legalización (`rectorado`). |
| `emision.actor_actual` | **Consume de David** | `f() -> emision.Actor \| None`. Obtiene identidad, rol y `clave_id` desde la sesión del servidor. |
| `emision.autorizar` | **Consume de David** | `f(actor, accion, expediente_id=None) -> bool`. Si no está registrado, aplica la matriz de permisos del README 3.2. |
| `consulta.totp` | **Consume de David** | La designación exige TOTP válido de un solo uso únicamente si se activa `CASE36982_EMISION_EXIGIR_TOTP_DELEGADO=1`. El valor de la demo es `0`. |
| `emision.expediente_aprobado` | **Consume de Doménica** | Registrado por `expedientes.init_app` (`expediente_para_emision`) en PR #3 con la forma exacta de `ExpedienteAprobado`. |
| `emision.caducar_constancia` | **Consume de Doménica** | Registrado por `expedientes.init_app` (`caducar_constancia_por_titulo`) en PR #3; corre en la misma transacción de emisión, rechaza versión distinta y permite omitir constancia si no existía. |

## Controles de seguridad cubiertos (Matriz de Seguridad)

- **S06 / MED-02:** separación de funciones en servidor y en restricciones `CHECK` de SQLite (quien prepara el lote no puede autorizarlo; quien autoriza no puede cargarlo, aunque acumule roles).
- **S07 / MED-03:** todas las firmas usan `obtener_proveedor()` y `serializar_documento()` de `app/services/crypto_provider.py`; cualquier edición directa en SQLite hace fallar la verificación y bloquea emisión/QR.
- **S09 / MED-03:** restricciones `UNIQUE (expediente_id, version)`, resolución idempotente e invalidación de versiones sustituidas sin borrar historial ni firmas.
- **S13, S14, S15 / MED-05:** huella SHA-256 del archivo de lote verificada antes de cargar, conciliación obligatoria (detecta títulos ajenos, alterados o faltantes y bloquea legalización), registro de ambas fechas de plazo de 45 días (CES Art. 85 y ESPE) y reintento sin caducar constancia.
- **S19 / MED-05:** emisión del título, caducidad de constancia y alta del código QR estable en una sola transacción atómica.
- **S21, S22, S23, S24 / MED-06, MED-13:** cadena de traspasos físicos en 4 instancias + custodia en Matriz, aviso genérico único sin datos académicos ni cédulas, formato descargable sin carga de copias de cédulas en el portal, revocación inmediata en ventanilla y entrega única por título.

## Criterio para la exposición y la matriz

La propuesta inicial de TOTP para toda designación en la [matriz](Matriz_Seguridad_Caso_36982.xlsx), hojas `0_Lectura`, `5_Riesgos_Seguridad` (S21), `8_Tratamiento` (MED-01) y `9_Proporcionalidad`, queda como refuerzo opcional. Para explicar S21 en la exposición, mostrar la sesión del graduado, el formato con firma original y el cotejo presencial de la cédula en Matriz. El portal registra el resultado sin almacenar copias. S22 se comprueba mostrando que una autorización revocada bloquea la entrega y que una vigente solo se consume una vez. El TOTP del personal y el del QR temporal siguen activos en sus respectivos flujos.

## Ensayo con los módulos integrados

Con Docker Compose, usa datos ficticios e inicia sesión con las cuentas que imprime `acceso-demo`. Guarda esas contraseñas en privado. Los dos comandos siguientes de preparación crean claves de firma de prueba. El expediente de demostración se conforma desde la bandeja de Expedientes.

```powershell
docker compose up --build --wait
docker compose exec app flask --app app cargar-demo
docker compose exec app flask --app app acceso-demo
docker compose exec app flask --app app expedientes-demo
docker compose exec app flask --app app emision-demo
```

Usa `registro-demo` para revisar, preparar, cargar, confirmar custodia y atender el retiro. `dir-ureg-01` conserva la autorización independiente del lote. Este recorrido usa nueve cuentas de personal a lo largo de todas sus etapas. La [propuesta de cuatro roles operativos](../README.md#12-simplificación-del-ensayo-y-propuesta-institucional) y la legalización por promoción requieren validación institucional. En el recorrido normal, comprueba el QR estable tras legalizar y registra una entrega. En el recorrido bloqueado, revoca la autorización antes de intentar la entrega. El QR se [probó desde un teléfono en la LAN](consulta-qr.md#prueba-desde-un-teléfono) el 16/12/2026.

## Ensayo de Emisión en una copia aislada

```powershell
$env:CASE36982_EMISION_DEMO = "1"
.\.venv\Scripts\python.exe -m flask --app app cargar-demo
.\.venv\Scripts\python.exe -m flask --app app emision-demo
.\.venv\Scripts\python.exe -m flask --app app run --port 8080
```

Luego abrir `http://127.0.0.1:8080/emision`. Para ejecutar toda la batería de pruebas:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```
