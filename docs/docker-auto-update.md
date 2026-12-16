# Actualizaciones automáticas de aplicaciones Docker

Desde v2.4.88, esta función queda retirada de la cadena nocturna. La instalación actual utiliza actualizaciones manuales; la política anterior se archiva fuera de /etc/fumetaos. Los detalles siguientes describen el mecanismo anterior y sus respaldos conservados.

Función opcional activada por `/etc/fumetaos/docker-auto-update.json`, root:root 0600. Se ejecuta dentro de la cadena nocturna, después de las copias y de Ubuntu y antes de limpiar Docker. Si algún paso previo falló, se omite. No añade un timer ni actualiza CasaOS, Docker Engine o los sistemas invitados de las VM.

La política autoriza las cinco aplicaciones existentes. Las imágenes se descargan desde sus repositorios oficiales: LinuxServer para Jellyfin, FileZilla y Transmission; AdGuard para AdGuard Home; Alpine 3.24 para la tarjeta de máquinas virtuales. No se construyen imágenes propias ni se agregan parches. Las aplicaciones futuras necesitan una entrada explícita; no se actualizan automáticamente contenedores desconocidos.

## Conservación de configuración

El actualizador modifica únicamente la referencia de imagen del Compose y fija el digest. Conserva la plantilla de CasaOS, usa su AppID y comprueba montajes, permisos de montaje, puertos, dispositivos, usuario, configuración del contenedor y variables declaradas, sin imprimir sus valores.

FileZilla: mantiene `/Archivos/Datos` y `/Archivos/Data WD` con sus permisos actuales; compara preferencias y conexiones guardadas, conservando el servicio `fumetaos-filezilla-silencio.service`. Comprueba que salida y micrófono están silenciados. No considera válida una actualización que incumpla estos controles. Jellyfin: compara los ajustes de aceleración gráfica. El reinicio de una aplicación interrumpe brevemente sus sesiones; se respeta una aplicación que esté apagada.

## Correcciones de seguridad anteriores

Las imágenes locales existentes de Jellyfin y FileZilla se sustituyen únicamente si la candidata oficial cumple los mínimos de paquetes configurados. Los mínimos de Ubuntu del ejemplo se basan en las correcciones ya instaladas. Son opcionales: una política con `minimum_packages: {}` acepta las imágenes oficiales sin ese control de versiones, incluso cuando retira una corrección local previa. Esta decisión debe ser explícita y no implica que la imagen esté libre de vulnerabilidades. Si la imagen cambia de distribución o todavía no incorpora la corrección, queda pendiente para revisión, sin reconstruir imágenes y sin retirar silenciosamente la protección anterior. Un mínimo de versión no es un análisis completo de vulnerabilidades ni certifica que una imagen esté libre de CVE.

## Respaldo y recuperación

Antes de recrear cada aplicación se detiene y se respaldan Compose y sus carpetas privadas bajo `/DATA/AppData`. Los respaldos se guardan en `/var/backups/fumetaos-docker-updates`, root 0700. No se copian aquí películas, descargas o discos de VM; la cadena nocturna mantiene sus copias habituales. Se conservan las dos últimas actualizaciones correctas por aplicación y los intentos fallidos para diagnóstico. La misma candidata fallida no se repite automáticamente cada noche.

Si falla la validación tras actualizar, se intenta recuperar los datos respaldados y la imagen anterior por ID exacto, nunca reutilizando `latest`. Los datos producidos por el intento fallido quedan en una carpeta hermana `.failed-update-*`; no se borran automáticamente. Si no se puede recuperar, se detienen los intentos sobre las siguientes aplicaciones y se avisa. La recuperación no puede garantizar reparar daños en archivos compartidos ajenos al respaldo privado.

Las imágenes necesarias para las copias retenidas se registran en `/var/lib/fumetaos/docker-update-protected-images` y la limpieza diaria las respeta. Los archivos de recuperación de las antiguas imágenes locales no se eliminan por esta función.

## Validación y avisos

Comprueba Docker health cuando existe, HTTP para las aplicaciones web, DNS UDP/TCP para AdGuard, silencio de FileZilla y protección del firewall. La tarjeta de VM se comprueba por salud Docker y configuración: no se inicia ni actualiza ninguna VM. Sin tráfico multimedia real de prueba, una validación de salud no garantiza que todas las funciones de una versión nueva funcionen correctamente.

Envía Telegram tras cada actualización correcta o error de intento, incluyendo el resultado de recuperación. Si falla el envío lo registra por separado: no revierte una actualización correcta por un fallo de Telegram. Sin versiones nuevas no se envían mensajes. Los pendientes de seguridad se muestran en el informe habitual, sin avisos individuales repetidos.

El resultado está en `/var/lib/fumetaos/docker-update-status.json`. `fumetaos-docker-update --check` valida la política y los proyectos sin descargar, parar, actualizar o enviar mensajes. Requiere Python 3 con PyYAML, Docker Compose, tar con ACL/xattrs, curl y dig; la instalación comprueba estas dependencias. La primera actualización real debe revisarse con su resultado y aviso.

Para una sustitución inmediata y limitada se puede repetir `--only CONTENEDOR`. Esta ejecución también hace respaldo, valida y envía los avisos de Telegram configurados. La instalación normal no ejecuta actualizaciones; un despliegue puede añadir explícitamente esa sustitución si el administrador la solicita.

Un administrador puede autorizar un reintento puntual con `--only CONTENEDOR --retry-blocked`. Requiere exactamente una aplicación y conserva todas las validaciones y recuperación. Si cambia la configuración, el diagnóstico identifica los nombres de los campos, nunca sus valores. La cadena nocturna no usa esta opción.
