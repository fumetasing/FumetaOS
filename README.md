# FumetaOS

Framework de administración y automatización de un servidor doméstico Ubuntu,
integrado con CasaOS, Docker, almacenamiento SMB, copias y Telegram.
No es una distribución Linux ni sustituye a Ubuntu o CasaOS.

La versión se lee de `VERSION`. El nombre utilizado en las publicaciones es
**FumetaOS vX.Y.Z**; las rutas y comandos mantienen `fumetaos`.

## Documentación actual

- [Arquitectura de FumetaOS](docs/ARQUITECTURA.md).
- [Recuperación y migración](docs/RECUPERACION.md).
- [Ajustes locales del servidor](docs/AJUSTES-SERVIDOR.md).
- [Historial de cambios](CHANGELOG.md).

La guía describe el código y las dependencias. El inventario de cada servidor
se conserva por separado.

## Componentes

- `bin/`: interfaz y tareas de operación.
- `core/`: configuración común, servicios, aplicaciones, eventos y sesiones SSH.
- `modules/monitor/`: comprobaciones que alimentan el informe de salud.
- `apps/`: definiciones históricas de Jellyfin y Transmission; **no son los
  Compose de producción actuales**. No usarlas para recrear los contenedores sin
  revisar sus rutas, imagen y puertos.
- `services/`: unidades y timers de systemd.
- `install/`: instalación y actualización desde el paquete preparado.
- `config/`: estructura y ejemplos; la configuración efectiva está en
  `/opt/fumetaos/config` y puede contener secretos.
- `sudoers/`: permisos limitados para consultas concretas.
- `tests/`: pruebas aisladas, sin iniciar copias reales.

En una instalación de desarrollo, `/opt/fumetaos/{bin,core,modules,apps,VERSION}` pueden ser enlaces al
repositorio de trabajo. **No borrar ni mover el proyecto sin
desacoplar primero esos enlaces.** La configuración y el paquete son independientes.

## Programación efectiva de esta instalación

Zona horaria: Europe/Madrid.

- Cadena nocturna a las 00:30: copia local → Time Capsule a Data WD → recuperación
  cifrada y VM → espejo general a Data WD → actualización de Ubuntu → limpieza Docker.
- Verificación Restic los lunes o recuperación de una cita semanal perdida.
- Prueba SMART corta al final de la cadena de martes a domingo, en el HDD Datos,
  el SSD Sistema y el USB WD si está conectado.
- Prueba SMART larga los lunes, después de la verificación cifrada, en el HDD
  Datos y el SSD Sistema. Se ejecuta en segundo plano y los discos siguen
  accesibles durante la prueba. Consulta la [guía de SMART](docs/SMART-AL-FINAL-DE-LA-CADENA.md).
- Los informes completos de Telegram se solicitan manualmente con `fumetaos report`. El informe manual
  respeta el reposo y muestra el último resultado nocturno de los discos dormidos. En este
  servidor, el sondeo periódico de Ubuntu con `smartd` omite los HDD SATA en reposo y excluye el WD USB. Los contadores SMART del WD se consultan en la prueba nocturna.
- La sección Discos muestra Data WD, Time Machine WD y Time Capsule SMB. Con la
  configuración predeterminada, los discos aparecen en amarillo del 90 al 92 %,
  en naranja al 93 % y en rojo por encima del 93 %. Si falla
  la recuperación de Time Capsule, Telegram envía el diagnóstico y avisa cuando
  se vuelve a verificar la lectura desde CasaOS.
- En este servidor, Ubuntu usa `hd-idle` para poner el HDD Datos y el USB WD
  en reposo tras tres minutos de inactividad. Data WD y Time Machine WD son
  particiones del mismo disco. Los accesos a cualquiera de ellas reinician el
  plazo de inactividad del USB WD.
- Watch cada 5 minutos; histórico cada 10; recuperación de Time Capsule cada 3;
  retirada de torrents terminados e inactivos cada 5; limpieza de histórico a las 02:00.

La cadena nocturna concentra las copias, la actualización de Ubuntu, la
verificación y SMART. El instalador retira los temporizadores individuales
de FumetaOS al actualizar una instalación anterior. Los temporizadores de
APT de Ubuntu se desactivan para evitar actualizaciones fuera de la cadena.

## Comandos principales

```bash
fumetaos help
fumetaos version
fumetaos doctor
fumetaos config
fumetaos status
fumetaos health
fumetaos report
fumetaos services
fumetaos history
fumetaos app list
```

`fumetaos report` envía Telegram: no es una consulta sin efectos.
`fumetaos doctor` muestra la última ejecución correcta de cada copia y de la
verificación Restic. Usa el historial local de systemd y los mismos límites
que el informe. También compara la versión y los directorios `bin`, `core` y
`modules` del paquete con la instalación activa.

`fumetaos config` muestra la ruta de la configuración.

## Construcción y despliegue

`bin/fumetaos-build` prepara `/opt/fumetaos/install/package` a partir del proyecto.
`install/install.sh` y `install/update.sh` consumen ese paquete. No basta con
clonar el repositorio y ejecutar el instalador: antes debe existir un paquete
correctamente preparado y la configuración privada correspondiente.

Usa `sudo /opt/fumetaos/install/package/install/update.sh --check` para comprobar
la compatibilidad del paquete con la instalación. Si una ruta activa enlaza al
proyecto, la comprobación exige que coincida con el paquete antes de actualizar.

Para una instalación inicial, prepara `fumetaos.conf` a partir de
`fumetaos.conf.example` en `/opt/fumetaos/config/` o en `config/` dentro del
paquete. El instalador conserva la configuración existente y requiere que
sea legible y tenga contenido.

Estos procesos pueden copiar directorios, modificar unidades y activar servicios;
no son pruebas inocuas. Un clon del repositorio no instala por sí solo Ubuntu,
CasaOS parcheado, credenciales, aplicaciones de CasaOS, Samba, redes o datos.

## Pruebas

```bash
bash -n bin/fumetaos-nightly
bash -n core/mac-mirror-common.sh
bash tests/test-nightly.sh
PYTHONDONTWRITEBYTECODE=1 python3 tests/test_jellyfin_mount_guard.py
```

GitHub Actions ejecuta las pruebas de Bash y Python en los cambios del
repositorio. El test nocturno simula systemd y valida trece escenarios, incluido el paso de
limpieza Docker. No se deben sustituir estas pruebas por iniciar la cadena real.
`bin/fumetaos-quality` requiere Bash, Python 3, Git, ShellCheck y shfmt. Comprueba
la sintaxis de Bash y Python, el análisis estático, el formato y los espacios.

El informe consulta las actualizaciones independientes en paralelo y presenta
los resultados en su orden habitual. El monitor de aplicaciones agrupa la
consulta de versiones de las imágenes de Docker y conserva la consulta individual
como respaldo cuando una referencia no aparece en la respuesta agrupada.

## Seguridad y recuperación

Nunca publicar tokens de Telegram, contraseña Restic, claves SSH, configuraciones
completas de contenedores o credenciales SMB. Restaurar primero en una ubicación
aislada y revisar propietarios, rutas, arquitectura y redes antes de arrancar.

El README y la guía antigua mencionaban recuperación a las 04:00, una rama
`feature/system-manager-v2` y AFP como montaje principal. La instalación actual
utiliza la cadena de las 00:30, la rama `main` y SMB 3.1.1 para Time Capsule.

## Licencia

MIT, según la declaración del proyecto. Conservar los avisos de licencia de las
dependencias y de cualquier componente reconstruido por separado.


La versión 2.4.89 parte de 2.4.74 con correcciones seleccionadas de permisos, firewall IPv6, histórico, arranque de protección Docker, consulta de VM y SMART corto del WD USB los lunes. Las aplicaciones Docker siguen actualizándose manualmente y los informes completos mantienen las 06:45 y 20:45.

La cadena nocturna espera, comprobando cada 30 segundos, a que termine cualquier copia de Time Machine en curso y cierra su conexión antes de empezar y mantiene una sola pausa renovable hasta finalizar, también si termina con errores. Si no se confirma la pausa del Mac, la cadena no comienza; la espera está acotada a 120 segundos por defecto. El estado automático anterior se restaura al final. La pausa se renueva cada 30 segundos y el Mac recupera su estado al caducar (1800 segundos, 30 minutos) si desaparece el servidor. Fuera de la cadena, las copias independientes conservan su política `pause_required: false` y prioridad baja si el Mac no responde. El [instalador del Mac y sus comprobaciones](docs/TIME-MACHINE-MAC.md) forman parte del proyecto.

### Informe diario y avisos de incidencias

No se envían informes programados. `fumetaos report` envía el informe completo bajo demanda. El vigilante existente comprueba los servicios, recursos, seguridad, aplicaciones, cadena nocturna y unidades fallidas cada cinco minutos y avisa de incidencias nuevas o persistentes; las actualizaciones se comprueban cada hora. Los avisos no ejecutan el informe completo ni fuerzan SMART de discos dormidos. El vigilante de Time Capsule comprueba la conexión TCP y los montajes reales de CasaOS y Jellyfin sin leer archivos; ante una anomalía confirma la lectura y conserva la recuperación automática. Los informes que superen el límite de Telegram se dividen sin omitir contenido.

### Instalación protegida y red

El proyecto editable se mantiene separado de la instalación activa: bin, core, módulos, apps y configuración ejecutada pertenecen a root y no son escribibles por server. Doctor comprueba esta separación. Los datos de usuario siguen siendo escribibles.

La red se configura en `/etc/fumetaos/network.json` (ejemplo en `config/network.json.example`), con interfaz LAN, prefijo IPv4, IP del servidor, interfaz Tailscale y puerto de Transmission. El firewall utiliza esa interfaz explícita y los prefijos IPv6 locales que tiene asignados, sin deducir la LAN de una ruta de Internet que pudiera pasar por Tailscale. Tras cambiar la red hay que reaplicar el firewall y reiniciar el controlador de puertos.

### Actualizaciones Docker a petición

El instalador coloca el actualizador en `/usr/local/libexec/fumetaos/fumetaos-docker-manual`.
Con permisos de administrador, usa `check <aplicación>` para comprobar una aplicación y
`update <aplicación>` para actualizarla. Las aplicaciones admitidas son `filezilla`,
`jellyfin`, `transmission`, `adguard-home` y `maquinas-virtuales`. El comando comprueba
cada servicio antes y después del cambio. Si la verificación posterior pasa, elimina
los respaldos que acaba de crear. Si falla, intenta recuperar el contenedor anterior
y conserva esos respaldos.

Para delegar el acceso, añade con `visudo` únicamente las invocaciones exactas
requeridas, con la ruta absoluta y los argumentos fijos. Por ejemplo:

```sudoers
server ALL=(root) NOPASSWD: /usr/local/libexec/fumetaos/fumetaos-docker-manual check filezilla, /usr/local/libexec/fumetaos/fumetaos-docker-manual update filezilla
```

FileZilla comprueba el panel autenticado, el bloqueo de audio y micrófono, y el
silencio de PulseAudio. El comando requiere la configuración de CasaOS documentada
en la instalación existente y se ejecuta manualmente, sin temporizador.
