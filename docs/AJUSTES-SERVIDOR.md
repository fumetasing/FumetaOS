# Ajustes locales del servidor

Estado validado el 29 de noviembre de 2026. Estos ajustes describen esta
instalación; clonar el repositorio no modifica CasaOS, Samba, UDisks ni los Compose
privados. Las contraseñas, tokens y variables privadas no se incluyen aquí.

## Transmission: puertos solo durante descargas

Transmission utiliza la red `host` de Docker, conservando su imagen, configuración
y carpetas. Esto permite descubrir UPnP del router en la LAN. El panel RPC del
puerto 9091 está protegido por UFW: red local y Tailscale; no se abre en el router.

`fumetaos-transmission-ports.service` consulta la sesión cada 15 segundos. Abre
UPnP y las reglas UFW identificadas como `FumetaOS Transmission host` solo si hay
una descarga activa o en cola. Cierra las asignaciones al terminar, cuando solo
quedan torrents compartiendo o si todas las descargas están pausadas. Las
comprobaciones de metadatos pendientes también se consideran descarga.

El controlador utiliza `br0`, la dirección local `192.168.1.3` y el puerto 51413
TCP/UDP. No es una configuración universal: adaptar esos valores antes de usarlo
en otro servidor. Las credenciales se leen del entorno privado del contenedor en
memoria y no se imprimen. Al detener el controlador se intenta cerrar primero
el firewall y después UPnP. Si falla la consulta se intenta el mismo cierre; un
fallo de UFW requiere atención y no puede considerarse un cierre garantizado.

El intervalo de 15 segundos es entre consultas; tiempos de respuesta y errores
pueden retrasar la actuación. Mantener el servicio y UFW activos. El cambio a
red host reduce el aislamiento de red del contenedor. No sustituye las reglas
de acceso del host ni verifica por sí solo accesibilidad desde Internet.

El RPC puede tardar en responder mientras Transmission traslada un archivo
terminado entre volúmenes. Ante un tiempo de espera RPC (8 s), el controlador
intenta cerrar inmediatamente UFW y el mapeo UPnP, y vuelve a consultar el
estado una vez tras apenas 1 s. Solo reabre si la consulta nueva confirma una
descarga pendiente. Si se recupera, no publica un estado de fallo transitorio;
si el RPC sigue sin responder, falla la autenticación o no se confirma el
cierre del firewall, conserva el aviso real. No cambia el sondeo habitual ni
los parámetros de descarga. Cuando se confirma que no quedan descargas,
cierra UFW antes de consultar nuevamente UPnP.

La descarga oficial de Ubuntu se completó y se comprobó con SHA-256. Se verificaron
las asignaciones UPnP TCP/UDP y su retirada con la sesión sin descargas. El ciclo
completo del controlador se cubre además mediante pruebas simuladas.

## WD USB: evitar consultas incompatibles de UDisks

El WD Elements contiene las particiones Data WD y Time Machine WD. Las consultas
SMART de UDisks coincidían con errores CHECK POWER MODE y reinicios del enlace USB.
Se instaló esta regla específica en
`/etc/udev/rules.d/99-fumetaos-wd-udisks.rules`:

```udev
ACTION=="add|change", SUBSYSTEM=="block", ENV{DEVTYPE}=="disk", ENV{ID_SERIAL}=="WDC_WD100EZAZ-11TDBA0_4DGZ2E1Z", ENV{ID_ATA_SMART_ACCESS}="none"
```

Solo retira ese sondeo de UDisks: las comprobaciones SMART de FumetaOS y
smartmontools conservan su configuración. Las interfaces que usan UDisks pueden
dejar de mostrar los datos SMART de ese disco. El reposo sigue a cargo de
`hd-idle-wd.service`. Tras el ajuste y las pruebas no se observaron nuevos
reinicios USB en el periodo revisado; no es una certificación de salud física.

## Samba y macOS

Se añadió `fruit:nfs_aces = no` en una sección global de `/etc/samba/smb.conf`.
Desactiva la consulta y modificación especial de modos Unix mediante NFS ACEs
por clientes Mac. No cambia los permisos ni las ACL existentes del disco.
No equivale a preservar la capacidad de ejecutar chmod desde el Mac: los archivos
nuevos siguen las máscaras, permisos y ACL del servidor.

Después de reconectar SMB pasaron las pruebas de escritura, lectura, renombrado
y comparación de datos desde el servidor en Multimedia, PS4 & PS5 y Data WD,
sin reproducir el aviso `unpack_canon_ace: no security info sent` en esas pruebas.
No se ha reducido el nivel de registro para ocultarlo.

## FileZilla

El Compose privado de CasaOS conserva estos montajes con lectura y escritura:

- `/DATA/AppData/filezilla/config` → `/config`.
- `/mnt/datos` → `/Archivos/Datos`.
- `/mnt/data-wd` → `/Archivos/Data WD`, de tipo bind y sin crear automáticamente la ruta.

FileZilla abre en `/Archivos`, con `Show Tree Local=0`, de modo que la lista
inicial muestra solo **Datos** y **Data WD**. Es una vista inicial, no un
aislamiento del sistema de archivos interno del contenedor.

El registro Docker usa `json-file`, `max-size: "10m"` y `max-file: "3"`.
La aplicación quedó saludable tras recrearla con la misma imagen. El montaje
Data WD no sustituye los permisos del sistema de archivos.

## Registros de Ubuntu

Se conserva el límite de 1 GB en `90-fumetaos.conf`, con reserva de 2 GB libres.
La prueba temporal de 500 MB se revirtió y no se publicó como cambio de versión.

## Coordinación durante la copia de recuperación

La limpieza de torrents se aplaza si `fumetaos-recovery-backup.service` está
activo, arrancando o terminando. Si la copia empieza durante la consulta RPC,
se vuelve a comprobar su estado antes de considerar el fallo un error. Los
fallos de consulta fuera de la copia siguen devolviendo un resultado de error.
El controlador de puertos conserva el intento de cierre durante estas pausas
planificadas y las distingue en su registro de los errores inesperados.

## Consulta de sesiones y AppArmor

El perfil de `who` necesita leer `/etc/nsswitch.conf` y `/etc/passwd` para
resolver nombres de usuarios en esta instalación. El ajuste local está en
`/etc/apparmor.d/local/who`; se conserva una copia en
`config/apparmor/local/who`. Solo concede lectura de esos dos archivos y no
desactiva AppArmor. Este archivo de referencia no se aplica automáticamente
en otros servidores.

El monitor de copias consulta la marca persistente de verificación semanal
cuando ya no hay un evento de éxito en el diario. Solo admite una marca regular,
sin enlace, propiedad de root y sin escritura para grupo u otros. La antigüedad,
las fechas futuras y los fallos posteriores siguen generando los avisos
correspondientes. La marca no sustituye una consulta fallida del historial ni
se crea artificialmente para corregir el informe.

## Supervisión del cierre de puertos

El controlador intenta cerrar tanto TCP como UDP aunque falle una de las reglas
de UFW, y siempre intenta retirar UPnP aunque falle el firewall. Si cualquiera
de esas operaciones falla no declara un cierre completo.

El servicio mantiene un estado reciente en
`/run/fumetaos-transmission-ports/status.json`, sin credenciales ni nombres de
torrents. FumetaOS Doctor comprueba que el servicio esté activo y que la última
iteración correcta tenga menos de 90 segundos. Una interrupción planificada se
identifica como tal, pero no se presenta como una comprobación correcta.
Este indicador no sustituye una consulta independiente del router o firewall.

## Wi-Fi desactivado en el servidor por cable

El servidor utiliza Ethernet con el controlador `tg3`. Se desactiva únicamente
el controlador Wi-Fi Broadcom `b43` mediante
`/etc/modprobe.d/90-fumetaos-wifi-off.conf`, se actualiza el initramfs y se retira
el módulo de la sesión actual. Los avisos de firmware ya registrados permanecen
en el diario. Esto no corrige los avisos independientes de KHO o DMAR del arranque.

La copia de `config/modprobe.d/90-fumetaos-wifi-off.conf` es una referencia
específica de esta instalación y no se aplica automáticamente a otros equipos.
Para volver a habilitar este Wi-Fi, retirar ese archivo de `/etc/modprobe.d`,
actualizar el initramfs y cargar `b43`; el firmware apropiado seguirá siendo
necesario para que funcione.

## Vigilancia de recursos y registros (2.4.69)

`fumetaos-watch.timer` conserva su intervalo de cinco minutos. Además de los
servicios, consulta el espacio de `/`, `/mnt/datos`, `/mnt/data-wd` y
`/mnt/time-machine-wd`. Los volúmenes WD se validan por UUID. Los niveles se
notifican al cambiar: amarillo 90–92 %, naranja 93 % y rojo desde 94 %, con
aviso de recuperación y sin repetir un nivel estable. Una notificación fallida
no se guarda como entregada.

Los contadores SMART 5, 187, 196, 197, 198 y 199 se comparan por número de serie
con su lectura anterior en `data/watch-state/resources.json`. La primera lectura
es una referencia, no una alarma histórica. Se usa `smartctl -n standby`: los
discos dormidos se omiten hasta que estén despiertos. El seguimiento no sustituye
las pruebas SMART ni una verificación de restauración.

Las referencias `config/logrotate/rsyslog` y
`config/systemd/logrotate.timer.d/90-fumetaos.conf` se instalaron respectivamente
en `/etc/logrotate.d/rsyslog` y
`/etc/systemd/system/logrotate.timer.d/90-fumetaos.conf`. Se mantiene rotación
semanal y se añade `maxsize 50M`, comprobado cada hora, con cuatro archivos
anteriores y compresión. No es un límite instantáneo ni afecta al límite
independiente de 1 GB de journald. Estas referencias no se aplican automáticamente
en otros equipos por instalar el paquete.

Se deshabilitó `powerrestore.service`, duplicado del ajuste de encendido tras
corte eléctrico. `macmini-powerrestore.service` sigue habilitado. Se conserva
el archivo del servicio deshabilitado para permitir revertirlo. No se modifican
las copias habituales ni sus políticas de retención.

## TRIM dentro de la cadena nocturna

La cadena conserva su inicio diario a las 00:30. Después de actualizar Ubuntu
y limpiar Docker, ejecuta `fstrim.service` los lunes, o cuando han pasado siete
días desde su último éxito. Espera su finalización antes de verificar las copias
y ejecutar SMART. Si TRIM falla, se registra el error y se continúa con los
pasos restantes, sin actualizar su marca de éxito.

Se deshabilita `fstrim.timer`; no se crea un horario independiente nuevo ni se
modifica el comando de TRIM del sistema. La marca
`/var/lib/fumetaos/nightly-trim-last-success` se inicializa al desplegar únicamente
si se puede acreditar una ejecución anterior correcta de `fstrim.service`. Sin
marca se intentará TRIM en la siguiente cadena. Deshabilitar el timer no impide
que un administrador ejecute manualmente el servicio fuera de la cadena.

## Informes de Telegram

Los informes no incluyen la lista del orden de la cadena nocturna. Se aplica
tanto a `fumetaos-health --telegram` como a `fumetaos-health` sin opciones, que
es la ruta usada por el envío diario. El plan sigue disponible manualmente con
`fumetaos-nightly --plan`. La próxima verificación indica que va después de TRIM.

Los avisos de actualizaciones de aplicaciones y CasaOS son amarillos. Los
umbrales de discos se conservan: amarillo 90–92 %, naranja 93 %, rojo desde 94 %.
La consulta de Transmission muestra solo la versión, sin el prefijo ni la fecha
de compilación de LinuxServer.
