# Caso 36982 · Certificación universitaria de tercer nivel en Ecuador

**Pregunta de diseño.** ¿Cómo puede una persona graduada que vive fuera de la ciudad acreditar su situación académica sin viajar para consultar el trámite, mientras la universidad comprueba que nadie cambió los datos aprobados?

Esta guía organiza el análisis de cinco integrantes. Los diagramas son propuestas editables en Mermaid. Para empezar, abran la vista previa de Markdown y recorran el caso ficticio **EXP-017**. En cada paso identifiquen quién actúa, qué dato necesita, qué evidencia deja y qué sucede si algo falla.

## 1. Delimitar el trámite antes de dibujarlo

| Documento | Responsable | Finalidad en el modelo | Respaldo |
|---|---|---|---|
| Expediente académico | Director de carrera | Registrar los datos del estudiante, el programa y el periodo, y firmar las evidencias del cumplimiento académico. | Art. 41: Carrera informa el cumplimiento académico. La firma electrónica es decisión del equipo. |
| Constancia temporal | Bienestar Estudiantil | Acreditar provisionalmente los hechos que su unidad puede verificar. Caduca al emitirse el título. | Enunciado del caso. Competencia pendiente. |
| Acta consolidada de finalización de estudios | La elabora el Secretario Académico. La suscriben el Director de la Unidad de Registro, el Director de carrera y el Secretario Académico. | Formalizar la finalización de estudios e iniciar el plazo de registro. La Unidad de Registro estandariza su contenido y la custodia. | Art. 43. |
| Portafolio para titulación | Secretario Académico, con la Unidad de Registro | Reunir el récord, el acta y los requisitos en los tres días siguientes a la emisión del acta. | Arts. 43 y 44. |
| Resolución de autorización | Director de departamento | Revisar las firmas, el acta y la versión, y autorizar la emisión con un ID único, sin cargar documentos. | Enunciado del caso. No consta en los arts. 41 a 45. |
| Título universitario | Autoridad institucional competente | Otorgar el título académico. | Firmantes pendientes. |
| Registro SNIESE y entrega | Unidad de Registro | Registrar el título en SENESCYT, avisar al graduado si está listo, entregarlo en persona y dejar constancia de la recepción. | Arts. 43, 44 y 74, por inferencia. |
| Documento notarizado | Lo carga el graduado y lo revisa Secretaría Académica. | Solicitar la entrega del título sin viajar para consultar el estado. | Reglamento institucional indicado por el equipo. Falta citar el artículo. |

Los artículos citados corresponden al [Reglamento Interno de Régimen Académico y de Estudiantes de la ESPE, resolución ESPE-HCU-RES-2024-059](https://usgn.espe.edu.ec/wp-content/uploads/2024/07/OR-2024-059-RRA-CODIFICADO.pdf). La tabla es la propuesta funcional del equipo. SENESCYT no impone esta distribución de cargos.

**Plazo comprobado.** El [Reglamento de Régimen Académico del CES, art. 85, p. 24](https://www.ces.gob.ec/wp-content/uploads/2025/05/Reglamento-de-Regimen-Academico.pdf#page=24) fija un término máximo de **45 días desde la emisión del acta consolidada** para que la IES registre el título en el SNIESE antes de la entrega. La [orientación de SENESCYT sobre títulos nacionales](https://siau.senescyt.gob.ec/preguntas-frecuentes/preguntas-frecuentes-registro-de-titulos/) atribuye el ingreso a la IES y resume el inicio como graduación. Registrar ambas fechas por separado y validar el cómputo con Secretaría.

No se identificó un tiempo oficial de evaluación de la constancia de Bienestar por SENESCYT. Tratar esa revisión como interna hasta obtener el procedimiento institucional. Si el título ya existe al graduarse, omitir la constancia.

### 1.1. Pendientes institucionales

Cada respuesta indica su origen: **Confirmado** por el reglamento de la ESPE, **Definido por el enunciado** del caso o **Pendiente** de confirmar con la universidad. Las decisiones de trabajo sirven para construir el prototipo y se pueden cambiar.

- [x] **¿Qué unidad tiene competencia para emitir el acta consolidada?** Confirmado. La elabora el Secretario Académico. La suscriben el Director de la Unidad de Registro, el Director de carrera y el Secretario Académico. La Unidad de Registro estandariza su contenido y la custodia (art. 43).
- [ ] **¿El director del departamento firma una resolución de autorización o existe otro documento institucional?** Pendiente. Los arts. 41 a 45 no asignan un papel al Director de departamento en la titulación. El enunciado le atribuye certificar la información y generar un documento con un identificador único de resolución, sin cargar archivos. El prototipo mantiene ese rol como requisito del caso.
- [ ] **¿El certificado institucional final es el propio título o un documento adicional?** Pendiente. El reglamento solo regula el título. Decisión de trabajo: el «certificado» que genera Departamento se modela como la resolución de autorización con ID único, y el documento final es el título.
- [ ] **¿Bienestar Estudiantil tiene competencia para emitir la constancia temporal?** Pendiente. El reglamento solo menciona a la Unidad de Bienestar Universitario para adaptaciones curriculares. La constancia proviene del enunciado.
- [x] **¿La constancia temporal caduca con la emisión del título o con su registro?** Definido por el enunciado. Caduca al emitirse el título, aunque el registro en el SNIESE llegue después.
- [x] **¿El documento notarizado se exige para todos los retiros o solamente para terceros?** Definido por el equipo. Todo graduado carga el documento notarizado para solicitar la entrega, y el retiro es personal en la universidad. Falta citar el artículo del reglamento institucional. El reglamento de régimen académico solo menciona la copia notariada del título de bachiller (art. 44, literal d). El art. 44 exige además la constancia de recepción por parte del graduado.
- [ ] **¿Qué unidad revisa el documento notarizado?** Pendiente. Decisión de trabajo: Secretaría Académica, porque el art. 44 le encarga verificar la documentación del portafolio. La Unidad de Registro avisa si el título está listo y realiza la entrega.
- [ ] **¿Qué unidad realiza la carga en el SNIESE y conserva la evidencia de registro?** Respaldo parcial. El art. 43 encarga el portafolio a «la Unidad encargada del registro» desde la emisión del acta. El art. 44 encarga a la Unidad de Registro archivar el título con la constancia de recepción. El art. 74 le atribuye el registro y la emisión del título en posgrado. Decisión de trabajo: la Unidad de Registro. Confirmar quién tiene el usuario institucional del SNIESE.

### Primera reunión del equipo

1. Pedir a Secretaría un trámite anonimizado y reconstruir el proceso actual por responsable. Anotar esperas, viajes, correcciones, documentos repetidos y fecha de cada hito. No inventar una duración inicial.
2. Acordar qué puede resolverse a distancia. Proponer precarga desde la fuente académica, una bandeja por responsable y avisos sin datos académicos que remitan al portal.
3. Medir por separado el tiempo hasta la constancia, hasta el acta, hasta el título y hasta el registro. Comparar mediana, percentil 90, viajes por expediente y porcentaje de devoluciones antes y después del piloto. Registrar también intentos de emisión con evidencia inválida.
4. Usar solo datos ficticios. Mantener una lista de decisiones con responsable, fuente, fecha y estado.

El [plan de desarrollo para cinco personas](#8-plan-de-desarrollo) asigna responsables, dependencias y horarios de integración.

## 2. Diagramas de flujo

### 2.1. Tramitación y validación institucional

Este flujo termina con la emisión del título. La caducidad de la constancia, el registro y el retiro continúan en el apartado 2.2.

```mermaid
flowchart TD
  A["Director de carrera registra EXP-017 e ID del alumno"] --> B["Verifica información académica y adjunta respaldos"]
  B --> C{"¿Información correcta?"}
  C -->|No| D["Carrera corrige en origen y crea una versión nueva"]
  D --> B
  C -->|Sí| E["Director de carrera firma la versión del expediente"]
  E --> F["Bienestar Estudiantil verifica los requisitos de su competencia"]
  F --> G{"¿Verificación conforme?"}
  G -->|No| H["Bienestar registra observaciones y devuelve a Carrera"]
  H --> D
  G -->|Sí| I["Bienestar emite y firma la constancia temporal"]
  I --> J["Secretario Académico revisa requisitos y elabora el acta consolidada"]
  J --> K{"¿Suscriben Registro, Carrera y Secretaría Académica?"}
  K -->|No, error en el acta| L["Secretario Académico corrige el acta"]
  L --> K
  K -->|No, error en los datos| D
  K -->|Sí| M["Unidad de Registro custodia el acta e inicia el plazo de 45 días"]
  M --> N["Director de departamento revisa firmas, acta y versión"]
  N --> O{"¿Expediente completo y conforme?"}
  O -->|No| P["Devuelve con motivo y conserva el historial"]
  P --> D
  O -->|Sí| Q["Genera y firma la resolución de autorización con ID único"]
  Q --> R["Autoridad competente emite el título"]
  R --> S(["Continúa en 2.2"])
```

**Responsabilidades**

- **Director de carrera.** Registra el expediente, informa el cumplimiento académico (art. 41) y firma cada versión. También suscribe el acta.
- **Bienestar Estudiantil.** Verifica los requisitos de su competencia y firma la constancia temporal. No modifica el expediente.
- **Secretario Académico.** Revisa el cumplimiento y la legalidad de los requisitos, elabora el acta consolidada y la suscribe (arts. 41 y 43). En el apartado 2.2 revisa el documento notarizado que carga el graduado.
- **Director de la Unidad de Registro.** Suscribe el acta. La Unidad de Registro la custodia, estructura el portafolio con Secretaría Académica, registra el título en el SNIESE, avisa al graduado si el título está listo y lo entrega en persona.
- **Director de departamento.** Revisa las firmas, el acta y la versión. Firma la resolución de autorización con ID único sin cargar documentos.

No hay un verificador independiente. Cada firma es la evidencia de una verificación y queda vinculada al responsable, al rol, a la fecha y a la huella de la versión firmada. Departamento genera la resolución desde una plantilla controlada. Impedir que adjunte un documento arbitrario evita que sustituya el contenido aprobado.

**Plazo.** El término de 45 días empieza con el acta, antes de la autorización de Departamento. Cualquier demora posterior consume ese plazo. La bandeja de cada responsable debe mostrar los días restantes.

### 2.2. Vigencia, registro y retiro

Este flujo tiene dos partes que avanzan en paralelo. La primera recoge los eventos oficiales: la emisión del título hace caducar la constancia temporal, aunque el registro llegue después, y el registro en el SNIESE se comprueba por separado. La segunda es la solicitud de entrega. El graduado no viaja para preguntar: carga el documento notarizado desde el portal, se revisa a distancia y la unidad encargada de la emisión le avisa si el título está listo. Solo se acerca a la universidad cuando tiene la certeza de que lo recibirá.

```mermaid
flowchart TD
  subgraph REG["Emisión y registro"]
    A["Autoridad competente emite el título"] --> B["Registrar fecha efectiva y caducar la constancia en una transacción"]
    B --> C["Unidad de Registro registra el título en el SNIESE"]
    C --> D{"¿Registro confirmado?"}
    D -->|No| E["Corregir inconsistencias y volver a registrar"]
    E --> C
    D -->|Sí| F["Marcar el título como listo para entrega"]
  end
  subgraph ENT["Solicitud y entrega"]
    G["Graduado solicita la entrega y carga el documento notarizado"] --> H["Cuarentena y análisis del archivo"]
    H --> I["Secretaría Académica revisa el documento"]
    I --> J{"¿Documento válido?"}
    J -->|No| K["Notificar observaciones por el portal"]
    K --> G
    J -->|Sí| L{"¿Título listo para entrega?"}
    L -->|No| M["Unidad de Registro notifica que aún no está listo y el motivo"]
    M --> N["Mantener la solicitud abierta"]
    L -->|Sí| O["Unidad de Registro notifica que puede retirarlo"]
    O --> P["Graduado acude a la universidad"]
    P --> Q["Verificar identidad y cotejar el documento notarizado"]
    Q --> R["Registrar entrega única con constancia de recepción"]
    R --> S(["Cerrar trámite"])
  end
  F -.->|Cambio de estado| L
  N -.->|Espera el cambio de estado| L
```

**Reglas de la entrega**

- El documento notarizado es obligatorio para solicitar la entrega, y el retiro es personal en la universidad, según el reglamento institucional que indicó el equipo. Falta citar el artículo. El reglamento de régimen académico solo menciona la copia notariada del título de bachiller dentro del portafolio (art. 44, literal d).
- Secretaría Académica revisa el documento porque el art. 44 le encarga verificar el contenido y la legalidad de la documentación del portafolio. Confirmar si es la unidad correcta.
- La Unidad de Registro, como encargada de la emisión, envía los dos avisos: «aún no está listo», con el motivo, y «puede retirarlo». Ninguno incluye datos académicos. Ambos remiten al portal.
- El aviso «puede retirarlo» solo se envía si el documento fue aprobado **y** el registro en el SNIESE está confirmado. Si el título queda listo después de aprobar el documento, el aviso sale automáticamente con el cambio de estado.
- En la ventanilla se verifica la identidad del titular y se coteja el documento físico con el que se cargó. La entrega se registra una sola vez y deja la constancia de recepción que exige el art. 44.
- El documento notarizado solo es accesible para Secretaría Académica, para la revisión, y para la Unidad de Registro, para el cotejo en ventanilla. Las bandejas académicas no lo ven.

**Reglas de estado**

- Guardar por separado la versión del expediente, la vigencia de la temporal, el acta, la resolución, la emisión del título, el registro y el retiro. Un fallo de sincronización deja la vigencia por confirmar. No mostrar una constancia como vigente si falta evidencia actual.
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
| Documento notarizado | Solicitar la entrega del título y cotejarlo en ventanilla. | Acceso desde las bandejas académicas o en avisos. | Restringir tras la entrega y depurar conforme a archivo y reclamaciones. |
| ID de actor, acción, hora y resultado | Investigar accesos y cambios. | Contraseñas, tokens y contenido de archivos en registros. | Periodo justificado por riesgo, con preservación por incidente. |

### 3.2. Permisos efectivos por rol

Cada celda indica el máximo permitido. **—** significa denegar. El servidor debe comprobar identidad, red, pertenencia o asignación, etapa y versión en cada solicitud. La interfaz solo refleja esos permisos.

| Actor | Expediente | Constancia temporal | Acta consolidada | Resolución | Título | Documento notarizado | Motivo y alcance |
|---|---|---|---|---|---|---|---|
| Director de carrera | Crear, corregir y firmar | Estado | Revisar y suscribir | Estado y motivo de devolución | Estado | — | Solo su carrera y alumnos asignados. |
| Bienestar Estudiantil | Ver requisitos mínimos | Generar y firmar | Estado | — | Estado | — | Acreditar la situación transitoria. |
| Secretario Académico | Ver versión firmada | Ver | Elaborar y suscribir | Estado | Estado | Revisar y validar | Verificar requisitos y legalidad de su carrera. |
| Director de la Unidad de Registro | Ver versión firmada | Estado | Suscribir | Estado | Estado | — | Avalar el acta. |
| Director de departamento | Ver y validar versión firmada | Ver | Ver | Generar y firmar | Autorizar generación | — | Solo su departamento, sin subir adjuntos. |
| Unidad de Registro, operador SNIESE y entrega | Datos mínimos para registrar | — | Custodiar y ver | Ver | Registrar, notificar si está listo y entregar | Ver estado y cotejar en ventanilla | Solo expedientes autorizados y entregas asignadas. |
| Graduado | Ver estado propio | Visor propio | Ver si se habilita | Ver si corresponde | Visor propio | Cargar el propio y ver observaciones | Solicitar la entrega y retirar en persona. |

No todos los actores necesitan descargar documentos originales. El acceso se limita a la función que desempeñan.

**Ejemplo.** Si cambia el Director de carrera, su sesión pierde acceso a los expedientes que dejó de tener asignados y sus firmas anteriores conservan su valor histórico. Agregar un firmante consiste en asignarle el rol y el expediente con fecha de caducidad. Separar funciones: quien registra el expediente no firma la resolución ni registra el título en el SNIESE, aunque acumule roles. La suscripción del acta por el Director de carrera es una excepción prevista en el art. 43.

El visor entrega una representación limitada con identificador de sesión, fecha y marca de agua. Evitar enlaces al original, caché compartida y rutas de exportación. Una captura o fotografía sigue siendo posible. La marca disuade y facilita atribución, sin garantizar confidencialidad absoluta.

**Consulta externa autorizada.** Un tercero con un QR vigente solo puede comprobar la coincidencia de los datos que ya conoce. No puede consultar los recursos de la matriz académica. El graduado puede revocar la consulta desde su visor. Ver el apartado 4.2.

### 3.3. Riesgos para las personas y controles MITRE ATT&CK

Estimación inicial para discutir, sin mediciones reales. Probabilidad e impacto van de 1 a 3. Multiplicarlos para priorizar de 1 a 2 bajo, de 3 a 4 medio y de 6 a 9 alto. Revaluar tras probar los controles. MITRE describe comportamientos adversarios y mitigaciones. La valoración de privacidad corresponde al equipo.

| Escenario y daño | P × I | Prevención propuesta | Evidencia y responsable |
|---|---|---|---|
| [T1078](https://attack.mitre.org/techniques/T1078/) Cuenta legítima comprometida expone expedientes. | 2 × 3 = 6 | [M1032](https://attack.mitre.org/mitigations/M1032/) MFA para personal, sesiones breves y asignación individual. | Seguridad revisa accesos inusuales y revoca sesiones. |
| [T1565.001](https://attack.mitre.org/techniques/T1565/001/) Alguien altera una carrera y provoca una certificación errónea. | 2 × 3 = 6 | [M1022](https://attack.mitre.org/mitigations/M1022/) Permisos mínimos, versiones y firmas verificadas antes de emitir. | Departamento bloquea la discrepancia y conserva ambas huellas. |
| [T1040](https://attack.mitre.org/techniques/T1040/) Intercepción del documento notarizado o de los datos de identidad. | 2 × 3 = 6 | [M1041](https://attack.mitre.org/mitigations/M1041/) Cifrado de comunicaciones y validación del servidor. | Redes comprueba que el servicio rechace conexiones sin cifrar. |
| Un aviso revela datos personales a un destinatario incorrecto. | 2 × 2 = 4 | Aviso genérico, sin adjuntos, con consulta autenticada. | Bienestar revisa una muestra de avisos de prueba. |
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
    AUTH --> DOC["Acta, autorización, emisión, vigencia y retiro"]
    AUTH --> QR["Permisos de consulta"]
    PUBLIC --> CHECK["Cotejo de un solo uso"]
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

- **Presentación.** El navegador envía solicitudes y muestra resultados. El servidor obtiene el usuario desde la sesión, nunca desde un campo editable. El controlador de terceros solo admite el cotejo y devuelve una respuesta mínima.
- **Dominio.** Expedientes conserva versiones inmutables y las firmas de Carrera y Bienestar. Acta exige las tres suscripciones del art. 43 antes de permitir la autorización. Emisión consulta la versión aprobada y decide si puede certificar. El módulo QR consulta la vigencia mediante una operación de lectura, sin modificar el título. El simulador solo admite eventos predefinidos en modo de demostración.
- **Persistencia.** Una base embebida, por ejemplo SQLite, guarda usuarios, asignaciones, versiones, firmas, actas, resoluciones, documentos, permisos y eventos. Guardar los adjuntos fuera de la carpeta pública. El identificador de archivo apunta a su contenido y huella. No entregar rutas al navegador.
- **Transacciones.** Guardar cada cambio junto con su evento de auditoría. Al compartir, comprobar sesión, titularidad, vigencia y paso TOTP aún disponible antes de reservar ese paso y crear el permiso en la misma transacción. Al consultar, consumir el permiso con una actualización condicional y volver a verificar la versión. Dos solicitudes simultáneas solo pueden obtener un éxito.
- **Fallos.** Si falta la clave de firma o falla la escritura, revertir la emisión. Si la fuente está desactualizada, marcar la consulta como indeterminada. El registro local sirve para trazabilidad de la demo y requiere almacenamiento independiente para resistir a un administrador de la base.

### Contratos que deben acordarse antes de programar

| Contrato | Entrada | Respuesta o condición |
|---|---|---|
| Autorizar | Sujeto, acción, recurso, zona y estado. | Denegar por defecto. Registrar también intentos rechazados. |
| Firmar validación | Expediente, versión, huella, rol del firmante, decisión y motivo. | Firma individual vinculada al responsable y al contenido exacto. Una versión nueva deja sin efecto las firmas anteriores para emitir. |
| Suscribir acta | Acta, versión del expediente y firmante. | El acta queda emitida solo con las tres firmas del art. 43. Registrar su fecha efectiva. |
| Autorizar emisión | Expediente, versión, acta emitida y firmas previas. | Resolución con ID único firmada por Departamento. Rechazar si falta una validación. |
| Emitir | Referencia a la resolución y versión esperada. | Revalidar dentro de la transacción. Generar desde la plantilla. |
| Solicitar entrega | Titular autenticado, título propio y documento notarizado. | Archivo en cuarentena y revisión de Secretaría Académica. Aviso «aún no está listo» con motivo o «puede retirarlo» solo con documento aprobado y registro confirmado. |
| Consultar vigencia | ID opaco del documento y usuario autorizado. | Estado actual, fecha y representación mínima. |
| Autorizar consulta | Titular autenticado, segundo factor y título propio registrado. | Emitir QR temporal vinculado a la versión vigente. |
| Validar título | Referencia temporal y datos declarados por el tercero. | Informar coincidencia o imposibilidad de validar sin revelar el expediente. |
| Conciliar | Evento institucional, ID de origen y fecha efectiva. | Aplicar una vez y señalar inconsistencias para revisión. |

En el prototipo, simular la fuente oficial y el registro con eventos ficticios. La propuesta no presupone una API pública del SNIESE. Una integración real exige habilitación institucional. Para adjuntos, aplicar [controles OWASP de carga](https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html), validar formato real y tamaño, aislar y analizar antes de mostrar. Conservar el original firmado intacto y generar el visor desde una copia segura.

### 4.1. Criptografía por finalidad

| Necesidad | Elección inicial | Razón |
|---|---|---|
| Inicio de sesión | Cuentas locales con Argon2id, sal única y coste ajustado. Cada funcionario usa su propio TOTP al entrar. El graduado lo usa al compartir. | SHA-256 solo es demasiado rápido para almacenar contraseñas. Evitar pedir otra vez el segundo factor en cada lectura. |
| Integridad | SHA-256 sobre bytes exactos de cada adjunto y sobre una representación estable de los datos. | Permite comparar versiones. Si alguien puede sustituir datos y huella, hace falta una firma verificable. |
| Autoría | Para la demostración, ECDSA P-256 con SHA-256 y claves distintas por firmante. | Vincular identidad, decisión y contenido. Para uso oficial, validar el perfil de firma, certificados, revocación y requisitos jurídicos aplicables. |
| Confidencialidad | TLS 1.3 en tránsito y AES-256-GCM con nonce único por clave en reposo. | Proteger comunicaciones y archivos. Separar claves y datos. |

**Qué firmar.** Incluir ID del expediente, versión, tipo de documento, identificador del firmante, rol, fecha, huellas de anexos, decisión, ID de resolución cuando exista y referencia a la firma previa. Cada responsable firma con su propia clave y cada firma se verifica por separado. Las tres firmas del acta son independientes y ninguna sustituye a otra. Proteger también los identificadores de algoritmo y clave. Una firma válida acredita integridad y vinculación a la clave. El cotejo con la fuente académica detecta información falsa desde el origen.

**Cómo cambiar de algoritmo.** Encapsular firmar, verificar, cifrar y descifrar en un proveedor configurable. Mantener una lista permitida en servidor. Inventariar documentos y claves, probar el proveedor nuevo y emitir con la nueva versión. Mantener verificación histórica controlada con claves públicas y evidencia de tiempo. Ante compromiso o retiro inseguro, suspender confianza, evaluar alcance y volver a emitir según política. Probar la migración con documentos antiguos y nuevos antes de retirar claves. Revisar periódicamente [NIST FIPS 186-5](https://csrc.nist.gov/pubs/fips/186-5/final), [NIST CSWP 39](https://csrc.nist.gov/pubs/cswp/39/upd1/considerations-for-achieving-crypto-agility/final) y [OWASP sobre contraseñas](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html).

### 4.2. Módulo de validación de títulos por QR y Google Authenticator

**El usuario controla su autenticador.** Cada participante vincula su propio teléfono a su cuenta de prueba y genera los códigos en Google Authenticator, con la opción de uso sin cuenta de Google. El teléfono puede hacerlo sin Internet. La IES no interviene en el alta, la generación, la validación ni la recuperación. La aplicación local comprueba el código sin llamar a Google ni al SNIESE.

El [RFC 6238, requisito R2](https://www.rfc-editor.org/rfc/rfc6238.html#section-3) exige que el teléfono y el verificador compartan el secreto o puedan derivarlo. Por eso el prototipo guarda una copia cifrada por usuario, con la clave de cifrado fuera de la base y del ZIP. El código de seis dígitos es transitorio. El servidor conserva el último intervalo aceptado para impedir su reutilización. Los administradores no disponen de una pantalla para ver códigos ni recuperar semillas.

**Ejemplo de uso.** Durante una entrevista a distancia, la graduada abre su título en el visor y selecciona «Compartir verificación». Confirma la operación con Google Authenticator y muestra un QR temporal. La empresa lo escanea con la cámara del teléfono y comprueba los datos que recibió de la graduada. No tiene que crear una cuenta, instalar Authenticator ni pedirle su código personal.

| Elemento | Quién lo usa | Qué permite comprobar |
|---|---|---|
| QR privado de configuración | El titular lo escanea una vez con Authenticator. | Vincula la aplicación a la cuenta. Contiene un secreto y nunca debe aparecer en el título. |
| Código temporal de un solo uso (TOTP) | El titular lo introduce en el prototipo después de iniciar sesión. | Demuestra acceso al segundo factor al autorizar la consulta. No firma el título. |
| QR de consulta | El tercero lo abre en el navegador. | Permite cotejar datos con la versión firmada y el estado del registro simulado. |

**Flujo propuesto para EXP-017**

```mermaid
flowchart TD
  A["Graduada solicita compartir su título"] --> B{"¿Es propio, está registrado y sigue vigente?"}
  B -->|No| C["Denegar y mostrar el motivo solo a la titular"]
  B -->|Sí| D["Introducir el TOTP del teléfono en el prototipo"]
  D --> E{"¿Código válido y sin usar?"}
  E -->|No| F["Rechazar y limitar intentos"]
  E -->|Sí| G["Mostrar QR de consulta por cinco minutos"]
  G --> H["Tercero escanea e ingresa los datos a cotejar"]
  H --> I{"¿Referencia vigente y disponible?"}
  I -->|No| J["Consulta no disponible"]
  I -->|Sí| K["Consumir referencia y revalidar firma, versión y registro"]
  K --> L{"¿Evidencia vigente y datos coincidentes?"}
  L -->|Sí| M["Mostrar coincidencia simulada y hora de consulta"]
  L -->|No| N["No se pudo validar. Registrar el motivo internamente"]
```

**Reglas de diseño para discutir**

1. **Alta del segundo factor.** Desde la sesión local recién autenticada, generar un secreto aleatorio por cuenta y construir el QR dentro del sistema. Mostrar el QR de alta solo durante la vinculación. Confirmar el primer código antes de activar el factor y marcar ese intervalo como usado. Para la siguiente operación esperar el código siguiente. Cifrar el secreto con una clave protegida, excluirlo de registros y respaldar la recuperación con códigos de un solo uso. Ante pérdida del teléfono, verificar identidad, revocar el factor anterior y notificar el cambio.
2. **Uso proporcional.** Proponer seis dígitos cada 30 segundos, reloj sincronizado y rechazo de códigos ya aceptados. Limitar intentos por cuenta y origen. Pedir el factor al compartir, sin repetirlo en cada lectura. TOTP es susceptible al phishing. Para firmantes con mayores privilegios, evaluar llaves de seguridad resistentes al phishing.
3. **Emisión del QR.** Generar una referencia aleatoria de al menos 128 bits, guardar su huella SHA-256 y asociarla a la versión, finalidad, caducidad y estado de uso. Un ejemplo ficticio es `https://verificar.demo.example/#referencia-aleatoria`. El QR no contiene cédula, nombre, PDF, secreto TOTP ni una ruta al archivo. La vigencia de cinco minutos es una decisión de diseño. Al vencer el QR, el título conserva su vigencia.
4. **Consulta única.** El tercero comprueba el dominio e introduce nombre del titular, denominación del título y número de registro. El navegador envía la referencia y los campos por HTTPS mediante POST. Abrir la página no consume el permiso. Consumirlo atómicamente al enviar el formulario y permitir al titular anularlo antes. Comparar los campos normalizados con el registro firmado, sin guardar las entradas en bitácoras ni revelar qué campo falló. Así, copiar un QR legítimo a un título con otro nombre no produce una coincidencia.
5. **Alcance del resultado.** Verificar la firma y consultar de nuevo la vigencia al responder. Si la fuente está desactualizada, el documento cambió o faltan pruebas, evitar darlo por válido. Mostrar emisor, resultado y fecha de comprobación, sin expediente ni descarga. El cotejo cubre los campos ingresados. No autentica una captura completa. En el prototipo rotular el resultado como simulado y ofrecer la [consulta oficial de títulos](https://titulos-edusuperior.minedec.gob.ec/consulta-titulos-web/faces/vista/consulta/inicio.xhtml) por separado.

El diseño toma como referencias [Google Authenticator](https://support.google.com/accounts/answer/1066447?hl=es), [RFC 6238, apartados 5 y 6](https://www.rfc-editor.org/rfc/rfc6238.html#section-5.2) y [NIST SP 800-63B-4, autenticadores OTP](https://pages.nist.gov/800-63-4/sp800-63b.html#single-factor-otp).

## 5. Topología de red

### 5.1. Montaje mínimo para la demostración

En una laptop, ejecutar la aplicación en `127.0.0.1:8080` y usar dos perfiles de navegador, uno para el graduado y otro para el tercero. El móvil escanea únicamente el QR de alta de Authenticator. Para probar la consulta, abrir el enlace que codifica el QR en el segundo perfil. Una dirección de bucle local en un teléfono apuntaría al propio teléfono.

Para escanear también el QR de consulta desde otro dispositivo, usar una LAN de prueba aislada y un proxy HTTPS con certificado confiable para el dispositivo. Generar el enlace con el nombre accesible en esa LAN. Permitir únicamente TCP 443 desde la subred de prueba y mantener la aplicación en bucle local. No publicar la base, los adjuntos ni el puerto 8080.

### 5.2. Topología propuesta para despliegue institucional

Las líneas representan enlaces de red. El switch de capa 2 distribuye las VLAN y el firewall es el único equipo que enruta entre ellas. La VPN termina en el firewall. Cada servidor se conecta al switch mediante un puerto de acceso en su VLAN. Las IP son ilustrativas.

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

**Cómo leer la topología.** La solicitud externa llega al firewall y este traduce el destino al portal público. Cuando el portal solicita datos a la aplicación, el switch devuelve el tráfico de la VLAN 20 al firewall por la troncal. El firewall comprueba la regla y lo entrega por la VLAN 30. Compartir el switch no permite saltar de una VLAN a otra. Los dos portales quedan en segmentos distintos. El simulador se ejecuta dentro de la aplicación y Authenticator en el teléfono.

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
| Bienestar verifica y firma la constancia temporal. | El graduado la consulta desde fuera sin viajar. El visor muestra su vigencia. |
| Se modifica información después de la firma. | Se invalida la aprobación de la versión anterior y se requieren nuevas firmas. El historial conserva la versión 1. |
| El acta consolidada tiene solo dos de las tres firmas. | El acta no queda emitida y Departamento no puede autorizar. |
| Se completan las tres firmas del acta. | Se registra su fecha efectiva y comienza el cómputo del plazo de registro. |
| El director del departamento autoriza la emisión. | Se genera una resolución única asociada al expediente y su versión. |
| Se intenta emitir sin las validaciones necesarias o con una copia alterada después de la firma. | El sistema bloquea la emisión y deja un evento auditable. |
| Departamento procesa dos veces la misma autorización. | Existe un solo título vinculado a la resolución. |
| Se confirma la emisión del título. | La constancia temporal caduca. |
| Se registra el título en SNIESE. | Se almacena el resultado del registro. |
| El graduado carga un documento notarizado ilegible o incorrecto. | Secretaría Académica registra observaciones y la solicitud no avanza. |
| El documento se aprueba y el registro en SNIESE sigue pendiente. | El graduado recibe el aviso «aún no está listo» con el motivo. No se le cita. |
| Se confirma el registro con la solicitud ya aprobada. | Se envía automáticamente el aviso «puede retirarlo». |
| Se intenta entregar un título sin registro confirmado o sin documento aprobado. | El sistema bloquea la entrega. |
| El graduado retira el título en ventanilla. | Se coteja el documento, se registra una sola entrega y queda la constancia de recepción. |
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
| 1 · `codex/base` | Coordinar integración. Crear arranque, base de datos, expedientes, estados, datos de prueba, transacciones y auditoría. | Una copia limpia inicia con EXP-017 y EXP-018. Se puede reiniciar la demo sin compartir secretos. |
| 2 · `codex/acceso` | Implementar cuentas locales, sesiones, permisos, alta de Authenticator y validación TOTP. | Dos usuarios usan secretos distintos. Rechazar códigos repetidos, acceso ajeno y operaciones fuera del rol. |
| 3 · `codex/expedientes` | Formularios de Carrera, verificación de Bienestar y firmas. Proveer firma y verificación para 4 y 5. Versionar, devolver, corregir y volver a firmar. | Una corrección invalida las firmas anteriores y exige firmar otra vez. Cada firma identifica responsable, rol y versión. |
| 4 · `codex/emision` | Acta consolidada con tres suscripciones, autorización, generación del título, registro simulado, caducidad, visor, solicitud de entrega con documento notarizado, avisos y retiro. | Un acta incompleta impide autorizar. Una alteración bloquea la emisión. El evento de título caduca la temporal. El aviso «puede retirarlo» exige documento aprobado y registro confirmado. |
| 5 · `codex/consulta` | Implementar permiso QR, cotejo y pruebas de red local. Coordinar topología y diapositivas. | El QR funciona una vez, vence y se puede revocar. Un tercero no recibe el original ni datos adicionales. |

Cada persona entrega también una diapositiva de su módulo con una decisión, una captura real o un diagrama y una prueba. La persona 5 unifica el material. La persona 1 prepara el paquete final y la 2 verifica los hashes desde otra copia.

### 8.2. Dependencias y orden de integración

```mermaid
flowchart TD
  START["Los cinco acuerdan contratos y ejemplos"] --> P1["1 · Base y datos"]
  START --> P2["2 · Sesiones y TOTP"]
  START --> P3["3 · Formularios, Bienestar y firmas"]
  START --> P4["4 · Acta, autorización y emisión"]
  START --> P5["5 · QR y consulta"]
  P1 --> A["Integración A · Acceso con dos cuentas"]
  P2 --> A
  P3 --> B["Integración B · Expediente firmado, corregido y acta suscrita"]
  P4 --> B
  A --> C["Trámite completo con título registrado"]
  B --> C
  C --> D["Prueba de consulta y revocación"]
  P5 --> D
  D --> E["Ensayo, ZIP, diapositivas y hashes"]
```

**Acuerdo inicial.** Fijar los nombres de los campos, los estados y los contratos del apartado 4. La persona 1 entrega dos expedientes ficticios y ejemplos de respuestas. La 2 acuerda con la 5 cómo consumir el TOTP en la misma transacción que crea el QR. La 3 entrega a la 4 y a la 5 las operaciones de firma y verificación. La 4 entrega a la 5 una consulta de vigencia. Mientras faltan módulos, usar respuestas de prueba intercambiables. Retirarlas antes del ensayo, excepto el simulador académico identificado en pantalla.

Trabajar en ramas cortas desde la misma versión de `main`. Cada cambio incluye cómo probarlo, resultado esperado y evidencia sin secretos. Revisiones cruzadas entre 2 y 5, y entre 3 y 4. La persona 1 integra por bloques y la 2 revisa los cambios de base. Solo la 1 coordina modificaciones al esquema compartido. Si una integración falla, conservar la última versión ejecutable y corregir en la rama correspondiente.

### 8.3. Calendario de trabajo y cortes

| Fecha y hora local | Responsables | Resultado que debe quedar listo |
|---|---|---|
| Mar 15, 10:30–11:15 | Todos | Asignar nombres a los cinco frentes, elegir tecnología común, cerrar contratos y repartir pantallas. |
| Mar 15, 11:15–14:00 | 1, 2 y 3 entregan interfaces. 4 y 5 avanzan con ejemplos. | Arranque reproducible, modelo de usuario y contratos de firma y vigencia. |
| Mar 15, 14:00–18:00 | Los cinco en paralelo | Primer recorrido por módulo. Integrar acceso con cuentas de prueba y revisar dependencias. |
| Mar 15, 18:00–20:00 | 1 integra, 3 y 4 demuestran, 2 y 5 prueban | Registrar, firmar, devolver y corregir EXP-017. Validar alta TOTP y consulta con un registro de prueba. Anotar bloqueos. |
| Mié 16, 08:30–12:00 | Todos | Completar firmas, acta, autorización, emisión, registro simulado, caducidad, retiro y QR. Sustituir respuestas temporales entre módulos. |
| Mié 16, 12:00–15:00 | 1 coordina y cada responsable corrige | Ejecutar sección 7 con dos usuarios. Probar alteración, doble emisión, código usado y consulta simultánea. |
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
