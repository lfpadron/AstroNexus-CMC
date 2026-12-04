# Guía de contenido institucional

Editar únicamente `institution.json` en la raíz para contenido y `frontend/public-site/public/assets/institution/` para archivos autorizados. No incorporar secretos ni documentos internos al directorio public: su contenido se distribuye íntegro. El esquema raíz es la referencia verificable de tipos, límites y campos obligatorios.

## Estados y flujo

`confirmed`: institución confirmó el dato/recurso; `provisional`: material de demostración identificado; `pending`: falta recibir o aprobar; `unavailable`: se conoce que no está disponible. PUBLICATION rechaza cualquier requisito obligatorio que no esté confirmado. No marcar `confirmed` para silenciar un error. Mantener `mode: "DEMO"` durante preparación y revisión.

1. Obtener autorización del responsable institucional y verificar el derecho a usar cada recurso.
2. Copiar recursos públicos autorizados a assets/institution. Usar nombres ASCII con letras, números, guion o guion bajo; extensiones svg, png, jpg/jpeg, webp, avif o ico. Evitar SVG con scripts o enlaces externos.
3. Actualizar el JSON; nunca insertar HTML en los textos. Astro escapa el contenido.
4. Ejecutar validación, build y pruebas; inspeccionar móvil, teclado y lector de pantalla.
5. Registrar las aprobaciones reales antes de completar los campos de publicación. La validación exitosa no despliega ni sustituye aprobación.

## Campos configurables

| Contenido | Campo / instrucción |
|---|---|
| Nombre | `name`, `shortName`; conservar `locale: es-MX`, `timeZone: America/Mexico_City` |
| Logotipo | `brand.logo.src` como `/assets/institution/nombre.svg`, `status`, `alt`, `width`, `height` reales |
| Favicon | `brand.favicon` con archivo oficial; el actual es provisional |
| Fotografías | `photos`: una o dos entradas, mismo contrato, más `caption`; primera prioritaria, segunda diferida |
| Alternativas | Describir información relevante sin inventar personas o edificios; no usar nombre del archivo. No repetir “imagen de” innecesariamente |
| Colores | `brand.colors`: primary, primaryHover, background, surface, text, muted, border, focus; `#RRGGBB` |
| Aprobación de identidad | `brand.status`; `brandStatus` mantiene compatibilidad con demo Django, no es fuente paralela de colores |
| Introducción y descripción | `content.introduction`, `content.about`, `content.eyebrow`, `content.status` |
| Ubicación conocida | `location.campus/tower/city/country`: objeto `status` y `value` |
| Dirección completa | `location.address.lines`: renglones verificados; `status: confirmed` solo tras confirmar la dirección postal completa |
| Teléfono | `contacts.phone.value`: formato internacional `+` y 8–15 dígitos, sin espacios; estado confirmado para generar tel |
| Correo | `contacts.email.value`: correo confirmado y válido; genera mailto solo en ese estado |
| Accesos | `privatePortalUrl`, `administrativePortalUrl`: ruta absoluta local o URL HTTPS autorizada; hoy `/acceso/` |
| Privacidad | `privacy.title`, `privacy.paragraphs` (texto plano por párrafo), `privacy.status`; incorporar únicamente texto aprobado |
| Dominio | `domain.value`: origen HTTPS sin ruta, credenciales, consulta ni fragmento; `domain.status: confirmed` |
| Créditos | `technology.visible` true/false y productLabel/developerLabel; no compiten con la institución |
| Secciones | `sections.about`, `sections.location`, `sections.contact`; no crear páginas vacías futuras |
| Publicación | `publicationAuthorization.approved`, referencia institucional real y approvedAt en UTC `AAAA-MM-DDTHH:MM:SSZ` |

El validador comprueba formatos y existencia de archivos, no veracidad institucional, fechas de aprobación frente a documentación ni calidad legal. Revisar las leyendas al sustituir recursos: no conservar “pendiente” en captions de material confirmado. Los colores nuevos requieren volver a medir contraste; la aprobación del esquema no garantiza contraste.

Para fotografías, entregar tamaños adecuados a pantalla (preferir WebP/AVIF cuando corresponda), dimensiones reales y compresión sin degradar contenido relevante. No hay un pipeline de procesamiento de imágenes adicional. Evitar archivos enormes; registrar origen, derechos y autorización fuera del directorio public si son documentos internos.

## Validar, reconstruir y revisar

Desde la raíz:

```powershell
npm.cmd --prefix frontend/public-site run validate:content
npm.cmd --prefix frontend/public-site run validate:publication
npm.cmd --prefix frontend/public-site run build
npm.cmd --prefix frontend/public-site run test:unit
npm.cmd --prefix frontend/public-site run check:dist
npm.cmd --prefix frontend/public-site run preview -- --host 127.0.0.1 --port 4321
```

`validate:publication` falla actualmente por requisitos pendientes. `build:publication` realiza la misma validación antes de generar salida local; no ejecutarlo como prueba sustituyendo datos reales con datos inventados. Las pruebas sintéticas ya tienen salida aislada. `check:dist` aplica la política actual DEMO sin dependencias/enlaces externos; revisar esa política si posteriormente se autorizan canonical y enlaces HTTPS de producción.

Para Playwright, cerrar preview y detener Compose, luego usar las instrucciones del README. Completar también la guía humana. Si cambia la institución de una implementación futura, adaptar las expectativas de nombre de las pruebas y conservar los requisitos; no editar componentes para cambiar contenido.

## Recursos pendientes de CMC

- Logotipo y favicon oficiales, variantes, derechos y autorización de uso.
- Una o dos fotografías reales autorizadas, dimensiones y textos alternativos/captions revisados.
- Identidad cromática aprobada con contraste revisado.
- Texto institucional definitivo y aprobación de su publicación.
- Dirección postal completa confirmada; “Revolución 1225” solo identifica el campus conocido.
- Teléfono y correo institucionales confirmados.
- Aviso de privacidad aprobado y responsable institucional de su contenido.
- Dominio definitivo y autorización expresa, fechada y trazable de publicación.
- Revisión humana de accesibilidad y decisión sobre infraestructura HTTPS, encabezados y operación.

No se recibieron estos recursos durante F0.2. No agregar servicios, especialidades, médicos, horarios, testimonios ni publicidad no autorizada.
