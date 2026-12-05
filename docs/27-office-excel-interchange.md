# Intercambio Excel v1

Formato `astronexus-offices/1`, exclusivamente `.xlsx`. `openpyxl 3.1.5` y `defusedxml` son dependencias productivas bloqueadas; se ejecutaron con Python 3.14.3. La documentación de [openpyxl](https://openpyxl.readthedocs.io/en/stable/) recomienda protección adicional para XML no confiable. La compatibilidad de este proyecto se sustenta además en sus pruebas reales, no en una certificación general de todas las combinaciones de Excel y Python.

La plantilla entregable `outputs/F1.1/plantilla-consultorios-v1.xlsx` contiene Instrucciones, Consultorios vacío y Pisos permitidos según el edificio. Los encabezados de Consultorios están exactamente en A1:D1: **Piso, Consultorio, Descripción, Activo**. El formato tabular comienza en la primera fila para facilitar interoperabilidad; no se añaden títulos o columnas decorativas al área de importación. El ejemplo sintético de 250 filas es otro archivo y no constituye un catálogo oficial.

Piso y Consultorio deben ser texto; escribir `001` como número se rechaza porque sus ceros iniciales ya no pueden recuperarse. Activo admite exactamente `Sí` o `No`. La descripción vacía conserva un valor existente; `--clear-blank-description` solicita borrado explícito y queda incorporado al plan revisado. Una fila totalmente vacía se omite. Las ausencias no borran ni inactivan. Otro piso para el mismo identificador se rechaza; otro identificador se clasifica como alta, nunca como renombrado inferido.

Límites: archivo de 5 MiB, contenido ZIP descomprimido de 25 MiB, 100 entradas, hasta tres hojas permitidas, 5000 filas de datos, cuatro columnas de importación y hasta ocho en hojas auxiliares. Celda máxima de 1000 caracteres antes de límites de dominio; hasta 100 errores de clasificación. Se rechazan fórmulas, macros, vínculos externos, objetos incrustados, ActiveX, entradas ZIP repetidas, DTD/entidades XML, cifrado ZIP, archivos corruptos, hojas/filas/columnas ocultas, celdas combinadas y encabezados extra. Los límites de dimensiones se comprueban también en XML antes de cargar las celdas.

```powershell
$building = '9476dc2e-de16-4b1a-9411-7d7a0e186773'
uv run python backend/manage.py office_template --building $building --output outputs/F1.1/mi-plantilla.xlsx
uv run python backend/manage.py import_offices --building $building --file outputs/F1.1/mi-plantilla.xlsx --dry-run --report reports/F1.1/mi-plan.json
# Revisar mi-plan.json y mi-plan.md antes de continuar.
uv run python backend/manage.py import_offices --building $building --file outputs/F1.1/mi-plantilla.xlsx --plan reports/F1.1/mi-plan.json --apply --confirm --report reports/F1.1/mi-aplicacion.json
```

El UUID mostrado corresponde a la base local de esta ejecución; consultar `list_real_estate` al instalar en otra base. No importar el ejemplo ficticio en el catálogo institucional. Las evidencias de aplicación del ejemplo proceden de bases aisladas sintéticas.

Dry-run no escribe negocio ni auditoría. Registra UTC, versión, edificio, SHA-256 del archivo, estado de ancestros/pisos/consultorios, clasificación CREATE/UPDATE/UNCHANGED/ERROR, conteos, advertencias y huella del plan. Las descripciones se representan por hashes en los diffs para evitar copiar contenido a reportes. El JSON es un comprobante de revisión, no instrucciones ejecutables.

La aplicación vuelve a leer los bytes originales, calcula su hash, toma bloqueos de jerarquía, reconstruye el plan y comprueba también que el comprobante no se haya alterado. Cambiar archivo, contexto, estado, ubicación o datos existentes obliga a otro dry-run. El plan y el negocio se calculan dentro de la misma transacción bloqueada. Cualquier error de datos o auditoría revierte todo. Una reimportación revisada sin cambios conserva UUID y no duplica eventos de cambio; sí registra el resumen de la nueva operación con cero altas/cambios.

```powershell
uv run python backend/manage.py export_offices --building $building --output outputs/F1.1/consulta.xlsx
uv run python backend/manage.py export_offices --building $building --compatible --output outputs/F1.1/importable.xlsx
```

Filtros: `--institution`, `--campus`, `--building`, `--floor`, `--is-active true/false`, `--is-effectively-active true/false`. La exportación de consulta incluye UUID, identificador, descripción, piso, nombre del piso, edificio y estados individual/efectivo. No se acepta como entrada. El formato `--compatible` exige un edificio explícito y conserva las cuatro columnas de importación. Todos los textos se guardan como celdas literales, incluso si comienzan con `=`, `+`, `-` o `@`; no se modifica el texto almacenado en PostgreSQL.

Los reportes contienen identificadores operativos; deben custodiarse localmente. Nunca introducir datos clínicos ni documentos personales. El parser impone límites técnicos; no certifica inocuidad absoluta de cualquier archivo futuro.
