# Caso 36982 · Certificación universitaria de tercer nivel en Ecuador

**Pregunta de diseño.** ¿Cómo puede una persona graduada que vive fuera de la ciudad acreditar su situación académica sin viajar para consultar el trámite, mientras la universidad comprueba que nadie cambió los datos aprobados?

Esta guía organiza el análisis de cinco integrantes. Los diagramas son propuestas editables en Mermaid. Para empezar, abran la vista previa de Markdown y recorran el caso ficticio **EXP-017**. En cada paso identifiquen quién actúa, qué dato necesita, qué evidencia deja y qué sucede si algo falla.

## 1. Delimitar el trámite antes de dibujarlo

| Documento o evento | Qué significa en el modelo | Qué falta confirmar |
|---|---|---|
| Expediente | Carrera vincula un alumno, un programa y un periodo con la fuente académica. | Sistema oficial, campos obligatorios y responsables de corregirlos. |
| Constancia temporal | Bienestar firma una constancia institucional con ID propio. Describe únicamente hechos comprobados. | Competencia de Bienestar, texto permitido y destinatarios que la aceptan. |
| Resolución de revisión | El comprobador emite su dictamen sobre una versión exacta del expediente. | Quién asigna al revisor y qué pruebas exige. |
| Certificado institucional | Departamento lo genera a partir de datos aprobados. Su ID enlaza una resolución única. | Autoridad firmante y alcance jurídico del certificado. |
| Emisión del título | La institución de educación superior (IES) confirma el evento oficial. En ese instante caduca la constancia temporal. | Fuente, fecha efectiva y forma de sincronización. |
| Registro y entrega | La IES registra el título nacional en el SNIESE antes de entregarlo. El retiro tiene su propio control. | Unidad que registra, constancia de registro y casos que requieren poder notarizado. |

**Plazo comprobado.** El [Reglamento de Régimen Académico del CES, art. 85, p. 24](https://www.ces.gob.ec/wp-content/uploads/2025/05/Reglamento-de-Regimen-Academico.pdf#page=24) fija un término máximo de **45 días desde la emisión del acta consolidada** para que la IES registre el título en el SNIESE antes de la entrega. La [orientación de SENESCYT sobre títulos nacionales](https://siau.senescyt.gob.ec/preguntas-frecuentes/preguntas-frecuentes-registro-de-titulos/) atribuye el ingreso a la IES y resume el inicio como graduación. Registrar ambas fechas por separado y validar el cómputo con Secretaría.

No se identificó un tiempo oficial de evaluación de la constancia de Bienestar por SENESCYT. Tratar esa revisión como interna hasta obtener el procedimiento institucional. Si el título ya existe al graduarse, omitir la constancia. Confirmar también si el certificado final del caso coincide con el título. Mientras se aclara, mantenerlos separados.

### Primera reunión del equipo

1. Pedir a Secretaría un trámite anonimizado y reconstruir el proceso actual por responsable. Anotar esperas, viajes, correcciones, documentos repetidos y fecha de cada hito. No inventar una duración inicial.
2. Acordar qué puede resolverse a distancia. Proponer precarga desde la fuente académica, una bandeja por responsable y avisos sin datos académicos que remitan al portal.
3. Medir por separado el tiempo hasta la constancia, hasta el certificado y hasta el registro. Comparar mediana, percentil 90, viajes por expediente y porcentaje de devoluciones antes y después del piloto. Registrar también intentos de emisión con evidencia inválida.
4. Usar solo datos ficticios. Mantener una lista de decisiones con responsable, fuente, fecha y estado.

| Integrante | Entregable de análisis | Con quién lo contrasta |
|---|---|---|
| 1. Proceso y normativa | Flujo actual y propuesto, plazos y competencias. | 2 verifica la finalidad de cada dato. |
| 2. Privacidad | Inventario, matriz de permisos y riesgos. | 3 traduce permisos a reglas del servidor. |
| 3. Arquitectura | Módulos, estados, contratos y concurrencia. | 4 define el contenido que se firma. |
| 4. Integridad | Firmas, rotación, amenazas MITRE y pruebas de alteración. | 5 comprueba aislamiento de claves y registros. |
| 5. Redes | Topología, rutas, reglas y pruebas de conectividad. | 1 recorre el trámite completo con los demás. |

## 2. Diagramas de flujo

### 2.1. Tramitación y revisión independiente

```mermaid
flowchart TD
  A["Carrera abre EXP-017 con el ID del alumno"] --> B{"¿Coincide con la fuente académica?"}
  B -->|No| C["Carrera corrige en origen y crea otra versión"]
  C --> B
  B -->|Sí| D["Carrera firma la versión y sus evidencias"]
  D --> E{"¿Ya existe título emitido?"}
  E -->|No| F["Bienestar verifica y firma la constancia temporal"]
  E -->|Sí| G["Asignar comprobador independiente"]
  F --> G
  G --> H["Comprobador coteja datos y firma su dictamen"]
  H --> I{"¿Aprueba?"}
  I -->|No| J["Registrar motivo y suspender la constancia afectada"]
  J --> C
  I -->|Sí| K{"¿Versión, firmas y resolución válidas?"}
  K -->|No| L["Bloquear emisión y preservar evidencia"]
  K -->|Sí| M["Departamento firma y genera el certificado"]
  M --> N["Graduado consulta en el visor con marca de agua"]
```

**Qué revisa cada uno.** Carrera comprueba identidad, programa, créditos y requisitos administrativos. Bienestar verifica la firma de Carrera y los hechos del texto temporal. El comprobador contrasta la versión con la fuente original, revisa inconsistencias y adjunta su resolución firmada. Departamento valida esa cadena y genera el documento con una plantilla controlada. Impedir que adjunte un certificado arbitrario evita que sustituya el contenido aprobado.

### 2.2. Vigencia y retiro

Este flujo recibe hechos oficiales aunque la revisión interna siga abierta. La caducidad depende de la emisión del título, incluso si el registro llega después.

```mermaid
flowchart TD
  A["IES confirma emisión del título"] --> B["Registrar fecha efectiva y caducar la temporal en una transacción"]
  B --> C["IES registra el título en el SNIESE"]
  C --> D{"¿Registro confirmado?"}
  D -->|No| E["Mantener retiro pendiente y conciliar con Secretaría"]
  E --> D
  D -->|Sí| F{"¿Retira un tercero?"}
  F -->|No| G["Comprobar identidad del titular"]
  F -->|Sí| H["Graduado carga poder notarizado en cuarentena"]
  H --> I{"¿Archivo seguro y representación válida?"}
  I -->|No| J["Pedir subsanación por el portal"]
  J --> H
  I -->|Sí| K["Unidad de retiro verifica al apoderado"]
  G --> L["Registrar entrega única y cerrar retiro"]
  K --> L
```

La restricción del archivo notarizado al retiro por terceros es una hipótesis de minimización. Validar si el caso exige presentarlo siempre. La unidad de retiro es una función institucional pendiente de asignación. No conceder acceso al poder a todos los revisores.

**Reglas de estado**

- Guardar por separado la versión del expediente, la vigencia de la temporal, la emisión del título, el registro y el retiro. Un fallo de sincronización deja la vigencia por confirmar. No mostrar una constancia como vigente si falta evidencia actual.
- Una corrección conserva el historial, invalida aprobaciones de la versión anterior y exige nuevas firmas. Un documento ya emitido requiere un procedimiento formal de rectificación, con vínculo al reemplazo. Revisar los arts. 86 y 87 del CES para errores e irregularidades.
- Procesar cada evento oficial una sola vez por su identificador. Bloquear la emisión concurrente con una restricción única por expediente, versión y tipo. Si llega dos veces la misma solicitud, devolver el resultado existente.

## 3. Matrices de privacidad

### 3.1. Datos, finalidad y conservación

Antes de implementar, documentar por fila la base de legitimación aplicable del art. 7 de la LOPDP, la autoridad responsable y el plazo institucional de archivo. Para las funciones académicas, verificar obligación legal o ejercicio de potestades públicas según corresponda. No presumir que el consentimiento cubre todo el trámite.

| Datos mínimos | Finalidad y procedencia | Exposición que se debe evitar | Criterio de conservación propuesto |
|---|---|---|---|
| ID interno, nombre y programa | Vincular al graduado desde el sistema académico. | Cédula completa en avisos o enlaces. | Según tabla de archivo académico. |
| Estado de requisitos y referencia al acta | Demostrar elegibilidad desde la fuente oficial. | Historial de notas completo si basta el estado. | Conservar evidencia exigida y eliminar copias de trabajo. |
| Resolución, versión, huella y firma | Reconstruir quién avaló qué contenido. | Adjuntos originales en el visor o en correos. | Preservar con evidencia de validación para rectificaciones. |
| Poder y datos del representante | Autorizar el retiro delegado. | Acceso desde las bandejas académicas. | Restringir tras la entrega y depurar conforme a archivo y reclamaciones. |
| ID de actor, acción, hora y resultado | Investigar accesos y cambios. | Contraseñas, tokens y contenido de archivos en registros. | Periodo justificado por riesgo, con preservación por incidente. |

### 3.2. Permisos efectivos por rol

Cada celda indica el máximo permitido. **—** significa denegar. El servidor debe comprobar identidad, red, pertenencia o asignación, etapa y versión en cada solicitud. La interfaz solo refleja esos permisos.

| Actor | Expediente | Temporal | Dictamen | Certificado | Poder | Motivo y alcance |
|---|---|---|---|---|---|---|
| Dirección de carrera | Crear, corregir y firmar | Estado | Motivo de devolución | Estado | — | Solo su carrera y alumnos asignados. |
| Bienestar | Ver requisitos mínimos | Emitir y firmar | — | Estado | — | Acreditar la situación transitoria. |
| Comprobador | Ver versión asignada | Ver | Cargar y firmar | — | — | Contrastar sin modificar el expediente ni descargar originales. |
| Dirección de departamento | Ver versión aprobada | Estado | Consultar y validar | Generar y firmar | — | Solo su departamento, sin subir adjuntos. |
| Graduado | Ver estado propio | Visor propio | Motivo pertinente | Visor propio | Cargar el propio | Consultar y gestionar su retiro. |
| Personal habilitado para retiro | Identidad mínima | — | — | Ver estado de registro | Ver y validar | Solo retiros asignados. |

**Ejemplo.** Si un comprobador cambia de asignación, su sesión pierde acceso al expediente anterior. Agregar otro comprobador consiste en asignarle el rol y el expediente con fecha de caducidad. Rechazar que quien preparó el caso revise o emita ese mismo expediente, incluso si acumula roles.

El visor entrega una representación limitada con identificador de sesión, fecha y marca de agua. Evitar enlaces al original, caché compartida y rutas de exportación. Una captura o fotografía sigue siendo posible. La marca disuade y facilita atribución, sin garantizar confidencialidad absoluta.

**Consulta externa autorizada.** Un tercero con un QR vigente solo puede comprobar la coincidencia de los datos que ya conoce. No puede consultar los recursos de la matriz académica. El graduado puede revocar la consulta desde su visor. Ver el apartado 4.2.

### 3.3. Riesgos para las personas y controles MITRE ATT&CK

Estimación inicial para discutir, sin mediciones reales. Probabilidad e impacto van de 1 a 3. Multiplicarlos para priorizar de 1 a 2 bajo, de 3 a 4 medio y de 6 a 9 alto. Revaluar tras probar los controles. MITRE describe comportamientos adversarios y mitigaciones. La valoración de privacidad corresponde al equipo.

| Escenario y daño | P × I | Prevención propuesta | Evidencia y responsable |
|---|---|---|---|
| [T1078](https://attack.mitre.org/techniques/T1078/) Cuenta legítima comprometida expone expedientes. | 2 × 3 = 6 | [M1032](https://attack.mitre.org/mitigations/M1032/) MFA para personal, sesiones breves y asignación individual. | Seguridad revisa accesos inusuales y revoca sesiones. |
| [T1565.001](https://attack.mitre.org/techniques/T1565/001/) Alguien altera una carrera y provoca una certificación errónea. | 2 × 3 = 6 | [M1022](https://attack.mitre.org/mitigations/M1022/) Permisos mínimos, versiones y firmas verificadas antes de emitir. | Departamento bloquea la discrepancia y conserva ambas huellas. |
| [T1040](https://attack.mitre.org/techniques/T1040/) Intercepción de datos del apoderado. | 2 × 3 = 6 | [M1041](https://attack.mitre.org/mitigations/M1041/) Cifrado de comunicaciones y validación del servidor. | Redes comprueba que el servicio rechace conexiones sin cifrar. |
| Un aviso revela datos personales a un destinatario incorrecto. | 2 × 2 = 4 | Aviso genérico, sin adjuntos, con consulta autenticada. | Bienestar revisa una muestra de avisos de prueba. |
| Un servicio caído impide acreditar la graduación. | 2 × 2 = 4 | Cola de reintentos, respaldo aislado y canal de atención. | Operaciones ensaya recuperación sin duplicar emisiones. |

Ante un incidente, restringir accesos, preservar evidencia, evaluar daños y escalar al responsable de protección de datos para determinar las notificaciones aplicables. Una matriz preliminar no sustituye una evaluación de impacto cuando sea exigible.

## 4. Arquitectura modular propuesta

Comenzar con una aplicación modular y una base transaccional. Las cajas internas representan responsabilidades separadas en el código. Solo los servicios que cruzan una frontera de red necesitan reglas de firewall.

```mermaid
flowchart TB
  UI["Portal y visor"] --> P["Proxy de acceso"]
  P --> A
  subgraph APP["Aplicación institucional"]
    A["Identidad y autorización"] --> B["Expedientes y versiones"]
    A --> C["Bandeja de revisión"]
    A --> D["Emisión y vigencia"]
    A --> E["Retiro y custodia"]
    A --> Q["Validación de títulos por QR"]
    A --> T["Segundo factor TOTP"]
    Q --> F
    B --> F["Motor de estados y reglas"]
    C --> F
    D --> F
    E --> F
    F --> G["Adaptador criptográfico"]
    F --> H["Adaptador académico y de registro"]
    F --> I["Auditoría y avisos"]
  end
  F --> DB[("Base transaccional")]
  C --> V["Bóveda y cuarentena"]
  E --> V
  G --> K["Servicio de claves y firma"]
  T --> K
  H --> S["Fuente institucional o simulador"]
  I --> L["Registro de auditoría separado"]
```

| Contrato | Entrada | Respuesta o condición |
|---|---|---|
| Autorizar | Sujeto, acción, recurso, zona y estado. | Denegar por defecto. Registrar también intentos rechazados. |
| Revisar | Expediente, versión, huella, decisión y motivo. | Resolución única vinculada al firmante y al contenido exacto. |
| Emitir | Referencia a la resolución y versión esperada. | Revalidar dentro de la transacción. Generar desde la plantilla. |
| Consultar vigencia | ID opaco del documento y usuario autorizado. | Estado actual, fecha y representación mínima. |
| Autorizar consulta | Titular autenticado, segundo factor y título propio registrado. | Emitir QR temporal vinculado a la versión vigente. |
| Validar título | Referencia temporal y datos declarados por el tercero. | Informar coincidencia o imposibilidad de validar sin revelar el expediente. |
| Conciliar | Evento institucional, ID de origen y fecha efectiva. | Aplicar una vez y señalar inconsistencias para revisión. |

En el prototipo, simular la fuente oficial y el registro con eventos ficticios. La propuesta no presupone una API pública del SNIESE. Una integración real exige habilitación institucional. Para adjuntos, aplicar [controles OWASP de carga](https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html), validar formato real y tamaño, aislar y analizar antes de mostrar. Conservar el original firmado intacto y generar el visor desde una copia segura.

### 4.1. Criptografía por finalidad

| Necesidad | Elección inicial | Razón |
|---|---|---|
| Inicio de sesión | Identidad institucional y MFA para personal. Si existen contraseñas locales, Argon2id con sal única y coste ajustado. | SHA-256 solo es demasiado rápido para almacenar contraseñas. Evitar pedir otra vez el segundo factor en cada lectura. |
| Integridad | SHA-256 sobre bytes exactos de cada adjunto y sobre una representación estable de los datos. | Permite comparar versiones. Si alguien puede sustituir datos y huella, hace falta una firma verificable. |
| Autoría | Para la demostración, ECDSA P-256 con SHA-256 y claves distintas por firmante. | Vincular identidad, decisión y contenido. Para uso oficial, validar el perfil de firma, certificados, revocación y requisitos jurídicos aplicables. |
| Confidencialidad | TLS 1.3 en tránsito y AES-256-GCM con nonce único por clave en reposo. | Proteger comunicaciones y archivos. Separar claves y datos. |

**Qué firmar.** Incluir ID del expediente, versión, tipo de documento, identificador del firmante, rol, fecha, huellas de anexos, decisión, ID de resolución cuando exista y referencia a la firma previa. Proteger también los identificadores de algoritmo y clave. Una firma válida acredita integridad y vinculación a la clave. El cotejo con la fuente académica detecta información falsa desde el origen.

**Cómo cambiar de algoritmo.** Encapsular firmar, verificar, cifrar y descifrar en un proveedor configurable. Mantener una lista permitida en servidor. Inventariar documentos y claves, probar el proveedor nuevo y emitir con la nueva versión. Mantener verificación histórica controlada con claves públicas y evidencia de tiempo. Ante compromiso o retiro inseguro, suspender confianza, evaluar alcance y volver a emitir según política. Probar la migración con documentos antiguos y nuevos antes de retirar claves. Revisar periódicamente [NIST FIPS 186-5](https://csrc.nist.gov/pubs/fips/186-5/final), [NIST CSWP 39](https://csrc.nist.gov/pubs/cswp/39/upd1/considerations-for-achieving-crypto-agility/final) y [OWASP sobre contraseñas](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html).

### 4.2. Módulo de validación de títulos por QR y Google Authenticator

**Ejemplo de uso.** Durante una entrevista a distancia, la graduada abre su título en el visor y selecciona «Compartir verificación». Confirma la operación con Google Authenticator y muestra un QR temporal. La empresa lo escanea con la cámara del teléfono y comprueba los datos que recibió de la graduada. No tiene que crear una cuenta, instalar Authenticator ni pedirle su código personal.

| Elemento | Quién lo usa | Qué permite comprobar |
|---|---|---|
| QR privado de configuración | El titular lo escanea una vez con Authenticator. | Vincula la aplicación a la cuenta. Contiene un secreto y nunca debe aparecer en el título. |
| Código temporal de un solo uso (TOTP) | El titular lo introduce en el portal institucional después de iniciar sesión. | Demuestra acceso al segundo factor al autorizar la consulta. No firma el título. |
| QR de consulta | El tercero lo abre en el navegador. | Permite cotejar datos con la versión firmada y el estado de registro que conoce la IES. |

**Flujo propuesto para EXP-017**

```mermaid
flowchart TD
  A["Graduada solicita compartir su título"] --> B{"¿Es propio, está registrado y sigue vigente?"}
  B -->|No| C["Denegar y mostrar el motivo solo a la titular"]
  B -->|Sí| D["Confirmar con TOTP en el portal de la IES"]
  D --> E{"¿Código válido y sin usar?"}
  E -->|No| F["Rechazar y limitar intentos"]
  E -->|Sí| G["Mostrar QR de consulta por cinco minutos"]
  G --> H["Tercero escanea e ingresa los datos a cotejar"]
  H --> I{"¿Referencia vigente y disponible?"}
  I -->|No| J["Consulta no disponible"]
  I -->|Sí| K["Consumir referencia y revalidar firma, versión y registro"]
  K --> L{"¿Evidencia vigente y datos coincidentes?"}
  L -->|Sí| M["Confirmar coincidencia con la IES y hora de consulta"]
  L -->|No| N["No se pudo validar. Registrar el motivo internamente"]
```

**Reglas de diseño para discutir**

1. **Alta del segundo factor.** Tras verificar la identidad, generar un secreto aleatorio por cuenta y construir el QR dentro del sistema. Confirmar el primer código antes de activar el factor. Cifrar el secreto con una clave protegida, excluirlo de registros y respaldar la recuperación con códigos de un solo uso. Ante pérdida del teléfono, verificar identidad, revocar el factor anterior y notificar el cambio.
2. **Uso proporcional.** Proponer seis dígitos cada 30 segundos, reloj sincronizado y rechazo de códigos ya aceptados. Limitar intentos por cuenta y origen. Pedir el factor al compartir, sin repetirlo en cada lectura. Si el proveedor institucional ya ofrece MFA, aprovechar su verificación reforzada. TOTP es susceptible al phishing. Para firmantes con mayores privilegios, evaluar llaves de seguridad resistentes al phishing.
3. **Emisión del QR.** Generar una referencia aleatoria de al menos 128 bits, guardar su huella SHA-256 y asociarla a la versión, finalidad, caducidad y estado de uso. Un ejemplo ficticio es `https://verificar.ies.example/#referencia-aleatoria`. El QR no contiene cédula, nombre, PDF, secreto TOTP ni una ruta al archivo. La vigencia de cinco minutos es una decisión de diseño. Al vencer el QR, el título conserva su vigencia.
4. **Consulta única.** El tercero comprueba el dominio e introduce nombre del titular, denominación del título y número de registro. El navegador envía la referencia y los campos por HTTPS mediante POST. Abrir la página no consume el permiso. Consumirlo atómicamente al enviar el formulario y permitir al titular anularlo antes. Comparar los campos normalizados con el registro firmado, sin guardar las entradas en bitácoras ni revelar qué campo falló. Así, copiar un QR legítimo a un título con otro nombre no produce una coincidencia.
5. **Alcance del resultado.** Verificar la firma y consultar de nuevo la vigencia al responder. Si la fuente está desactualizada, el documento cambió o faltan pruebas, evitar darlo por válido. Mostrar emisor, resultado y fecha de comprobación, sin expediente ni descarga. El cotejo cubre los campos ingresados. No autentica una captura completa. En el prototipo rotular el resultado como simulado y ofrecer la [consulta oficial de títulos](https://titulos-edusuperior.minedec.gob.ec/consulta-titulos-web/faces/vista/consulta/inicio.xhtml) por separado.

El diseño toma como referencias [Google Authenticator](https://support.google.com/accounts/answer/1066447?hl=es), [RFC 6238, apartados 5 y 6](https://www.rfc-editor.org/rfc/rfc6238.html#section-5.2) y [NIST SP 800-63B-4, autenticadores OTP](https://pages.nist.gov/800-63-4/sp800-63b.html#single-factor-otp).

## 5. Diagrama de red, enrutamiento y firewall

Diseño lógico de laboratorio con direcciones de ejemplo. El firewall central enruta entre todas las zonas. Las flechas representan sesiones permitidas que atraviesan el firewall. El personal remoto se conecta por VPN con MFA y recibe una dirección de la zona de personal. El graduado usa HTTPS desde fuera de la universidad.

```mermaid
flowchart TB
  U["Graduado o tercero con QR"] -->|HTTPS 443| FW["Firewall central y acceso VPN"]
  P["Personal remoto"] -->|VPN TLS 443| FW
  LAN["Personal 10.36.10.0/24"] --> FW
  FW -->|DNAT 443| W["DMZ · Portal público 10.36.20.10"]
  FW -->|Solo personal 443| R["DMZ · Portal interno 10.36.20.11"]
  W -->|8443| A["Aplicación 10.36.30.10"]
  R -->|8443| A
  A -->|5432| D["Datos 10.36.40.10"]
  A -->|443| V["Bóveda 10.36.50.10"]
  A -->|443| K["Firma 10.36.60.10"]
  A -->|6514| L["Auditoría 10.36.70.10"]
  A -->|443| S["Simulador académico 10.36.80.10"]
```

### 5.1. Tabla de enrutamiento del firewall

| Destino | Interfaz | Siguiente salto | Uso |
|---|---|---|---|
| 0.0.0.0/0 | WAN 192.0.2.2/30 | 192.0.2.1 | Salida al proveedor de laboratorio. |
| 192.0.2.0/30 | WAN | Directo | Enlace al proveedor. |
| 10.36.10.0/24 | VLAN 10 | Directo | Personal institucional. |
| 10.36.20.0/24 | VLAN 20 | Directo | Proxies de la DMZ. |
| 10.36.30.0/24 | VLAN 30 | Directo | Servidor de aplicación. |
| 10.36.40.0/24 | VLAN 40 | Directo | Base de datos. |
| 10.36.50.0/24 | VLAN 50 | Directo | Bóveda documental. |
| 10.36.60.0/24 | VLAN 60 | Directo | Servicio de firma. |
| 10.36.70.0/24 | VLAN 70 | Directo | Auditoría. |
| 10.36.80.0/24 | VLAN 80 | Directo | Integración simulada. |

Cada VLAN usa la dirección .1 de su subred como puerta de enlace. Para simplificar la maqueta, la VPN usa un tramo reservado de la VLAN 10 mediante puente controlado. Publicar el portal en 192.0.2.2 y terminar la VPN en otra dirección pública de laboratorio, 198.51.100.10/32, enrutada por el proveedor al firewall como IP local adicional. No confundir una ruta disponible con permiso para usarla.

### 5.2. Reglas de firewall en orden

| Origen | Destino | TCP | Decisión y propósito |
|---|---|---|---|
| Sesión permitida | Retorno establecido | Dinámico | Permitir respuestas con seguimiento de estado. |
| Internet | 192.0.2.2 | 443 | Traducir destino a 10.36.20.10 para el portal del graduado y la consulta por QR. |
| Personal remoto | 198.51.100.10 | 443 | Permitir negociación VPN y exigir autenticación. |
| VLAN 10 | 10.36.20.11 | 443 | Permitir portal interno. |
| Ambos proxies | 10.36.30.10 | 8443 | Permitir API con TLS mutuo y políticas por proxy. |
| Aplicación | 10.36.40.10 | 5432 | Permitir PostgreSQL con TLS. |
| Aplicación | 10.36.50.10, 10.36.60.10 y 10.36.80.10 | 443 | Permitir servicios internos autenticados. |
| Aplicación | 10.36.70.10 | 6514 | Enviar eventos por syslog sobre TLS. |
| Cualquier otro | Cualquier destino | Todos los protocolos | Denegar y registrar con límite de frecuencia. |

Aislar los proxies entre sí mediante firewall de host o puertos aislados, porque comparten VLAN. El proxy público expone las operaciones autenticadas del graduado y la consulta limitada por QR, ambas por HTTPS 443. El verificador no requiere puertos nuevos ni conexión del servidor con Google. El proxy limita la frecuencia de solicitudes y elimina cabeceras de identidad aportadas por el cliente. La API identifica al proxy por certificado y vuelve a autorizar al usuario. La red restringe el canal y la aplicación decide sobre el expediente. Para un despliegue real faltaría precisar DNS, sincronización horaria, identidad, avisos y validación de certificados con destinos autorizados.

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
| Carrera firma la versión 1 y Bienestar emite la temporal. | El alumno consulta desde fuera sin viajar. El visor identifica la constancia y su vigencia. |
| El comprobador observa un error y Carrera prepara la versión 2. | La resolución anterior no sirve para emitir. La observación queda en el historial. |
| Se presenta una copia de prueba alterada después de la firma. | Falla la verificación, se bloquea la emisión y queda un evento auditable. |
| Departamento procesa dos veces la misma aprobación. | Existe un solo certificado vinculado a la resolución. |
| El titular de EXP-017 intenta consultar EXP-018 o un revisor pide el original. | Ambos reciben una denegación sin información del otro expediente ni enlace de descarga. |
| La IES confirma emisión y el registro sigue pendiente. | La temporal caduca inmediatamente y el retiro continúa bloqueado. |
| Un graduado intenta llegar al portal interno o a la base. | El firewall deniega. Un administrativo autorizado por VPN puede abrir su bandeja. |
| Cambia la clave de firma. | Se identifica la clave nueva y se verifica la evidencia histórica conforme a la política. |
| La graduada comparte el QR y el tercero ingresa los datos correctos. | Obtiene una confirmación fechada sin acceso al original. |
| El tercero usa el QR con un nombre alterado o el título cambia de versión tras compartirlo. | El sistema no confirma la coincidencia. |
| Se reutiliza el TOTP o se intenta abrir una consulta vencida, revocada o consumida. | El sistema rechaza el intento sin cambiar la vigencia del título. |

**Criterio para pasar al prototipo.** Cada flecha del flujo debe tener responsable, permiso, canal de red, evidencia y respuesta al fallo. Resolver con el docente las competencias de Bienestar y Departamento, el alcance de la constancia, la relación del certificado con el título y el requisito notarial. Registrar como pendientes las decisiones que aún carezcan de respaldo institucional.
