# Caso 36982 · Certificación universitaria de tercer nivel en Ecuador

**Pregunta de diseño.** ¿Cómo puede una persona graduada que vive fuera de la ciudad acreditar su situación académica sin viajar para consultar el trámite, mientras la universidad comprueba que nadie cambió los datos aprobados?

Esta guía organiza el análisis de cinco integrantes. Los diagramas son propuestas editables en Mermaid. Para empezar, abran la vista previa de Markdown y recorran el caso ficticio **EXP-017**. En cada paso identifiquen quién actúa, qué dato necesita, qué evidencia deja y qué sucede si algo falla.

## Base compartida para desarrollar

Se usa Flask con SQLite. La carpeta `app/` agrupa las rutas, las plantillas y los archivos SQL. La base incluye una página inicial, la ruta `/salud` y el comando para cargar EXP-017 y EXP-018. Las tareas y pruebas de cada integrante están en [CONTRIBUTING.md](CONTRIBUTING.md).

```powershell
docker compose up --build --wait
docker compose exec app flask --app app cargar-demo
Invoke-RestMethod http://127.0.0.1:8080/salud
```

Abre [la página de inicio](http://127.0.0.1:8080/) desde el equipo que ejecuta Docker. Para desarrollar con Python local, crea un entorno virtual e instala `requirements.txt`.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m flask --app app cargar-demo
.\.venv\Scripts\python.exe -m flask --app app run --port 8080
```

## Verificación de la base

Después de instalar las dependencias, ejecuta `python -m unittest discover -s tests -v`. La [CI](https://github.com/SrJCBM/Caso_Certificado_36982/actions/workflows/ci.yml) ejecuta las pruebas y comprueba Compose en los PR hacia `main` y en los pushes a esa rama. Las migraciones SQLite conservan la base anterior. La bitácora interna usa la misma transacción que la operación que la registra. Consulta el [progreso por integrante](CONTRIBUTING.md#progreso-de-integración).

## 1. Delimitar el trámite antes de dibujarlo

| Documento | Responsable | Finalidad en el modelo | Respaldo |
|---|---|---|---|
| Expediente académico | Director de carrera | Informar y firmar el cumplimiento académico. Secretaría Académica conforma el expediente y registra el grado en el sistema académico. | Art. 41: Carrera informa el cumplimiento académico. La firma electrónica es decisión del equipo. |
| Constancia temporal | Unidad de Registro (UREG) en la demo | Revisar la versión firmada del expediente y emitir cuando se acredita el cumplimiento académico y administrativo. La autorización queda ligada a esa versión. | La ESPE atribuye las certificaciones académicas a UREG. El prototipo adapta ese respaldo al caso. |
| Acta consolidada de finalización de estudios | La elabora el Secretario Académico. La suscriben el Director de la Unidad de Registro, el Director de carrera y el Secretario Académico. | Formalizar la finalización de estudios e iniciar el plazo de registro. La Unidad de Registro estandariza su contenido y la custodia. | Art. 43. |
| Portafolio para titulación | Secretario Académico, con la Unidad de Registro | Reunir el récord, el acta y los requisitos en los tres días siguientes a la emisión del acta. | Arts. 43 y 44. |
| Resolución de autorización | Director de departamento | Revisar las firmas, el acta y la versión, y autorizar la emisión con un ID único, sin cargar documentos. | Enunciado del caso. No consta en los arts. 41 a 45. |
| Título universitario | Registro, Secretaría General, Vicerrectorado de Docencia y Rectorado | Legalizar el título de grado después de su registro e impresión. | Procedimiento ESPE de 2023, actividad 23. Confirmar su aplicación actual. |
| Registro SNIESE y entrega | Unidad de Registro | Preparar y autorizar el registro por separado, confirmar la carga, custodiar y entregar en matriz con constancia de recepción. | Procedimiento ESPE de 2023, actividades 19 a 27. Matriz es el alcance comunicado para el caso. |
| Autorización de retiro por tercero | El graduado completa y firma el formato. Registro coteja la documentación en ventanilla. | Identificar a la persona autorizada y el título que puede retirar. El portal puede facilitar el formato y consultar el estado. | Trámite presencial y autorización según el procedimiento de la ESPE. |

Los artículos citados corresponden al [Reglamento Interno de Régimen Académico y de Estudiantes de la ESPE, resolución ESPE-HCU-RES-2024-059](https://usgn.espe.edu.ec/wp-content/uploads/2024/07/OR-2024-059-RRA-CODIFICADO.pdf). Para el orden operativo y las instancias de legalización de grado se consultó el [procedimiento de titulación ESPE de 2023, pp. 11–13](https://seguridad-ugt.espe.edu.ec/wp-content/uploads/2023/08/2023_uarg_prc_titulacion.pdf#page=11). Para el retiro por terceros se consultaron las [preguntas frecuentes de la ESPE](https://www.espe.edu.ec/preguntas-frecuentes/).

**Plazo comprobado.** El [Reglamento de Régimen Académico del CES, art. 85, p. 24](https://www.ces.gob.ec/wp-content/uploads/2025/05/Reglamento-de-Regimen-Academico.pdf#page=24) fija un término máximo de **45 días desde la emisión del acta consolidada** para que la IES registre el título en el SNIESE antes de la entrega. La [orientación de SENESCYT sobre títulos nacionales](https://siau.senescyt.gob.ec/preguntas-frecuentes/preguntas-frecuentes-registro-de-titulos/) atribuye el ingreso a la IES y resume el inicio como graduación. Registrar ambas fechas por separado y validar el cómputo con Secretaría.

La aprobación de la constancia se resuelve dentro del prototipo con la revisión del expediente. El registro en SNIESE sigue su propio trámite. Si el título ya está registrado y legalizado, se omite la constancia.

### 1.1. Constancia temporal y decisiones institucionales

**Decisión para implementar.** Secretaría Académica conforma el expediente. El Técnico de Registro coteja la documentación y UREG emite la constancia si la versión firmada acredita el cumplimiento académico y administrativo. La revisión observada deja la constancia pendiente. Bienestar figuraba como emisor en el enunciado. El prototipo asigna esa función a Registro para alinearse con las fuentes de la ESPE. La información pública no identifica qué cargo firma esa certificación específica dentro de UREG, por lo que se simula con un usuario de Registro habilitado. [Procedimiento de titulación ESPE, actividad 18](https://seguridad-ugt.espe.edu.ec/wp-content/uploads/2023/08/2023_uarg_prc_titulacion.pdf#page=11) · [Preguntas frecuentes de la ESPE](https://www.espe.edu.ec/preguntas-frecuentes/).

La ESPE describe el certificado institucional como una acreditación de requisitos completos mientras el título está en legalización e impresión. Para mostrar el flujo del caso, la demo habilita la constancia después de aprobar la revisión y antes de que terminen el registro y la legalización. Ese momento y la caducidad son reglas del prototipo. [Preguntas frecuentes de la ESPE](https://www.espe.edu.ec/preguntas-frecuentes/).

- **Acta consolidada.** La demo modela las tres suscripciones institucionales atribuidas al art. 43 del reglamento de 2024. La actividad 14 del procedimiento de 2023 incluye además la firma del estudiante. Confirmar con Registro cómo se aplica hoy esa firma. [Procedimiento ESPE, p. 11](https://seguridad-ugt.espe.edu.ec/wp-content/uploads/2023/08/2023_uarg_prc_titulacion.pdf#page=11).
- **Departamento.** La resolución con ID único se conserva como requisito del caso. Su atribución institucional sigue pendiente de confirmación.
- **Comprobador independiente.** El enunciado original incluye un rol humano. Confirmar con el docente si debe mantenerse. Si se exige, incorporarlo como revisión asignada y firmada antes de la autorización de Departamento, con acceso al visor y sin descarga de originales. La revisión del expediente y el cotejo externo por QR son controles distintos.
- **Caducidad.** El caso indica que la constancia caduca con la emisión. Para la demo, emitir significa que el registro está confirmado y que la legalización terminó. Confirmar con el docente y Registro el hito institucional exacto.
- **Retiro delegado y TOTP.** La configuración inicial usa sesión del graduado para registrar la designación y cotejo presencial en Matriz para entregar. TOTP se mantiene para el personal al entrar y para el graduado al compartir un QR temporal. Solo se exige en la designación si la instalación activa `CASE36982_EMISION_EXIGIR_TOTP_DELEGADO=1`. Esta decisión actualiza el alcance de S21 y MED-01 descrito en la [guía de emisión](docs/emision-retiro.md#criterio-para-la-exposición-y-la-matriz).
- **Punto de entrega.** La demo usa matriz como alcance acordado. Habilitar sedes o extensiones es una ampliación sujeta a confirmar qué oficinas de la ESPE pueden entregar y custodiar títulos. Un token de retiro también queda como alternativa de análisis y requeriría aprobación institucional antes de sustituir la autorización firmada.
- **Cómputo del registro.** Usar la fecha de emisión del acta para la regla del art. 85 del CES. Registrar aparte cuándo se completó el expediente, que es el hito usado en la explicación pública de la ESPE. [Preguntas frecuentes de la ESPE](https://www.espe.edu.ec/preguntas-frecuentes/).

### 1.2. Simplificación del ensayo y propuesta institucional

La [demo integrada](docs/emision-retiro.md#ensayo-con-los-módulos-integrados) prepara **nueve cuentas de personal y dos de graduados** sobre una base nueva. El Técnico de Registro usa una sola cuenta para revisar expedientes, preparar y cargar el lote, registrar la custodia y atender el retiro en Matriz. El Director de Registro autoriza el lote con su propia cuenta. Se conservan la autorización independiente, la huella del lote y la conciliación por título (S06, S13–S15).

La propuesta institucional concentra la operación digital en **cuatro roles** (Dirección de Carrera, Secretaría Académica, Técnico de Registro y Dirección de Registro). Las autoridades que legalizan y el cotejo presencial en Matriz siguen formando parte del trámite. Antes de aplicar la propuesta se requiere validar estas decisiones con la ESPE.

| Cambio propuesto | Control y condición de aceptación |
|---|---|
| UREG puede automatizar la constancia tras las tres firmas del acta. | Exigir revisión favorable, firmas válidas y la misma versión aprobada del expediente. Confirmar con UREG la autoridad que emite y el momento habilitante. Una revisión observada, un cambio de versión o una firma inválida deben bloquear la emisión. La simulación actual conserva al firmante de UREG. [Preguntas frecuentes de la ESPE](https://www.espe.edu.ec/preguntas-frecuentes/). |
| Evaluar el retiro de la resolución de Departamento en producción. | La resolución sigue en la demo por el enunciado. Documentar con Secretaría y Registro qué control institucional autoriza la emisión y conserva la trazabilidad antes de retirar ese paso. [Normativa interna de la ESPE](https://usgn.espe.edu.ec/base-legal-normas-internas/). |
| Tramitar la legalización por lote de promoción. | Cada autoridad conserva su identidad y suscripción. Un manifiesto firmado fija los títulos y sus versiones, y deja evidencia y excepciones por título. Validar si se puede reutilizar evidencia de Registro sin omitir una firma física exigida. S07, S19 y S23 siguen siendo criterios de aceptación. [Procedimiento de titulación ESPE, pp. 12–13](https://seguridad-ugt.espe.edu.ec/wp-content/uploads/2023/08/2023_uarg_prc_titulacion.pdf#page=12). |
| Conservar el retiro presencial en Matriz. | Cotejar autorización vigente e identidad, consumir la autorización y registrar la entrega una sola vez. Mantener el aviso genérico y la consulta previamente al traslado. Matriz es el alcance del caso. S21–S24 protegen el retiro. |

Para evaluar la acumulación de funciones en una cuenta técnica, comprobar asignación por expediente, MFA del personal y auditoría individual ([MITRE T1078](https://attack.mitre.org/techniques/T1078/) y [M1032](https://attack.mitre.org/mitigations/M1032/)). Para evaluar el lote, comprobar huella, firmas y conciliación por versión antes de continuar ([MITRE T1565.001](https://attack.mitre.org/techniques/T1565/001/)). El art. 85 del CES mantiene el registro previo a la entrega y el término desde el acta. [Reglamento de Régimen Académico del CES, p. 24](https://www.ces.gob.ec/wp-content/uploads/2025/05/Reglamento-de-Regimen-Academico.pdf#page=24).

### Primera reunión del equipo

1. Pedir a Secretaría un trámite anonimizado y reconstruir el proceso actual por responsable. Anotar esperas, viajes, correcciones, documentos repetidos y fecha de cada hito. No inventar una duración inicial.
2. Acordar qué puede resolverse a distancia. Proponer precarga desde la fuente académica, una bandeja por responsable y avisos sin datos académicos que remitan al portal.
3. Medir por separado el tiempo hasta la constancia, hasta el acta, hasta el título y hasta el registro. Comparar mediana, percentil 90, viajes por expediente y porcentaje de devoluciones antes y después del piloto. Registrar también intentos de emisión con evidencia inválida.
4. Usar solo datos ficticios. Mantener una lista de decisiones con responsable, fuente, fecha y estado.

El [plan de desarrollo para cinco personas](#8-plan-de-desarrollo) asigna responsables, dependencias y horarios de integración.

## 2. Diagramas de flujo

### 2.1. Tramitación y validación institucional

La ruta principal va desde el informe de Carrera hasta la revisión y autorización del lote de Registro. En paralelo al acta, Registro revisa la versión firmada y habilita la constancia del prototipo si acredita el cumplimiento completo. La autorización queda ligada a esa versión y habilita únicamente la constancia.

```mermaid
flowchart TD
  A["Carrera verifica cumplimiento y firma el informe"] --> B["Secretaría Académica conforma el expediente versionado"]
  B --> ACT["Secretaría Académica elabora el acta"]
  ACT --> C{"¿Acta con suscripciones requeridas y datos correctos?"}
  C -->|Error de datos| A
  C -->|Firmas pendientes| D["Completar suscripciones sobre la misma versión"]
  D --> C
  C -->|Sí| E["Registro custodia el acta e inicia el cómputo de 45 días"]
  B --> W["Técnico de Registro coteja la versión firmada del expediente y sus respaldos"]
  W --> X{"¿Se aprueba el expediente para la constancia?"}
  X -->|Sí| Y["UREG emite y firma la constancia temporal"]
  X -->|No| Z["Registrar observación y mantener la constancia pendiente"]
  E --> F["Departamento revisa y firma la resolución con ID único"]
  F --> G["Técnico de Registro verifica el expediente y prepara el lote"]
  G --> H{"¿Director de Registro autoriza el lote?"}
  H -->|No| I["Devolver con motivo y conservar el historial"]
  I --> G
  H -->|Sí| J(["Continúa en 2.2"])
```

Carrera informa el cumplimiento y Secretaría conforma el expediente. El acta vincula las suscripciones a una versión. Departamento conserva la autorización del caso mediante una plantilla controlada. Registro distingue al técnico que prepara la carga del director que la autoriza. Si se corrigen datos del expediente, el trámite vuelve a Carrera o Secretaría y se invalidan las aprobaciones que dependan de la versión sustituida.

### 2.2. Registro, legalización, vigencia y retiro en matriz

El procedimiento de grado de 2023 sitúa el registro antes de la impresión y legalización. Enumera cuatro instancias para legalizar el título y luego dispone su custodia y entrega. La demo comprueba ese orden con eventos simulados. [Procedimiento ESPE, pp. 12–13](https://seguridad-ugt.espe.edu.ec/wp-content/uploads/2023/08/2023_uarg_prc_titulacion.pdf#page=12).

```mermaid
flowchart TD
  subgraph REG["Registro y legalización"]
    A["Técnico carga el lote autorizado al SNIESE simulado"] --> B{"¿Registro confirmado y conciliado?"}
    B -->|Rechazo o discrepancia| C["Conservar constancia vigente y revisar la respuesta"]
    C --> A
    B -->|Sí| D["Registrar resultado y simular impresión"]
    D --> E["Legalizar en Registro, Secretaría General, Vicerrectorado y Rectorado"]
    E --> F["Confirmar legalización y caducar la constancia"]
    F --> G["Confirmar custodia y disponibilidad en matriz"]
  end
  subgraph ENT["Solicitud y entrega"]
    H["Graduado consulta disponibilidad y puede obtener el formato"] --> I{"¿Retira el titular?"}
    I -->|Sí| J["Titular prepara su cédula original"]
    I -->|No| K["Graduado firma el formato y prepara documentos para ventanilla"]
    K --> M{"¿Título disponible en matriz?"}
    J --> M
    M -->|No| N["Mostrar el estado pendiente en el portal"]
    M -->|Sí| O["Avisar que puede acudir a matriz"]
    O --> P["Ventanilla coteja identidad y autorización con los documentos físicos"]
    P -->|Conforme| Q["Registrar una única entrega y su recepción"]
    P -->|Inconsistencia o revocación conocida| R["Bloquear entrega y registrar motivo"]
    R -.->|Subsanación| H
    N -.->|Cambio de estado| M
  end
  G -.->|Cambio de estado| M
```

- **Retiro personal.** El titular presenta su cédula vigente y firma la recepción. El portal permite consultar el estado antes del viaje.
- **Retiro delegado.** El portal puede facilitar el formato. La persona autorizada presenta en ventanilla la autorización firmada, las copias de ambas cédulas requeridas para el trámite y su cédula original. Registro realiza el cotejo presencial. El prototipo almacena la referencia del título, el punto de entrega, la modalidad, el resultado, la fecha y el identificador interno del operador. Se usan referencias ficticias como `ALU-DEMO-017` y `DELEGADO-DEMO-01`. [Procedimiento ESPE, p. 13](https://seguridad-ugt.espe.edu.ec/wp-content/uploads/2023/08/2023_uarg_prc_titulacion.pdf#page=13) · [Preguntas frecuentes de la ESPE](https://www.espe.edu.ec/preguntas-frecuentes/).
- **Avisos de Registro.** El aviso de disponibilidad exige registro conciliado, legalización completa y custodia en matriz. La entrega a un tercero requiere cotejo presencial y una autorización vigente. El sistema comprueba y consume esa autorización dentro de la misma transacción que registra la entrega.
- **Conciliación.** Comparar los registros simulados con el lote autorizado, su huella y la versión del expediente. Si aparece un registro sin autorización, alterado o faltante, marcarlo para revisión. Un resultado positivo del SNIESE por sí solo no habilita la legalización ante una discrepancia.

**Reglas de estado**

- Guardar por separado la versión del expediente, la vigencia de la temporal, el acta, la resolución, el resultado del registro, la legalización, la disponibilidad, la autorización delegada y el retiro. Un fallo de sincronización deja la vigencia por confirmar. No mostrar una constancia como vigente si falta evidencia actual.
- Guardar cada firma como un registro propio con responsable, rol, fecha, documento, versión y evidencia de integridad. Una imagen de la firma no sirve como evidencia.
- Una devolución no borra firmas, versiones ni historial. La corrección crea una versión nueva, deja sin efecto para emitir las aprobaciones de la anterior y exige nuevas firmas. Un documento ya emitido requiere un procedimiento formal de rectificación, con vínculo al reemplazo. Revisar los arts. 86 y 87 del CES para errores e irregularidades.
- Procesar cada evento oficial una sola vez por su identificador. Bloquear la emisión concurrente con una restricción única por expediente, versión y tipo. Si llega dos veces la misma solicitud, devolver el resultado existente.

## 3. Matrices de privacidad

### 3.1. Datos, finalidad y conservación

Antes de implementar, documentar por fila la base de legitimación aplicable del art. 7 de la LOPDP, la autoridad responsable y el plazo institucional de archivo. Para las funciones académicas, verificar obligación legal o ejercicio de potestades públicas según corresponda. No presumir que el consentimiento cubre todo el trámite.

| Datos mínimos | Finalidad y procedencia | Exposición que se debe evitar | Criterio de conservación propuesto |
|---|---|---|---|
| ID interno, nombre y programa | Vincular al graduado desde el sistema académico. | Cédula completa en avisos o enlaces. | Según tabla de archivo académico. |
| Estado de requisitos y referencia al acta | Demostrar elegibilidad desde la fuente oficial. | Historial de notas completo si basta el estado. | Conservar evidencia exigida y eliminar copias de trabajo. |
| Resolución, versión, huella y firma | Reconstruir quién avaló qué contenido. | Adjuntos originales en el visor o en correos. | Preservar con evidencia de validación para rectificaciones. |
| Resultado del cotejo presencial y referencia de entrega | Acreditar la recepción y evitar duplicados. | El portal limita la captura a referencias, modalidad, punto, resultado, fecha y operador. Las cédulas y sus copias quedan en el trámite presencial. | Aplicar el plazo de archivo que defina UREG para los registros de entrega. |
| ID de actor, acción, hora y resultado | Investigar accesos y cambios. | Contraseñas, tokens y contenido de archivos en registros. | Periodo justificado por riesgo, con preservación por incidente. |

### 3.2. Permisos efectivos por rol

Cada celda indica el máximo permitido. **—** significa denegar. El servidor debe comprobar identidad, red, pertenencia o asignación, etapa y versión en cada solicitud. La interfaz solo refleja esos permisos.

| Actor | Expediente | Constancia temporal | Acta consolidada | Resolución | Título | Autorización de retiro | Motivo y alcance |
|---|---|---|---|---|---|---|---|
| Director de carrera | Crear, corregir y firmar | Estado | Revisar y suscribir | Estado y motivo de devolución | Estado | — | Solo su carrera y alumnos asignados. |
| Técnico de Registro y firmante UREG habilitado | Cotejar versión asignada y respaldos | Técnico registra la revisión. Firmante UREG autoriza y firma tras revisión favorable. | Estado | — | Estado | — | Acreditar únicamente requisitos comprobados en la versión revisada. |
| Secretario Académico | Ver versión firmada | Ver | Elaborar y suscribir | Estado | Estado | — | Verificar requisitos y legalidad de su carrera. |
| Director de la Unidad de Registro | Ver versión firmada | Estado | Suscribir | Estado | Autorizar lote y simular su firma de legalización | — | Avalar el acta. La autorización del lote se separa de la carga. |
| Director de departamento | Ver y validar versión firmada | Ver | Ver | Generar y firmar | Autorizar generación | — | Solo su departamento, sin subir adjuntos. |
| Unidad de Registro, operador SNIESE y entrega | Datos mínimos para registrar | — | Custodiar y ver | Ver | Registrar, notificar si está listo y entregar | Revisar y cotejar en ventanilla | Solo expedientes autorizados y entregas asignadas. |
| Secretaría General, Vicerrectorado y Rectorado | — | — | — | — | Validar y firmar en la etapa asignada | — | Solo títulos pendientes de legalización y sus datos mínimos. |
| Consultar instrucciones y obtener el formato | Gestionar su entrega personal o delegada. |
| Persona autorizada | — | — | — | — | — | Presentar su cédula original en ventanilla | Retirar en matriz tras el cotejo de identidad, sin cuenta en el portal. |

No todos los actores necesitan descargar documentos originales. El acceso se limita a la función que desempeñan.

**Ejemplo.** Si cambia el Director de carrera, su sesión pierde acceso a los expedientes que dejó de tener asignados y sus firmas anteriores conservan su valor histórico. Agregar un firmante consiste en asignarle el rol y el expediente con fecha de caducidad. El Técnico de Registro puede revisar el expediente, preparar el lote y cargarlo una vez autorizado. El Director de Registro autoriza el lote desde su propia cuenta y el Director de Departamento firma la resolución del caso. La aplicación comprueba la separación de quien prepara o carga respecto de quien autoriza, incluso si acumula roles.

El visor entrega una representación limitada con identificador de sesión, fecha y marca de agua. Evitar enlaces al original, caché compartida y rutas de exportación. Una captura o fotografía sigue siendo posible. La marca disuade y facilita atribución, sin garantizar confidencialidad absoluta.

**Consulta externa autorizada.** Un tercero con un QR de documento puede comprobar su estado público mínimo. Con un QR temporal puede cotejar los datos que ya conoce. No puede consultar los recursos de la matriz académica. El graduado puede revocar la consulta desde su visor. Ver el apartado 4.2.

### 3.3. Riesgos para las personas y controles MITRE ATT&CK

Estimación inicial para discutir, sin mediciones reales. Probabilidad e impacto van de 1 a 3. Multiplicarlos para priorizar de 1 a 2 bajo, de 3 a 4 medio y de 6 a 9 alto. Revaluar tras probar los controles. MITRE describe comportamientos adversarios y mitigaciones. La valoración de privacidad corresponde al equipo.

| Escenario y daño | P × I | Prevención propuesta | Evidencia y responsable |
|---|---|---|---|
| [T1078](https://attack.mitre.org/techniques/T1078/) Cuenta legítima comprometida expone expedientes. | 2 × 3 = 6 | [M1032](https://attack.mitre.org/mitigations/M1032/) MFA para personal, sesiones breves y asignación individual. | Seguridad revisa accesos inusuales y revoca sesiones. |
| [T1565.001](https://attack.mitre.org/techniques/T1565/001/) Alguien altera una carrera y provoca una certificación errónea. | 2 × 3 = 6 | [M1022](https://attack.mitre.org/mitigations/M1022/) Permisos mínimos, versiones y firmas verificadas antes de emitir. | Departamento bloquea la discrepancia y conserva ambas huellas. |
| [T1040](https://attack.mitre.org/techniques/T1040/) Intercepción de avisos o registros de entrega. | 2 × 3 = 6 | [M1041](https://attack.mitre.org/mitigations/M1041/) Cifrado de comunicaciones y validación del servidor. | Redes comprueba que el servicio rechace conexiones sin cifrar. |
| [T1078](https://attack.mitre.org/techniques/T1078/) Una cuenta válida registra un título sin expediente autorizado. | 2 × 3 = 6 | Separar preparación, autorización y carga. Conciliar cada registro contra el lote firmado. | Registro revisa discrepancias y suspende la legalización afectada. |
| Una persona presenta una autorización falsa o revocada. | 2 × 3 = 6 | Cotejar presencialmente la firma y los datos de la autorización con las copias requeridas. Verificar la cédula original de quien retira y la vigencia de la autorización. | Registro bloquea la entrega y conserva el motivo. |
| [T1190](https://attack.mitre.org/techniques/T1190/) Una debilidad del portal público expone datos. | 2 × 3 = 6 | Limitar el cotejo a respuestas mínimas, aplicar límites de consultas y separar el acceso público. | Redes verifica el aislamiento y Seguridad revisa los eventos. |
| Un aviso revela datos personales a un destinatario incorrecto. | 2 × 2 = 4 | Aviso genérico, sin adjuntos, con consulta autenticada. | Registro revisa una muestra de avisos de prueba. |
| Un servicio caído impide acreditar la graduación. | 2 × 2 = 4 | Cola de reintentos, respaldo aislado y canal de atención. | Operaciones ensaya recuperación sin duplicar emisiones. |

Ante un incidente, restringir accesos, preservar evidencia, evaluar daños y escalar al responsable de protección de datos para determinar las notificaciones aplicables. Una matriz preliminar no sustituye una evaluación de impacto cuando sea exigible.

## 4. Arquitectura del prototipo

**Una aplicación web, un proceso y una base local.** Para el 16 de diciembre se propone un monolito modular. La interfaz, los casos de uso y la persistencia se entregan juntos. La consulta del SNIESE y los eventos académicos usan datos ficticios. Las firmas de prueba, la comprobación del TOTP y la caducidad de permisos deben funcionar realmente.

```mermaid
flowchart TB
  UI["Portal del graduado y del personal"] --> API["Controladores y validación de entradas"]
  V["Consulta de terceros"] --> PUBLIC["Controlador de cotejo sin sesión"]
  subgraph APP["Aplicación local"]
    API --> AUTH["Sesión, rol, asignación y TOTP"]
    AUTH --> EXP["Expediente y validaciones institucionales"]
    AUTH --> DOC["Acta, registro, legalización, vigencia y retiro"]
    AUTH --> QR["Permisos de consulta"]
    PUBLIC --> CHECK["Estado del documento y cotejo temporal"]
    CHECK --> QR
    QR --> DOC
    DOC --> EXP
    EXP --> AD["Adaptadores de persistencia, firma y auditoría"]
    DOC --> AD
    AUTH --> AD
    QR --> AD
  end
  AD --- DB[("Base local")]
  AD --- FILE["Adjuntos privados"]
  AD --- KEY["Claves de prueba externas al repositorio"]
  SIM["Simulador académico y de SNIESE"] --> DOC
```

**Límites entre módulos**

- **Presentación.** El navegador envía solicitudes y muestra resultados. El servidor obtiene el usuario desde la sesión, nunca desde un campo editable. El controlador de terceros admite consulta de estado y cotejo temporal con respuestas mínimas.
- **Dominio.** Expedientes conserva versiones inmutables y las firmas de Carrera y UREG. Acta exige las tres suscripciones del art. 43 antes de permitir la autorización. Emisión consulta la versión aprobada y decide si puede certificar. El módulo QR consulta la vigencia mediante una operación de lectura, sin modificar el título. El simulador solo admite eventos predefinidos en modo de demostración.
- **Persistencia.** Una base embebida, por ejemplo SQLite, guarda usuarios, asignaciones, versiones, firmas, actas, resoluciones, documentos, permisos y eventos. Guardar los adjuntos fuera de la carpeta pública. El identificador de archivo apunta a su contenido y huella. No entregar rutas al navegador.
- **Transacciones.** Guardar cada cambio junto con su evento de auditoría. Al compartir, comprobar sesión, titularidad, vigencia y paso TOTP aún disponible antes de reservar ese paso y crear el permiso en la misma transacción. Al consultar, consumir el permiso con una actualización condicional y volver a verificar la versión. Dos solicitudes simultáneas solo pueden obtener un éxito.
- **Fallos.** Si falta la clave de firma o falla la escritura, revertir la emisión. Si la fuente está desactualizada, marcar la consulta como indeterminada. El registro local sirve para trazabilidad de la demo y requiere almacenamiento independiente para resistir a un administrador de la base.

### Contratos que deben acordarse antes de programar

| Contrato | Entrada | Respuesta o condición |
|---|---|---|
| Autorizar | Sujeto, acción, recurso, zona y estado. | Denegar por defecto. Registrar también intentos rechazados. |
| Firmar validación | Expediente, versión, huella, rol del firmante, decisión y motivo. | Firma individual vinculada al responsable y al contenido exacto. Una versión nueva deja sin efecto las firmas anteriores para emitir. |
| Autorizar constancia temporal | Expediente firmado, versión, huella y decisión del rol habilitado. | Emitir únicamente tras aprobación. Una versión corregida requiere nueva revisión de los datos que sustentan la constancia. |
| Suscribir acta | Acta, versión del expediente y firmante. | El acta queda emitida solo con las tres firmas del art. 43. Registrar su fecha efectiva. |
| Autorizar emisión | Expediente, versión, acta emitida y firmas previas. | Resolución con ID único firmada por Departamento. Rechazar si falta una validación. |
| Legalizar y emitir | Resolución, versión esperada, registro conciliado y firmas de legalización. | Generar desde plantilla, confirmar la emisión una sola vez y caducar la constancia en la misma transacción. |
| Registrar entrega | Operador de Registro autenticado, título disponible, punto de entrega, modalidad y resultado del cotejo presencial. | Registrar una sola recepción. Si retira un tercero, exigir revisión presencial favorable de la autorización y de su cédula original. |
| Consultar vigencia | ID opaco del documento y usuario autorizado. | Estado actual, fecha y representación mínima. |
| Autorizar consulta | Titular autenticado, segundo factor y documento propio vigente. | Emitir QR temporal vinculado a la versión vigente. |
| Consultar documento por QR | Identificador opaco del documento o referencia temporal con datos declarados. | Devolver estado mínimo o resultado del cotejo sin exponer el expediente. |
| Conciliar | Lote autorizado, huella registrada y resultados del SNIESE simulado. | Aplicar una vez por ID de origen. Señalar registros ajenos, alterados o faltantes y bloquear los afectados. |

En el prototipo, simular la fuente oficial y el registro con eventos ficticios. La propuesta no presupone una API pública del SNIESE. Una integración real exige habilitación institucional. Para adjuntos, aplicar [controles OWASP de carga](https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html), validar formato real y tamaño, aislar y analizar antes de mostrar. Conservar el original firmado intacto y generar el visor desde una copia segura.

### 4.1. Criptografía por finalidad

| Necesidad | Elección inicial | Razón |
|---|---|---|
| Inicio de sesión | Cuentas locales con Argon2id, sal única y coste ajustado. Cada funcionario usa su propio TOTP al entrar. El graduado lo usa al generar un QR temporal de cotejo. | SHA-256 solo es demasiado rápido para almacenar contraseñas. Evitar pedir otra vez el segundo factor en cada lectura. |
| Integridad | SHA-256 sobre bytes exactos de cada adjunto y sobre una representación estable de los datos. | Permite comparar versiones. Si alguien puede sustituir datos y huella, hace falta una firma verificable. |
| Autoría | Para la demostración, ECDSA P-256 con SHA-256 y claves distintas por firmante. | Vincular identidad, decisión y contenido. Para uso oficial, validar el perfil de firma, certificados, revocación y requisitos jurídicos aplicables. |
| Confidencialidad | TLS 1.3 en tránsito y AES-256-GCM con nonce único por clave en reposo. | Proteger comunicaciones y archivos. Separar claves y datos. |

**Qué firmar.** Incluir ID del expediente, versión, tipo de documento, identificador del firmante, rol, fecha, huellas de anexos, decisión e ID de resolución cuando exista. Vincular las etapas sucesivas por sus identificadores y mantener las suscripciones del acta sobre la misma versión. Cada responsable firma con su propia clave y cada firma se verifica por separado. Las tres firmas del acta son independientes y ninguna sustituye a otra. Proteger también los identificadores de algoritmo y clave. Una firma válida acredita integridad y vinculación a la clave. El cotejo con la fuente académica detecta información falsa desde el origen.

**Cómo cambiar de algoritmo.** Encapsular firmar, verificar, cifrar y descifrar en un proveedor configurable. Mantener una lista permitida en servidor. Inventariar documentos y claves, probar el proveedor nuevo y emitir con la nueva versión. Mantener verificación histórica controlada con claves públicas y evidencia de tiempo. Ante compromiso o retiro inseguro, suspender confianza, evaluar alcance y volver a emitir según política. Probar la migración con documentos antiguos y nuevos antes de retirar claves. Revisar periódicamente [NIST FIPS 186-5](https://csrc.nist.gov/pubs/fips/186-5/final), [NIST CSWP 39](https://csrc.nist.gov/pubs/cswp/39/upd1/considerations-for-achieving-crypto-agility/final) y [OWASP sobre contraseñas](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html).

**Proveedor compartido de firmas.** El expediente, la constancia, el acta, la resolución y el título usan las operaciones de `app/services/crypto_provider.py`. El QR consulta el resultado de la verificación del módulo emisor. La autenticación, el TOTP y el cifrado mantienen sus contratos específicos.

| Operación | Comportamiento |
|---|---|
| `firmar(datos_canonicos, clave_id)` | Firma los bytes del documento y sus metadatos criptográficos. Devuelve un diccionario JSON con `algoritmo`, `clave_id`, `formato` y `firma` DER codificada en Base64. |
| `verificar(datos_canonicos, evidencia)` | Recupera la clave pública identificada, aplica la política de algoritmos permitidos y comprueba la firma. Rechaza evidencia alterada, algoritmos desconocidos o claves no admitidas. |

El adaptador de la demo usa ECDSA P-256 con SHA-256. El servidor asocia cada clave a un algoritmo. Para incorporar otro, registra el adaptador con `FIRMAS_ALGORITMOS` y asigna un identificador de clave nuevo en `FIRMAS_ALGORITMOS_POR_CLAVE`. Conserva las claves públicas y los adaptadores anteriores mientras la política permita verificar sus firmas. [NIST CSWP 39](https://csrc.nist.gov/pubs/cswp/39/upd1/considerations-for-achieving-crypto-agility/final).

Genera una clave de prueba por firmante desde el contenedor. Los PEM se guardan junto a la base, en `firmas/privadas` y `firmas/publicas`, dentro del volumen de Compose. En una instalación local se almacenan en el directorio de datos de Flask. Para rotar una clave, crea un ID nuevo y conserva el PEM público anterior. Los PEM privados permanecen en el entorno local.

```powershell
docker compose up --build --wait
docker compose exec app flask --app app crear-clave-firma-demo carrera-1
docker compose exec app flask --app app crear-clave-firma-demo registro-1
```

En cada módulo, toma el ID de clave del firmante autenticado desde el servidor. Construye el documento con título, versión y campos del trámite según corresponda. Persiste el documento junto con la evidencia y reconstruye los mismos bytes para verificar. Comprueba también que el ID de clave pertenece al firmante esperado, porque la firma por sí sola no concede permisos.

```python
from app.services.crypto_provider import obtener_proveedor, serializar_documento

documento = {"tipo": "acta", "id_expediente": "EXP-017", "version": 1, "firmante": "registro-demo"}
datos = serializar_documento(documento)
proveedor = obtener_proveedor()  # Dentro del contexto de Flask.
evidencia = proveedor.firmar(datos, "registro-1")
valida = proveedor.verificar(datos, evidencia)
```

El ejemplo muestra la llamada al proveedor. Los módulos de emisión añaden los campos del trámite indicados en «Qué firmar». Para cada tipo de documento, acuerden qué campos se firman y con qué formato antes de generar las primeras firmas. Las pruebas del proveedor cubren firma válida, alteraciones, rotación y selección del adaptador.

**Evolución poscuántica para la exposición.** Explicar la migración a un sello institucional adicional con ML-DSA como trabajo futuro. La demo conserva las firmas clásicas de prueba. [NIST IR 8547](https://csrc.nist.gov/pubs/ir/8547/final).

### 4.2. Validación por QR y Google Authenticator

**El usuario controla su autenticador.** Cada participante vincula su propio teléfono a su cuenta de prueba y genera los códigos en Google Authenticator, con la opción de uso sin cuenta de Google. El teléfono puede hacerlo sin Internet. La IES no interviene en el alta, la generación, la validación ni la recuperación. La aplicación local comprueba el código sin llamar a Google ni al SNIESE.

El [RFC 6238, requisito R2](https://www.rfc-editor.org/rfc/rfc6238.html#section-3) exige que el teléfono y el verificador compartan el secreto o puedan derivarlo. Por eso el prototipo guarda una copia cifrada por usuario, con la clave de cifrado fuera de la base y del ZIP. El código de seis dígitos es transitorio. El servidor conserva el último intervalo aceptado para impedir su reutilización. Los administradores no disponen de una pantalla para ver códigos ni recuperar semillas.

**Ejemplo de uso.** Durante una entrevista a distancia, la graduada abre su título en el visor y selecciona «Compartir verificación». Confirma la operación con Google Authenticator y muestra un QR temporal. La empresa lo escanea con la cámara del teléfono y comprueba los datos que recibió de la graduada. No tiene que crear una cuenta, instalar Authenticator ni pedirle su código personal.

| Elemento | Quién lo usa | Qué permite comprobar |
|---|---|---|
| QR privado de configuración | El titular lo escanea una vez con Authenticator. | Vincula la aplicación a la cuenta. Contiene un secreto y nunca debe aparecer en el título. |
| Código temporal de un solo uso (TOTP) | El titular lo introduce en el prototipo después de iniciar sesión. | Demuestra acceso al segundo factor al autorizar la consulta. No firma el título. |
| QR estable de constancia o título | El tercero lo abre en el navegador. | Consulta el estado mínimo del documento sin intervención del graduado. |
| QR temporal de cotejo | El tercero lo abre en el navegador. | Permite cotejar datos con la versión firmada y el estado del registro simulado. |

**QR estable.** La constancia y el título llevan identificadores opacos distintos. El tercero escanea el QR o escribe el identificador impreso en el verificador. El servidor comprueba la firma y responde con emisor, fecha de consulta y estado mínimo, como «en trámite», «emitido», «reemplazado» o «anulado». Si la evidencia es insuficiente, informar que no se pudo validar. No incluir cédula, notas, nombre ni archivos y limitar los intentos. El catálogo público se consulta por código individual. Para cotejar los datos del documento, el graduado autoriza el QR temporal descrito abajo.

**Flujo del QR temporal para EXP-017**

```mermaid
flowchart TD
  A["Graduada solicita compartir su documento"] --> B{"¿El documento es propio y está vigente?"}
  B -->|No| C["Denegar y mostrar el motivo solo a la titular"]
  B -->|Sí| D["Introducir el TOTP del teléfono en el prototipo"]
  D --> E{"¿Código válido y sin usar?"}
  E -->|No| F["Rechazar y limitar intentos"]
  E -->|Sí| G["Mostrar QR de consulta por cinco minutos"]
  G --> H["Tercero escanea e ingresa los datos a cotejar"]
  H --> I{"¿Referencia vigente y disponible?"}
  I -->|No| J["Consulta no disponible"]
  I -->|Sí| K["Consumir referencia y revalidar firma, versión y estado"]
  K --> L{"¿Evidencia vigente y datos coincidentes?"}
  L -->|Sí| M["Mostrar coincidencia simulada y hora de consulta"]
  L -->|No| N["No se pudo validar. Registrar el motivo internamente"]
```

**Reglas de diseño para discutir**

1. **Alta del segundo factor.** Desde la sesión local recién autenticada, generar un secreto aleatorio por cuenta y construir el QR dentro del sistema. Mostrar el QR de alta solo durante la vinculación. Confirmar el primer código antes de activar el factor y marcar ese intervalo como usado. Para la siguiente operación esperar el código siguiente. Cifrar el secreto con una clave protegida, excluirlo de registros y respaldar la recuperación con códigos de un solo uso. Ante pérdida del teléfono, verificar identidad, revocar el factor anterior y notificar el cambio.
2. **Uso proporcional.** Proponer seis dígitos cada 30 segundos, reloj sincronizado y rechazo de códigos ya aceptados. Limitar intentos por cuenta y origen. Pedir el factor al generar el QR temporal. TOTP es susceptible al phishing. Para firmantes con mayores privilegios, evaluar llaves de seguridad resistentes al phishing.
3. **Emisión del QR.** Generar una referencia aleatoria de al menos 128 bits, guardar su huella SHA-256 y asociarla a la versión, finalidad, caducidad y estado de uso. Un ejemplo ficticio es `https://verificar.demo.example/#referencia-aleatoria`. El QR no contiene cédula, nombre, PDF, secreto TOTP ni una ruta al archivo. La vigencia de cinco minutos es una decisión de diseño. Al vencer el QR, el título conserva su vigencia.
4. **Consulta única.** El tercero comprueba el dominio e introduce nombre del titular, programa e identificador visible del documento. La constancia tiene ID institucional propio y el título usa su referencia de registro. El navegador envía la referencia y los campos por HTTPS mediante POST. Abrir la página no consume el permiso. Consumirlo atómicamente al enviar el formulario y permitir al titular anularlo antes. Comparar los campos normalizados con el registro firmado, sin guardar las entradas en bitácoras ni revelar qué campo falló. Así, copiar un QR legítimo a un título con otro nombre no produce una coincidencia.
5. **Alcance del resultado.** Verificar la firma y consultar de nuevo la vigencia al responder. Si la fuente está desactualizada, el documento cambió o faltan pruebas, evitar darlo por válido. Mostrar emisor, resultado y fecha de comprobación, sin expediente ni descarga. El cotejo cubre los campos ingresados. No autentica una captura completa. En el prototipo rotular el resultado como simulado y ofrecer la [consulta oficial de títulos](https://titulos-edusuperior.minedec.gob.ec/consulta-titulos-web/faces/vista/consulta/inicio.xhtml) por separado.

El diseño toma como referencias [Google Authenticator](https://support.google.com/accounts/answer/1066447?hl=es), [RFC 6238, apartados 5 y 6](https://www.rfc-editor.org/rfc/rfc6238.html#section-5.2) y [NIST SP 800-63B-4, autenticadores OTP](https://pages.nist.gov/800-63-4/sp800-63b.html#single-factor-otp).

## 5. Topología de red

### 5.1. Demo en una laptop con Docker Compose

El montaje HTTPS de consulta y sus instrucciones están en la [guía del módulo QR](docs/consulta-qr.md#4-escaneo-desde-el-teléfono). Para la prueba local, el proxy publica únicamente en la IP indicada y la aplicación se mantiene en la red interna de Compose.

El plan de implementación usa un servicio `app` para el monolito y SQLite en un volumen privado. Ese volumen conserva la base y los adjuntos de prueba entre reinicios. Las claves se generan para el entorno local y se suministran fuera del repositorio. Authenticator corre en el teléfono y la aplicación verifica los TOTP localmente.

| Modalidad | Puerto publicado | Recorrido |
|---|---|---|
| Demo en la laptop | `127.0.0.1:8080` del equipo hacia `8080` del contenedor | Abrir dos perfiles de navegador, uno para el titular y otro para el tercero. El teléfono escanea el QR de alta de Authenticator desde la pantalla. Probar la consulta pública con el enlace del QR en el segundo perfil. |
| Escaneo desde otro dispositivo | TCP 443 del proxy HTTPS hacia la LAN de prueba | Proxy y aplicación comparten una red privada de Compose. El servicio `app` queda sin puerto publicado en este modo. El QR usa la URL HTTPS accesible y confiable desde el teléfono. |

Dentro del contenedor, la aplicación escucha en `0.0.0.0:8080`. El alcance de la publicación se define en Compose. Con la base embebida, SQLite carece de puerto de red. El diseño usa datos ficticios y simuladores para el origen académico y SNIESE. Usa el arranque de la base compartida y comprueba que el volumen conserva los expedientes tras reiniciar. [Docker Compose · redes](https://docs.docker.com/compose/how-tos/networking/) · [Docker Compose · volúmenes](https://docs.docker.com/compose/gettingstarted/).

### 5.2. Topología propuesta para despliegue institucional

Las líneas representan enlaces de red. El switch de capa 2 distribuye las VLAN y el firewall es el único equipo que enruta entre ellas. La VPN termina en el firewall. Cada nodo usa su VLAN. El diagrama de exposición muestra siete servicios entre los portales, la aplicación, la base, la bóveda, la firma y la auditoría. Se pueden alojar en infraestructura virtual compartida si se preservan las zonas y los controles de acceso. Si comparten un host, la conexión física puede ser una troncal y la separación se configura en el switch virtual. Evaluar capacidad y mantenimiento con la ESPE antes de asignar recursos. Las IP son ilustrativas.

```mermaid
flowchart LR
  subgraph EXT["Acceso remoto"]
    U["💻 Graduado"]
    Q["📱 Tercero con QR"]
    R["💻 Personal con VPN"]
  end
  U --- NET(["☁ Internet"])
  Q --- NET
  R --- NET
  NET --- ISP["Router ISP<br/>192.0.2.1"]
  ISP ---|WAN| FW["🧱 Firewall y VPN<br/>192.0.2.2"]
  FW ---|Troncal 802.1Q| SW["Switch L2"]
  SW ---|VLAN 10| PC["🖥 Personal del campus<br/>10.36.10.0/24"]
  SW ---|VLAN 20| WEB["Portal público en DMZ<br/>10.36.20.10"]
  SW ---|VLAN 21| IN["Portal interno<br/>10.36.21.10"]
  SW ---|VLAN 30| API["Servidor de aplicación<br/>10.36.30.10"]
  SW ---|VLAN 40| DB[("Base de datos<br/>10.36.40.10")]
  SW ---|VLAN 50| VAULT["Bóveda documental<br/>10.36.50.10"]
  SW ---|VLAN 60| KEY["Servicio de firma<br/>10.36.60.10"]
  SW ---|VLAN 70| LOG["Auditoría<br/>10.36.70.10"]
  classDef edge fill:#fff0df,stroke:#b85a16,color:#492300
  classDef core fill:#dceeff,stroke:#286393,color:#123553
  classDef store fill:#e0f4ed,stroke:#247661,color:#134438
  class FW,WEB edge
  class NET,ISP,SW core
  class DB,VAULT,KEY,LOG store
```

**Cómo leer la topología.** La solicitud externa llega al firewall y este traduce el destino al portal público. Cuando el portal solicita datos a la aplicación, el switch devuelve el tráfico de la VLAN 20 al firewall por la troncal. El firewall comprueba la regla y lo entrega por la VLAN 30. Compartir el switch no permite saltar de una VLAN a otra. Los dos portales quedan en segmentos distintos. En el perímetro, TCP 443 se reenvía al portal público y TCP 4443 termina la VPN. La demo de Compose reproduce el flujo de la aplicación en una laptop. Las VLAN, la VPN y el firewall de este diagrama corresponden al diseño institucional.

### 5.3. Tabla de enrutamiento del firewall

| Red de destino | Interfaz y dirección local | Siguiente salto | Función |
|---|---|---|---|
| 0.0.0.0/0 | WAN 192.0.2.2 | 192.0.2.1 | Ruta por defecto al ISP. |
| 192.0.2.0/30 | WAN 192.0.2.2 | Directo | Enlace de ejemplo al proveedor. |
| 10.36.90.0/24 | Túnel 10.36.90.1 | Clientes VPN autenticados | Personal remoto, sin puente a la LAN. |
| 10.36.10.0/24 | VLAN 10, 10.36.10.1 | Directo | Personal del campus. |
| 10.36.20.0/24 | VLAN 20, 10.36.20.1 | Directo | Portal público. |
| 10.36.21.0/24 | VLAN 21, 10.36.21.1 | Directo | Portal interno. |
| 10.36.30.0/24 | VLAN 30, 10.36.30.1 | Directo | Aplicación. |
| 10.36.40.0/24 | VLAN 40, 10.36.40.1 | Directo | Datos. |
| 10.36.50.0/24 | VLAN 50, 10.36.50.1 | Directo | Documentos. |
| 10.36.60.0/24 | VLAN 60, 10.36.60.1 | Directo | Firma. |
| 10.36.70.0/24 | VLAN 70, 10.36.70.1 | Directo | Bitácora. |

Cada host utiliza como puerta de enlace la dirección .1 de su VLAN. El túnel anuncia al cliente la ruta al portal interno 10.36.21.10/32. El segmento WAN pertenece a los [rangos de documentación del RFC 5737](https://www.rfc-editor.org/rfc/rfc5737.html). Sustituirlo por la dirección asignada en un despliegue real.

### 5.4. Política de firewall

| Origen | Destino | Protocolo y puerto de destino | Acción |
|---|---|---|---|
| Sesión ya autorizada | Sentido de retorno | Según estado | Permitir respuestas. |
| Internet | 192.0.2.2 | TCP 443 | Aplicar DNAT al portal público 10.36.20.10:443 y permitir solo ese reenvío. |
| Internet | Firewall 192.0.2.2 | TCP 4443 | Terminar VPN TLS con autenticación del personal. Sin reenvío al portal. |
| VLAN 10 o túnel VPN | 10.36.21.10 | TCP 443 | Permitir acceso al portal interno con sesión individual. |
| 10.36.20.10 o 10.36.21.10 | 10.36.30.10 | TCP 8443 | Permitir API con TLS mutuo e identidad distinta por proxy. |
| 10.36.30.10 | 10.36.40.10 | TCP 5432 | Permitir PostgreSQL con TLS en el despliegue institucional. |
| 10.36.30.10 | 10.36.50.10 y 10.36.60.10 | TCP 443 | Permitir custodia y firma autenticadas. |
| 10.36.30.10 | 10.36.70.10 | TCP 6514 | Permitir envío de eventos mediante syslog con TLS. |
| Resto | Cualquiera | Todos | Denegar y registrar con límite de frecuencia. |

El proxy público admite al graduado y el cotejo externo. La API rechaza operaciones de funcionarios que lleguen por ese proxy, aunque presenten credenciales válidas. Ambos proxies eliminan cabeceras de identidad enviadas por el cliente. Los códigos TOTP no necesitan abrir puertos. Antes de desplegar, definir las reglas específicas para DNS, sincronización de tiempo, validación de certificados y mantenimiento. Aplicar [denegación por defecto según NIST](https://csrc.nist.gov/glossary/term/deny_by_default).

**Alcance de las pruebas.** En una laptop se comprueban roles, rutas de aplicación y exposición local. Solo una maqueta con segmentación permite demostrar aislamiento de VLAN, VPN y filtrado entre redes. Identificar esas pruebas como pendientes si se presenta únicamente el diseño.

## 6. Marco ecuatoriano para justificar decisiones

| Fuente | Aplicación al análisis | Evidencia que debe preparar el equipo |
|---|---|---|
| [LOPDP, arts. 7, 10, 37, 39, 40 y 42](https://www.gob.ec/sites/default/files/regulations/2025-01/01%20Ley%20Org%C3%A1nica%20de%20Protecci%C3%B3n%20de%20Datos%20Personales.pdf) | Legitimación, minimización, seguridad, privacidad por diseño y evaluación de riesgos. Determinar si procede evaluación de impacto antes del tratamiento. | Inventario, permisos por defecto, riesgo residual y decisión documentada sobre evaluación de impacto. |
| [Ley Orgánica del Sistema Nacional de Registros Públicos, arts. 4 y 6](https://www.telecomunicaciones.gob.ec/wp-content/uploads/2022/10/LEY_ORGANICA_DEL_SISTEMA_NACIONAL_DE_REGISTR.pdf) | Revisar responsabilidad, accesibilidad y confidencialidad para datos registrales dentro de su ámbito. La consulta del título no habilita publicar todo el expediente. | Separación entre información registral y anexos privados. |
| [COIP, arts. 229 y 234](https://portal.compraspublicas.gob.ec/sercop/wp-content/uploads/2026/03/COIP.pdf) | Riesgos de revelación ilegal de bases de datos y acceso no consentido según los elementos de cada tipo penal. | Pruebas de autorización, trazabilidad y respuesta. Un intento denegado por sí solo no determina responsabilidad penal. |
| [Ley de Comercio Electrónico, Firmas Electrónicas y Mensajes de Datos, arts. 13 a 15](https://www.gobiernoelectronico.gob.ec/wp-content/uploads/2018/10/Ley-067-de-Comercio-Electr%C3%B3nico.pdf) | Examinar identificación, control del firmante y requisitos de validez. | Separar firmas de prueba de la firma electrónica institucional con efectos jurídicos. |
| [Reglamento de Régimen Académico, arts. 85 a 87](https://www.ces.gob.ec/wp-content/uploads/2025/05/Reglamento-de-Regimen-Academico.pdf#page=24) | Emisión, registro, modificación e irregularidades. | Fechas independientes y procedimiento de rectificación. |

Verificar el texto consolidado y los reglamentos internos antes de una implantación. Estas referencias sirven para justificar decisiones de diseño y no acreditan por sí solas cumplimiento normativo.

## 7. Recorrido de validación para la exposición

Usar EXP-017 y un segundo expediente de otra persona, EXP-018. Por cada prueba anotar actor, versión, zona de red, resultado esperado, resultado observado y evidencia anonimizada.

| Prueba | Resultado esperado |
|---|---|
| Carrera registra y firma EXP-017. | Se conserva la versión y la identidad del firmante. |
| Se solicita la constancia con el expediente observado o sin revisión. | La constancia queda pendiente. El acta mantiene su propio flujo. |
| Registro aprueba la revisión y UREG autoriza la versión firmada del expediente. | Se emite la constancia sobre esa versión y el titular puede consultar su vigencia. |
| Se modifica información después de la firma. | Se invalida la aprobación de la versión anterior y se requieren nuevas firmas. El historial conserva la versión 1. |
| El acta consolidada tiene solo dos de las tres firmas. | El acta no queda emitida y Departamento no puede autorizar. |
| Se completan las tres firmas del acta. | Se registra su fecha efectiva y comienza el cómputo del plazo de registro. |
| El director del departamento autoriza la emisión. | Se genera una resolución única asociada al expediente y su versión. |
| Se intenta emitir sin las validaciones necesarias o con una copia alterada después de la firma. | El sistema bloquea la emisión y deja un evento auditable. |
| Departamento procesa dos veces la misma autorización. | Existe un solo título vinculado a la resolución. |
| El SNIESE simulado rechaza la carga o el lote no concilia. | Se registra la incidencia, la constancia sigue vigente y el título afectado queda pendiente de revisión. |
| Aparece un título sin lote autorizado en el SNIESE simulado. | La conciliación genera una alerta y bloquea la legalización para ese documento. |
| El título está registrado, con la legalización pendiente. | La constancia sigue vigente y Registro no convoca a retiro. |
| Termina la legalización de un título con registro conciliado. | La aplicación confirma la emisión y caduca la constancia en la misma transacción. |
| El titular solicita retiro personal. | No carga autorización. Ventanilla pide su cédula y registra la recepción en matriz. |
| La persona autorizada presenta el formato firmado y los documentos en ventanilla. | Registro coteja la autorización y la cédula original, y registra el resultado. El portal carece de un formulario de carga de cédulas para este trámite. |
| En ventanilla, la cédula original no coincide con la persona autorizada. | Registro bloquea la entrega y anota el motivo. |
| El graduado revoca la autorización después del aviso. | Ventanilla bloquea la entrega a la persona designada y registra el motivo. |
| El título queda disponible en matriz y la modalidad está habilitada. | Registro avisa una sola vez. La entrega se registra una sola vez con la identidad del receptor. |
| Un tercero escanea el QR estable de la constancia después de la legalización. | El verificador muestra «reemplazado» y la fecha de consulta, sin entregar el expediente. |
| El titular de EXP-017 intenta consultar EXP-018 o un firmante pide el original. | Ambos reciben una denegación sin información del otro expediente ni enlace de descarga. |
| Solo en red segmentada, un graduado intenta llegar al portal interno o a la base. | El firewall deniega. Un administrativo autorizado por VPN puede abrir su bandeja. |
| Cambia la clave de firma. | Se identifica la clave nueva y se verifica la evidencia histórica conforme a la política. |
| El graduado comparte el QR y el tercero ingresa los datos correctos. | El tercero verifica la autenticidad sin acceder al expediente. |
| El tercero usa el QR con un nombre alterado o el título cambia de versión tras compartirlo. | El sistema no confirma la coincidencia. |
| Se reutiliza el TOTP o se intenta abrir una consulta vencida, revocada o consumida. | El sistema rechaza el intento sin cambiar la vigencia del título. |

**Criterio para revisar el diseño.** Cada flecha del flujo debe tener responsable, permiso, canal de red, evidencia y respuesta al fallo. Resolver con el docente los [pendientes institucionales](#11-pendientes-institucionales). Registrar como pendientes las decisiones que aún carezcan de respaldo institucional.

## 8. Plan de desarrollo

**Cese de actividades el miércoles 16/12/2026 a las 23:59, hora de Ecuador continental (UTC−5).** Se propone terminar la entrega a las 23:30 y reservar 29 minutos para problemas de carga. Los horarios son acuerdos sugeridos. El objetivo es demostrar un trámite completo con datos ficticios y justificar el diseño institucional.

### 8.1. Cinco frentes de trabajo en paralelo

| Persona y rama sugerida | Responsabilidad y primera entrega | Condición para integrar |
|---|---|---|
| Julio · `base-integracion` | Coordinar integración. Preparar el arranque con Compose, la base de datos, los expedientes, los estados, los datos de prueba y la auditoría. | Una copia limpia inicia con EXP-017 y EXP-018. Se puede reiniciar la demo sin compartir secretos. |
| David · `acceso` | Implementar cuentas locales, sesiones, permisos, alta de Authenticator y validación TOTP. | Dos usuarios usan secretos distintos. Rechazar códigos repetidos, acceso ajeno y operaciones fuera del rol. |
| Doménica · `expedientes` | Formularios de Carrera, revisión del expediente por Registro y autorización de la constancia por UREG y firmas. Proveer firma y verificación para 4 y 5. Versionar, devolver, corregir y volver a firmar. | Una corrección invalida las firmas anteriores y exige firmar otra vez. Cada firma identifica responsable, rol y versión. |
| Jordy · `emision-retiro` | Acta, autorización de Departamento, registro simulado, conciliación, legalización, avisos y retiro presencial en matriz y registro del cotejo. | Registro y legalización son hitos distintos. La constancia caduca al confirmar la emisión. Ventanilla coteja el original de la cédula y verifica que la autorización siga vigente. |
| Danny · `consulta-qr` | Implementar QR estable, cotejo temporal y pruebas de red local. Coordinar topología, demo con Compose y diapositivas. | El QR estable informa el estado del documento. El temporal funciona una sola vez y se puede revocar. |

En el calendario y el diagrama, 1 es Julio, 2 es David, 3 es Doménica, 4 es Jordy y 5 es Danny. Cada integrante prepara una diapositiva de su módulo con una decisión, una evidencia y una prueba. Danny unifica el material, Julio prepara la entrega y David verifica los hashes desde otra copia.

### 8.2. Dependencias y orden de integración

```mermaid
flowchart TD
  START["Los cinco acuerdan contratos y ejemplos"] --> P1["1 · Base y datos"]
  START --> P2["2 · Sesiones y TOTP"]
  START --> P3["3 · Expediente, revisión y constancia"]
  START --> P4["4 · Acta, autorización y emisión"]
  START --> P5["5 · QR y consulta"]
  P1 --> A["Integración A · Acceso con dos cuentas"]
  P2 --> A
  P3 --> B["Integración B · Expediente firmado, corregido y acta suscrita"]
  P4 --> B
  A --> C["Trámite con registro conciliado y legalización"]
  B --> C
  C --> D["Prueba de consulta y revocación"]
  P5 --> D
  D --> E["Ensayo, ZIP, diapositivas y hashes"]
```

**Acuerdo inicial.** Fijar los nombres de los campos, los estados y los contratos del apartado 4. La persona 1 entrega dos expedientes ficticios y ejemplos de respuestas. La 2 acuerda con la 5 cómo consumir el TOTP en la misma transacción que crea el QR. La 3 entrega a la 4 y a la 5 las operaciones de firma y verificación. La 4 entrega a la 5 una consulta de vigencia. Mientras faltan módulos, usar respuestas de prueba intercambiables. Retirarlas antes del ensayo, excepto el simulador académico identificado en pantalla.

Cuando empiece un módulo, crear su rama desde `main` actualizado y publicar los cambios en esa misma rama. Los nombres de la tabla son los acordados para cuando se inicie cada frente. Abrir un PR hacia `main` al completar el módulo. Ver [CONTRIBUTING.md](CONTRIBUTING.md) para el flujo de Git y las dependencias.

Trabajar en ramas cortas desde la misma versión de `main`. Cada cambio incluye cómo probarlo, resultado esperado y evidencia sin secretos. Revisiones cruzadas entre 2 y 5, y entre 3 y 4. La persona 1 integra por bloques y la 2 revisa los cambios de base. Solo la 1 coordina modificaciones al esquema compartido. Si una integración falla, conservar la última versión ejecutable y corregir en la rama correspondiente.

### 8.3. Calendario de trabajo y cortes

| Fecha y hora local | Responsables | Resultado que debe quedar listo |
|---|---|---|
| Mar 15, 10:30–11:15 | Todos | Asignar nombres a los cinco frentes, elegir tecnología común, cerrar contratos y repartir pantallas. |
| Mar 15, 11:15–14:00 | 1, 2 y 3 entregan interfaces. 4 y 5 avanzan con ejemplos. | Arranque reproducible, modelo de usuario y contratos de firma y vigencia. |
| Mar 15, 14:00–18:00 | Los cinco en paralelo | Primer recorrido por módulo. Integrar acceso con cuentas de prueba y revisar dependencias. |
| Mar 15, 18:00–20:00 | 1 integra, 3 y 4 demuestran, 2 y 5 prueban | Registrar, firmar, devolver y corregir EXP-017. Validar alta TOTP y consulta con un registro de prueba. Anotar bloqueos. |
| Mié 16, 08:30–12:00 | Todos | Completar acta, autorización, registro simulado, conciliación, legalización, retiro y QR. Sustituir respuestas temporales entre módulos. |
| Mié 16, 12:00–15:00 | 1 coordina y cada responsable corrige | Ejecutar sección 7 con dos usuarios. Probar discrepancias del lote, doble emisión, revocación y consulta simultánea. |
| Mié 16, 15:00–17:00 | Todos | Congelar funciones a las 17:00. Entregar evidencias, limitaciones y diapositiva individual. |
| Mié 16, 17:00–19:30 | 5 consolida, 1 empaqueta, 2 a 4 verifican | Ensayar en otro equipo y corregir únicamente fallos de ejecución, seguridad o presentación. |
| Mié 16, 19:30–21:30 | Todos | Ensayo completo con cinco intervenciones. Cerrar versión y comprobar arranque desde el ZIP extraído. |
| Mié 16, 21:30–22:30 | 1 y 2 | Generar archivos definitivos y verificar sus SHA-256. |
| Mié 16, 22:30–23:30 | Responsable de entrega y un segundo integrante | Cargar los archivos y hashes solicitados, verificar recepción y guardar comprobante. |
| Mié 16, 23:30–23:59 | Equipo disponible | Margen para contingencias de entrega. Cese a las 23:59. |

### 8.4. Lista de cierre

- [ ] Probar el arranque desde una carpeta limpia con instrucciones, dependencias y datos ficticios. Crear claves nuevas al inicializar y vincular Authenticator en el teléfono del expositor.
- [ ] Confirmar que el ZIP excluye secretos, archivos de entorno reales, semillas TOTP, QR de alta, sesiones, bases pobladas con usuarios reales y claves privadas.
- [ ] Comprobar que la demo distingue el registro simulado de una consulta oficial y la red diseñada de la red efectivamente probada.
- [ ] Preparar el ZIP del programa y las diapositivas. Calcular SHA-256 para cada archivo definitivo. Si la plataforma exige un ZIP conjunto, calcular también su hash después de cerrarlo. Recalcular si cambia un solo archivo.
- [ ] Guardar evidencia de entrega y dejar anotados los pendientes para la exposición del jueves.

**Si se retrasa el equipo**, mantener el recorrido de EXP-017 y los controles de autorización e integridad. Posponer el despliegue de VLAN reales, las notificaciones externas y el trabajo visual adicional. Documentar cualquier requisito pendiente sin mostrar una simulación como una prueba superada.
