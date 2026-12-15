# Trabajo compartido en el caso 36982

Antes de implementar, lee los apartados 2, 4, 7 y 8 del README. Crea la rama asignada cuando empieces tu módulo. Julio coordina la integración en `main`.

| Integrante | Rama | Responsabilidad | Módulo sugerido |
|---|---|---|---|
| Julio | `base-integracion` | Arranque, SQLite, esquema, datos ficticios, auditoría e integración. | `caso36982/db.py`, `caso36982/schema.sql`, Docker y registro de módulos. |
| Jordy | `emision-retiro` | Acta, autorización de Departamento, registro simulado, conciliación, legalización, avisos y retiro. | `caso36982/emision/` |
| David | `acceso` | Cuentas, sesiones, permisos y TOTP local. | `caso36982/acceso/` |
| Danny | `consulta-qr` | QR estable, cotejo temporal, pruebas de consulta y topología para la exposición. | `caso36982/consulta/` |
| Doménica | `expedientes` | Formularios de Carrera, revisión del expediente para autorizar la constancia, versiones y firmas de prueba. | `caso36982/expedientes/` |

## Crear una rama y publicar cambios

Desde una copia con el árbol limpio, actualiza `main` y crea la rama de tu módulo. Este ejemplo usa `expedientes`.

```powershell
git switch main
git pull --ff-only origin main
git switch -c expedientes
```

Con el primer commit del módulo listo, publícalo con `git push -u origin expedientes` y abre un PR hacia `main` al completar el trabajo.

## Acuerdos de integración

- Mantén las rutas y plantillas en tu módulo. Usa un Blueprint cuando el módulo necesite rutas y acuerda con Julio su registro en `create_app`.
- Usa `get_db()` para la conexión por solicitud. Entrega a Julio los cambios de esquema que requiera tu módulo. Conserva los datos existentes al integrar.
- Acuerda primero los límites entre módulos. David define la identidad de sesión y la validación TOTP con Danny. Doménica comparte firma y verificación con Jordy. Jordy comparte consulta de estado y vigencia con Danny.
- Usa EXP-017 y EXP-018 con datos ficticios. Guarda claves, semillas TOTP y archivos privados fuera del repositorio. Mantén las rutas de expedientes detrás de autorización.
- Abre un PR hacia `main` con instrucciones para probarlo y el resultado observado. David y Danny se revisan entre sí. Doménica y Jordy hacen lo mismo. Julio revisa el esquema y coordina la fusión.
- Si tu código depende de una rama pendiente, acuerda la interfaz y prueba tu módulo con datos de prueba. Al integrar, comprueba el flujo con la implementación real de los demás módulos.
