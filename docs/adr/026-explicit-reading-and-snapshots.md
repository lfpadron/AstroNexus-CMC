# ADR-026 — Confirmación expresa y fotografía del actor

Estado: interpretación F3 de DEC-055–059 y DEC-062.

La entrega del archivo usa POST y es distinta de la confirmación. El servidor exige consulta o descarga previa de la misma persona y versión, casilla expresa y autorización vigente. Usuario+versión es único. Una repetición devuelve el hecho ya registrado sin duplicarlo.

Se fotografían todas las relaciones activas aplicables al actor, no solamente la que concedió acceso. La fotografía distingue vínculo, oficina, códigos históricos, entidad representada y contribución a la autorización. Los indicadores institucionales cuentan UUID de personas y las relaciones se exportan en otra hoja.

Consecuencias: el representante no confirma por el representado, varias oficinas no multiplican confirmaciones y una relación terminada no reescribe historia. La entrega registrada indica que el servidor inició una respuesta autorizada; no prueba descarga completa, comprensión ni firma jurídica. El seguimiento desactivado no crea eventos individuales de lectura.
