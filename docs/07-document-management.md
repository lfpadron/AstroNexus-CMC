# Gestión documental — especificación F3

Categorías aprobadas: reglamentos, normatividad, estados contables, estados financieros, comunicados, actas de asamblea, circulares y otros. Aprobación previa configurable por categoría (DEC-006).

```mermaid
stateDiagram-v2
  [*] --> Draft
  Draft --> PendingApproval: categoría requiere aprobación
  Draft --> Published: permiso y categoría sin aprobación
  PendingApproval --> Published: aprobación registrada
  PendingApproval --> Draft: correcciones
  Published --> Superseded: nueva versión publicada
  Published --> Revoked: motivo y autorización
  Published --> Restricted: incidente excepcional
```

Estados conceptuales, sin código. Una versión publicada es inmutable: no editar, sustituir silenciosamente ni borrar por funciones ordinarias. Nueva versión conserva vínculo. Revocación de vigencia y restricción de acceso son eventos distintos; restauración de acceso no altera el archivo.

Registrar UUID de documento y versión, categoría, título, original privado, SHA-256, publicador, timestamp, audiencia, eventos y motivos de revocación/restricción. SHA-256 detecta cambios al comparar con una referencia confiable; por sí sola no prueba autoría ni custodia inviolable.

Vista ordinaria: vigente; anteriores mediante control triangular nativo `<details>/<summary>` operable por teclado y solo con permiso histórico verificado en servidor. DEC-011 ratificada en F0.2: revocados sin sustitución desaparecen de la vista ordinaria y siguen en el histórico autorizado, salvo restricciones excepcionales de privacidad, seguridad u obligaciones legales. Funcionalidad todavía no implementada.

Finanzas según audiencia individual de cada documento (DEC-003), sin acceso automático de administrador de sistemas. Audiencias futuras por institución/campus/torre/piso/consultorio/rol/usuarios; evaluar en lectura, descarga, histórico, exportación, avisos y notificación. Definir precedencia, vigencia y cambios de audiencia antes de implementar.

Incidente: restringir inmediatamente mediante autorización excepcional, detener enlaces/notificaciones/cachés, preservar evidencia mínima segregada, revisión de privacidad, remediar y registrar motivo/actor. Eliminación legal excepcional con revisión competente, autorización institucional y tratamiento de copias/respaldos; no existe promesa de borrado absoluto de todos los backups ni cumplimiento legal integral.

## Implementación documental F3 — actualización autorizada

El mandato F3 autoriza ahora la implementación local descrita en [ciclo documental](58-document-lifecycle.md), [categorías](59-document-category-policy.md), [audiencias](60-document-audiences.md) y [periodos](62-document-periods.md). La fase previa de este documento es histórica. Las categorías disponen de política versionada; la revisión aprobada y sus archivos exactos se revalidan al publicar. No hay publicación de archivos reales sin motor efectivo. La restricción excepcional conserva los hechos y prevalece incluso sobre consulta histórica ordinaria.
