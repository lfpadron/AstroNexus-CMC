# ADR-027 — Búsqueda reconstruible y exportación reautorizada

Estado: interpretación F3 de DEC-058 y DEC-061.

PostgreSQL mantiene una proyección textual de metadatos y texto PDF validado, con ponderación y GIN en español. La fuente de verdad es la versión y su archivo; la proyección se puede reconstruir. No se introducen OCR, IA ni un servicio externo de indexación.

Se autorizan versiones antes de buscar, contar, paginar o generar fragmentos. La exportación separa datos agregados y nominales, delimita población actual y eventos históricos y aplica límites explícitos. El libro se serializa fuera del bloqueo y la autorización se comprueba de nuevo antes de entregarlo. Un cambio de permisos provoca rechazo.

Consecuencias: se evita que metadatos o conteos actúen como canales de acceso alternativos. Los filtros se auditan en objetos acotados por separado del contenido. El costo de resolver audiencias y serializar por institución sigue siendo medible; un límite excedido exige filtros más estrechos y no un archivo parcial.
