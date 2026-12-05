# Operación local del catálogo

Ejecutar desde la raíz, con `.env` local protegido y el proveedor Compose documentado en el documento 19. No usar credenciales de migración para el servidor ni para la administración cotidiana. Los comandos del catálogo aceptan solamente los contextos `config.settings.development` y `config.settings.test`; el operador debe comprobar el destino local. Este control no autentica a la persona que controla la máquina.

```powershell
uv sync --locked
uv run python scripts/compose.py up -d db
uv run python backend/manage.py migrate --settings=config.settings.migration
uv run python scripts/grant_runtime.py
uv run python backend/manage.py bootstrap_cmc_catalog --dry-run
uv run python backend/manage.py bootstrap_cmc_catalog --confirm
uv run python backend/manage.py list_real_estate
```

Las migraciones de una base existente requieren primero respaldo y restauración aislada verificados. No repetir ciegamente el paso de migración sobre un destino distinto. El bootstrap autorizado de esta fase ya se ejecutó; su repetición es idempotente.

| Comando | Uso principal |
|---|---|
| bootstrap_cmc_catalog | `--dry-run` o `--confirm`; estructura inicial sin consultorios |
| list_real_estate | Instituciones; `--institution UUID` jerarquía; `--building UUID` resumen |
| create_real_estate | `--kind`, `--parent UUID` cuando aplica, `--code/--identifier`, `--name`, `--confirm` |
| update_real_estate | `--kind`, `--id UUID`, `--name/--address/--description/--sort-order`, `--confirm` |
| set_real_estate_status | `--kind`, `--id UUID`, `--active true/false`, `--confirm` |
| rename_office | `--id UUID --identifier NUEVO --confirm` |
| move_office | `--id UUID --floor UUID --confirm`; mismo edificio |
| office_template | `--building UUID --output ruta.xlsx` |
| import_offices | Flujo obligatorio de revisión y aplicación del documento 27 |
| export_offices | `--output ruta.xlsx`; filtros y formato del documento 27 |

La correlación es un UUID por operación. El actor de auditoría queda nulo, canal `local_admin`: operación de un operador local, cuya identidad humana no se verifica en F1.1. No se inventa un usuario autenticado. El control de la máquina y de sus credenciales sigue siendo parte de la frontera de confianza.

Para ver la demostración:

```powershell
uv run python backend/manage.py run_catalog_demo
```

Abrir `http://127.0.0.1:8000/demo/real-estate/`. Para el portal institucional, `iniciar_sistema.bat` conserva su función de iniciar Astro; no conduce al catálogo operativo. Detener únicamente los servicios de este proyecto con `uv run python scripts/compose.py stop`. Nunca usar `down -v`, borrado de volúmenes ni restauración sobre el origen.
