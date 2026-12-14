# AstroNexus CMC — Preview 0.1 local

Esta guía acompaña una implementación en validación. Consultar `results-F3.1.md` y sus evidencias antes de considerar terminada la entrega. Datos exclusivamente sintéticos; no usar archivos reales. La demostración no es productiva ni un expediente clínico.

## Uso cotidiano

Desde la raíz del proyecto, abrir `start-astronexus.bat` con doble clic. La instancia preparada conserva cuentas, contraseñas cambiadas, permisos, tickets, documentos y lecturas entre arranques. Al estar disponible abre `http://127.0.0.1:8080/`. Para pruebas sin abrir navegador: `start-astronexus.bat --no-open`.

## Control Textual

Abrir `control_tui.bat` con doble clic, incluso desde otra carpeta. Sincroniza el entorno local con `uv sync --locked` y ejecuta `scripts/control_tui.py` como módulo; Textual 8.2.8 queda fijado en `uv.lock` dentro del grupo de desarrollo. No instala herramientas globales ni carga credenciales en la consola. Requiere la instancia Preview ya preparada según esta guía.

| Botón | Disponibilidad y efecto |
|---|---|
| Arrancar Podman | Solo si la máquina existente `astrogatolabs` está detenida. No crea máquinas ni cambia la conexión predeterminada. |
| Construir demo | Podman disponible y proxy/backend detenidos o ausentes, confirmados por la API. Usa `scripts.preview build`. |
| Encender demo | Instancia válida, demo detenida e imágenes construidas para el código actual. Usa `scripts.preview start --no-open`; conserva los datos. |
| Abrir navegador local | Solo cuando la demo está READY; abre el navegador predeterminado en el origen validado. |
| Apagar | Demo encendida, degradada o parcialmente activa. Usa `scripts.preview stop` y conserva la máquina compartida. |
| CSV de usuarios → Excel | Fixture sintético válido y Excel instalado. Genera un archivo nuevo en `.cache/demo-credentials/`, protegido por ACL, y solicita su apertura en Excel. No muestra contraseñas en el registro. |
| Ejecutar respaldo | Instancia válida, demo detenida y Podman disponible. Ejecuta literalmente `backup-astronexus.bat` sin pausa. PostgreSQL debe poder iniciar para respaldar. |
| Cerrar | Cierra únicamente la TUI y conserva el estado de la demo. Se bloquea durante una operación. |

La TUI consulta el estado al abrir, cada **60 segundos** y con F5, siempre en segundo plano. Durante una consulta conserva los botones, el texto y su selección; solo aplica cambios cuando llega un estado distinto. No superpone consultas periódicas y descarta respuestas anteriores a una acción. Vuelve a comprobar el estado antes de ejecutar cada botón. Una consulta fallida no equivale a una demo apagada. Una conexión predeterminada distinta, contenedores ajenos o un bloqueo de operación impiden mutaciones. Construir, encender y respaldar requieren al menos 1 GiB de RAM y 3 GiB de disco libres; el apagado permanece disponible. Los comandos de Preview conservan sus guardianes y bloqueo entre procesos. Durante una operación los botones y Ctrl+Q quedan bloqueados para evitar interrumpir respaldos o construcciones. El cierre forzado de Windows no es una cancelación controlada; revisar el estado al reabrir.

Tab/Shift+Tab recorren los controles; Enter activa el botón enfocado; Ctrl+Q cierra la TUI cuando está libre. Las direcciones **Local** y **Network** son de solo lectura: enfocar el campo, Ctrl+A y Ctrl+C para copiar. Network muestra la IP configurada para las pruebas HTTP; el texto indica si se habilitará al encender o si está activo. `127.0.0.1` solo funciona en la computadora anfitriona. A 80 columnas, los controles y el contenido usan paneles desplazables.

Prueba de apertura sin operar Podman: `control_tui.bat --smoke-test`. La validación automática usa el [piloto de pruebas de Textual](https://textual.textualize.io/guide/testing/); no acredita lector de pantalla ni uso humano de terminal.

## Portal y cuentas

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

El responsable autorizó el 9 de diciembre de 2026 una excepción de **HTTP únicamente para pruebas sintéticas en la misma red**. No habilita producción ni relaja autenticación, permisos o MFA. La configuración inicial sigue siendo loopback; para habilitar la excepción, con la demo apagada:

```powershell
uv run python -m scripts.preview lan-enable --http-test
```

Selecciona la IPv4 de la ruta principal y la máscara real de su interfaz. Puede elegir otra interfaz con `--address 192.168.1.66` (sustituir por su IP vigente). Al encender, Network muestra la dirección completa para pegar en el navegador del celular o tableta. Un cambio de IP o máscara requiere apagar y repetir la configuración. Para volver a loopback, apagar y ejecutar `uv run python -m scripts.preview lan-disable`.

El proceso local `scripts.preview_lan` escucha únicamente en esa IPv4, acepta clientes de esa subred y reenvía a Nginx en loopback. Nginx valida los hosts exactos; Django conserva CSRF y no confía en cabeceras reenviadas. Backend y PostgreSQL no publican nuevos puertos. El proceso limita conexiones y tiempos, no registra contenido, se cierra con «Apagar» y permanece al cerrar solo la TUI. No instala servicios, reglas de firewall ni cambios globales de WSL. Esto evita depender de reglas globales de reenvío de puertos descritas en la [documentación de redes WSL](https://learn.microsoft.com/en-us/windows/wsl/networking).

Conectar ambos dispositivos a la misma red, fuera de una red de invitados con aislamiento. Si Windows o el router bloquean conexiones entrantes, la dirección puede responder desde la computadora y no desde el teléfono; la TUI no afirma verificación desde un dispositivo físico. HTTP transmite tráfico sin cifrar: usar únicamente las cuentas y datos sintéticos de esta demo. La exigencia de HTTPS para operación real permanece.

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
