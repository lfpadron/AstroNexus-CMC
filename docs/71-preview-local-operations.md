# AstroNexus CMC — Preview 0.1 local

Esta guía acompaña una implementación en validación. Consultar `results-F3.1.md` y sus evidencias antes de considerar terminada la entrega. Datos exclusivamente sintéticos; no usar archivos reales. La demostración no es productiva ni un expediente clínico.

## Uso cotidiano

Desde la raíz del proyecto, abrir `start-astronexus.bat` con doble clic. La instancia preparada conserva cuentas, contraseñas cambiadas, permisos, tickets, documentos y lecturas entre arranques. Al estar disponible abre `http://127.0.0.1:8080/`. Para pruebas sin abrir navegador: `start-astronexus.bat --no-open`.

Los accesos «Médicos y propietarios» y «Acceso administrativo» conducen al mismo login. La selección de un botón no asigna un rol. La página privada presenta funciones y contadores de su ámbito. El administrador técnico no obtiene por su rol acceso a tickets ni documentos.

`show-demo-users.bat` genera un CSV privado con la instancia, correo, contraseña inicial, roles iniciales, escenario, MFA y notas de vigencia. No contiene semillas MFA ni enlaces de invitación. Si cambió una contraseña o un permiso en el portal, use el dato vigente; el CSV conserva los datos iniciales. Admin2/admin3 tienen continuidad sintética preparada por 90 días, sujeta a las reglas 4/3 y MFA. El suplente requiere habilitación vigente.

Perfiles sugeridos: doctor (médico ocupante), owner (propietario), staff (mantenimiento), cleaner (limpieza), manager (responsable/editor), supervisor (supervisión/aprobación), publisher (publicación), coordinator (coordinación/custodia), committee (comité), multiple (múltiples relaciones) y admin2 (administración técnica). Todos operan sobre la misma instancia.

Al terminar, abrir `stop-astronexus.bat`. Conserva la instancia y no detiene la máquina Podman compartida. PostgreSQL solo se detiene si el lanzador lo había iniciado y no quedan otros clientes. `status-astronexus.bat` informa el estado y las reservas sin credenciales.

| Estado | Significado |
|---|---|
| READY | La demostración sintética loopback responde; no significa preparación productiva. |
| DEGRADED | El portal público responde, pero el acceso privado no está disponible. |
| STOPPED | Proxy y backend Preview detenidos; puede existir PostgreSQL compartido activo. |
| BLOCKED | Un guardián, referencia o prerrequisito impide la operación. |
| ERROR | La operación o disponibilidad no coincide con lo esperado. |

## Preparación explícita

Se requieren Python 3.14, uv, Node/npm locales ya documentados y la máquina Podman existente `astrogatolabs`. No se instala software global. Desde PowerShell:

```powershell
$env:UV_CACHE_DIR = Join-Path $PWD '.cache/uv-pristine'
uv sync --locked
uv run python -m scripts.preview prepare
uv run python -m scripts.preview build
```

La preparación requiere la demo F3 detenida, al menos 1 GiB de RAM disponible y 3 GiB de disco; las guardias adicionales de antimalware se conservan. No se cambian puertos ante conflicto. Un puerto distinto requiere preparación explícita con `--port`, conservada en la referencia. La referencia activa privada está en `.cache/preview/active.json`; no editarla manualmente. El arranque ordinario no prepara otra instancia.

## Respaldo, restauración y nueva demostración

Detener la demostración y abrir `backup-astronexus.bat`. El respaldo contiene dump, archivos y manifiesto; la clave queda en custodia local separada. Conservar ambos. Una copia local no es custodia independiente. El comando informa el identificador del respaldo; no afirma recuperación funcional por haber creado un dump.

Restaurar en un destino nuevo, manteniendo activa la referencia anterior:

```powershell
uv run python -m scripts.preview restore --backup IDENTIFICADOR_DEL_RESPALDO
```

`reset-demo.bat` muestra la instancia anterior y solicita escribir `REINICIAR`. Crea una nueva copia, valida y cambia la referencia al final. Conserva bases, claves y archivos anteriores; ante un fallo conserva la referencia activa. Para volver a una instancia compatible, con la demo detenida:

```powershell
uv run python -m scripts.preview select --instance UUID_DE_LA_INSTANCIA
```

Las operaciones usan un bloqueo del sistema operativo. Si se interrumpe el proceso, se libera al finalizar; no borre archivos de bloqueo por su antigüedad. Compruebe que no hay una operación todavía activa y repita la operación correspondiente.

## LAN y dispositivos

LAN está deshabilitada y BLOCKED hasta disponer de HTTPS confiable y restricción de red verificable. `uv run python -m scripts.preview lan-enable` informa el bloqueo; `lan-disable` confirma loopback. No se modifica el firewall ni se instala una autoridad certificadora.

Cuando se autorice y configure esa modalidad, el responsable deberá identificar la interfaz y red permitidas, configurar un certificado cuyo nombre coincida con el host y cuya cadena sea confiable para cada dispositivo, conectar el teléfono a la misma red y verificar la conexión sin advertencias. No se debe continuar ignorando avisos de certificado. Usar cuentas sintéticas y los mismos flujos de MFA. Las pruebas de viewport móvil no acreditan uso de un teléfono físico.

## Problemas comunes

- Memoria o disco insuficientes: cierre aplicaciones no necesarias o libere espacio por medios propios; el lanzador no borra artefactos. No reduzca las guardias para lograr PASS.
- Puerto ocupado: cierre únicamente el proceso que reconozca o prepare explícitamente otro puerto. El lanzador no mata procesos ajenos.
- Podman no disponible: comprobar la máquina existente y su conexión; no crear otra máquina ni cambiar valores globales por ensayo.
- Referencia, clave o archivo faltante: conservar todo; revisar el inventario o restaurar a otro destino. No sustituir claves a ciegas.
- Login inválido: comprobar la instancia y si cambió la contraseña. La cuenta suspendida y la invitación pendiente son casos de prueba distintos de una cuenta activa.
- Administrador sin facultades: comprobar vigencia, vacaciones, suplencia y MFA; la cuenta no concede por sí sola habilitación.
- Exportación sin éxito: conservar filtros, revisar permisos e identidad reciente y repetir cuando termine la solicitud. El aviso de éxito no acredita que el archivo se haya guardado.
- Archivos rechazados: solo se permiten bytes sintéticos exactos autorizados. El motor real sigue pendiente; no quitar controles.

No se ejecutan cierres o publicaciones programadas en segundo plano. Los comandos existentes se aplican manualmente a la base y directorios de la instancia activa mediante su referencia, no sobre la base original; no son necesarios para operaciones interactivas ordinarias.

## Tareas manuales sobre la instancia activa

Con la demostración iniciada, la referencia validada selecciona el backend y su volumen privado Linux. La revisión no aplica cambios:

```powershell
uv run python -m scripts.preview tasks --task close-tickets
uv run python -m scripts.preview tasks --task publish-documents
```

Para aplicar explícitamente, agregar `--apply --confirm` al comando correspondiente. Las operaciones se acotan a 100 registros, conservan auditoría y no crean un ejecutor persistente. Las publicaciones conservan evidencia en una ejecución nueva de `reports/F3.1/runs/`; verificar el estado desde el portal y esa evidencia. El cierre conserva folio, ciclos e historial. No se ejecutan estas tareas al iniciar la laptop ni la demo.

## Custodia de archivos privados

Cada instancia conserva un volumen Linux propio `astronexus-preview-UUID-private`. Mientras está activa, ese volumen contiene los archivos operativos. `stop` y `backup` conservan snapshots verificados en el directorio privado de esa instancia y actualizan la copia local de Windows. No borrar el volumen, la clave ni las copias retenidas. La restauración crea destinos nuevos y nunca reemplaza el origen.
