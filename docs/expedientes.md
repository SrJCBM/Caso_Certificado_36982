# Módulo de expediente y constancia temporal

Responsable: Doménica · rama `expedientes`. Implementa la ruta de validación del apartado 2.1 del README: el informe de Carrera, la conformación por Secretaría Académica, la revisión del Técnico de Registro y la constancia temporal de UREG. Aplica los contratos «Firmar validación» y «Autorizar constancia temporal» del apartado 4, y el proveedor común de firmas del 4.1.

## Qué hay en el código

| Archivo | Función |
|---|---|
| `app/services/expedientes.py` | Reglas: versiones inmutables, respaldos PDF con huella SHA-256, firmas por rol, revisión, constancia y contratos con emisión y consulta. |
| `app/routes/expedientes.py` | Bandeja del personal (`/expedientes/`), detalle con historial, informe de Carrera y acciones de cada rol. |
| `app/services/expedientes_demo.py` | Personal ficticio y claves de prueba mientras se integra acceso. Solo con `CASE36982_EXPEDIENTES_DEMO=1`. |
| `app/sql/expediente_*.sql` y `app/sql/constancias.sql` | Cuatro migraciones, con una sentencia por archivo, registradas en `app/db.py`. |
| `tests/test_expedientes.py` | Flujo completo, controles de integridad y permisos, contratos y rutas HTTP. |
| `docs/ejemplos/record-ficticio-EXP-017.pdf` | Respaldo ficticio para la demostración. |

## Contratos con los demás módulos

| Clave en `app.extensions` | Dirección | Firma y condición |
|---|---|---|
| `expedientes.actor` | Consume de David | `f() -> Actor \| None`. Identidad y roles (`carrera`, `secretaria`, `registro`, `ureg`) tomados de la sesión. |
| `expedientes.autorizar` | Consume de David (opcional) | `f(actor, accion, expediente_id) -> bool`. Asignación del expediente. Sin él solo se comprueba el rol. |
| `consulta.proveedores["constancia"]` | Provee a Danny | `f(documento_ref) -> DocumentoConsultable \| None`. Revalida la firma UREG y el vínculo con la versión en cada lectura. |
| `emision.expediente_aprobado` | Provee a Jordy | `f(expediente_id) -> ExpedienteAprobado \| None`. Versión vigente con revisión favorable. `fecha_expediente_completo` es el día de esa revisión en hora de Ecuador. Una versión alterada llega con `firma_valida=False`. |
| `emision.caducar_constancia` | Provee a Jordy | `f(expediente_id, version, titulo_ref) -> bool`. Corre en la transacción que emite el título. `False` si el título es de otra versión. `True` si no hay constancia que caducar. |

## Qué se firma

- **Versión del expediente.** Carrera, Secretaría y Registro firman cada uno con su propia clave un documento con tipo, expediente, versión, huella de la versión, rol, firmante, decisión, motivo y fecha. La huella cubre el contenido con los nombres y huellas de los respaldos.
- **Constancia.** UREG firma el ID de la constancia, el expediente, la versión, su huella, la referencia a la revisión de Registro y su huella, el titular, el programa, el emisor y la fecha.
- **Verificación.** Cada firma se comprueba con `verificar()` y además se exige que la clave pertenezca a la persona y al rol esperados (`expediente_claves`). Una firma válida con la clave de otra persona no se acepta.

## Reglas de seguridad implementadas

- Se deniega por defecto y cada intento rechazado queda en la bitácora. Cada cambio se guarda en la misma transacción que su evento.
- Cada firma de una versión corresponde a una persona distinta. Quien firmó el expediente o la revisión no puede emitir la constancia.
- Una corrección crea una versión nueva con motivo, muestra los datos que cambiaron, exige firmar y revisar otra vez y anula la constancia emitida. Si el título ya reemplazó la constancia, la corrección se rechaza.
- Si la copia o un respaldo se alteran después de la firma, se bloquean la revisión y la emisión. El verificador QR no valida una constancia alterada.
- Los respaldos se aceptan solo en PDF, de hasta 2 MB cada uno y como máximo cinco por versión. Se guardan por contenido fuera de la carpeta pública y no hay ruta de descarga.
- La emisión es idempotente por versión: dos solicitudes simultáneas dejan una sola constancia. Una pantalla desactualizada no sobrescribe una versión nueva.
- Los formularios usan CSRF. Las respuestas incluyen `no-store`, `nosniff` y CSP.

## Ensayo local en modo demo

```powershell
$env:CASE36982_EXPEDIENTES_DEMO = "1"
.\.venv\Scripts\python.exe -m flask --app app cargar-demo
.\.venv\Scripts\python.exe -m flask --app app expedientes-demo
.\.venv\Scripts\python.exe -m flask --app app run --port 8080
```

Abrir `http://127.0.0.1:8080/expedientes/` y elegir una persona ficticia. Recorrido con EXP-017:

1. **Carrera** registra el informe y adjunta `docs/ejemplos/record-ficticio-EXP-017.pdf`.
2. **Secretaría Académica** conforma la versión 1.
3. **Registro** la observa con un motivo. **UREG** intenta emitir y la constancia queda pendiente.
4. **Carrera** corrige. La versión 2 muestra los cambios y la versión 1 queda en el historial con sus firmas.
5. **Secretaría** conforma y **Registro** aprueba la versión 2. **UREG** emite la constancia.
6. En el detalle, «verificar estado» abre el QR estable. Hasta integrar emisión, `flask --app app expedientes-demo-reemplazar EXP-017` simula el título y el verificador muestra «reemplazado».

Para rotar una clave, crea una nueva y habilítala para la misma persona y rol. Las firmas anteriores siguen verificando.

```powershell
.\.venv\Scripts\python.exe -m flask --app app crear-clave-firma-demo ureg-demo-2
.\.venv\Scripts\python.exe -m flask --app app expedientes-habilitar-firmante ureg-demo ureg ureg-demo-2
```

Pruebas: `.\.venv\Scripts\python.exe -m unittest discover -s tests -v`.

## Limitaciones conocidas

- La identidad del personal es provisional hasta integrar el módulo de acceso.
- Los respaldos se guardan sin cifrar en el volumen de datos. El cifrado AES-256-GCM en reposo del apartado 4.1 queda pendiente.
- No hay visor de respaldos: Registro comprueba la huella y la integridad, no el contenido del PDF.
- Si el título se emite sin que se haya emitido constancia, este módulo no se entera y una corrección posterior no se bloquea. Falta acordar con emisión una consulta de título emitido.
