# FumetaOS Changelog

## 2.4.108 — 2027-01-01

- Avisa en amarillo cuando la CPU alcanza los 80 °C y en rojo desde los 85 °C.

## 2.4.107 — 2026-12-29

- Retira la referencia específica a Immich del informe de aplicaciones.

## 2.4.106 — 2026-12-28

- Amplía a una hora la espera de la prueba SMART corta del WD USB. Si el disco sigue ejecutándola, el resultado queda pendiente y se comprueba en la siguiente ejecución programada sin iniciar otra prueba corta sobre el resultado pendiente.
- Registra el comando, el código de salida y la salida original de `smartctl` cuando falla. Los errores reales siguen generando avisos.

## 2.4.105 — 2026-12-27

- Retira AdGuard Home de los informes, el vigilante y el actualizador manual de Docker.
- Documenta los DNS de Movistar de la VM de este despliegue. Se comprobó resolución DNS y conexión HTTPS desde Ubuntu tras retirar AdGuard Home.
- Incorpora las correcciones ya desplegadas para el desmontaje de Time Machine y la comprobación de estabilidad de Jellyfin antes de eliminar el respaldo de una actualización.

## 2.4.104 — 2026-12-25

- Si se corta D-Bus mientras la cadena nocturna espera a Ubuntu, FumetaOS consulta el resultado de esa ejecución en el registro de systemd.
- El éxito confirmado evita el falso aviso de fallo. Un fallo real o un resultado sin confirmar sigue generando un aviso.

## 2.4.103 — 2026-12-23

- La copia cifrada de recuperación incluye `/usr/bin/casaos` y `/usr/bin/casaos-user-service` para conservar el núcleo con el parche de memoria y UserService oficial de IceWhale.
- Se comprobó la recuperación de ambos ejecutables desde Restic en una carpeta temporal, comparando contenido y permisos con los binarios instalados.

## 2.4.102 — 2026-12-23

- Instalación de referencia: núcleo CasaOS v0.4.15 de IceWhale con el parche de memoria aplicado localmente ([IceWhaleTech/CasaOS#2582](https://github.com/IceWhaleTech/CasaOS/pull/2582)).
- El servicio de usuarios usa el binario oficial [IceWhaleTech/CasaOS-UserService v0.4.8](https://github.com/IceWhaleTech/CasaOS-UserService/releases/tag/v0.4.8), commit `5cf4ed54`. Se verificaron ambas huellas y el acceso al panel.
- Esta publicación documenta la instalación. El paquete FumetaOS no distribuye ni sustituye los ejecutables de CasaOS.

## 2.4.101 — 2026-12-22

- La cadena nocturna de Ubuntu ejecuta, en orden, `apt update`, `apt full-upgrade -y`, `apt autoremove -y` y `apt autoclean`.
- Se conservan la coordinación de SMB con Time Machine y el aviso de reinicio pendiente.

## 2.4.100 — 2026-12-22

- Actualizador manual para FileZilla, Jellyfin, Transmission, AdGuard Home y el contenedor de máquinas virtuales. Se ejecuta por aplicación y únicamente al invocarlo.
- Comprueba cada aplicación tras recrear el contenedor y elimina los respaldos de esa ejecución tras una verificación correcta. Ante un fallo conserva el respaldo e intenta recuperar la imagen anterior.
- FileZilla requiere panel autenticado operativo, audio y micrófono bloqueados, y salida silenciada.

## 2.4.99 — 2026-12-21

- Las consultas SMART del WD USB se reservan a la prueba corta nocturna, también los lunes tras las pruebas largas internas; se conservan los contadores de errores.
- El monitor de recursos sigue vigilando los discos SATA internos sin despertar los que están en standby. La configuración local de smartd excluye el WD USB.
- Time Capsule verifica la conexión TCP y los montajes reales de CasaOS y Jellyfin sin leer archivos periódicamente; conserva las pruebas reales y la recuperación ante una anomalía.


## 2.4.98 — 2026-12-21

- Desactivados los informes programados de Telegram; el informe completo sigue disponible mediante `fumetaos report`.
- El monitor de incidencias mantiene sus comprobaciones cada cinco minutos y las actualizaciones cada hora, sin mensajes repetidos.
- Instalador, actualizador y comprobaciones de temporizadores respetan la política de informes manuales.


## 2.4.97 — 2026-12-21

- Informes completos de Telegram a las 09:00 y 20:45, también cuando todo está correcto.
- Vigilancia de incidencias con deduplicación, comprobaciones locales cada cinco minutos y actualizaciones cada hora.
- Reparación de permisos del estado del vigilante y propagación de errores para detectar fallos de supervisión.
- Instalador y actualizador preparan el estado privado del monitor sin alterar la protección del código.


## v2.4.96

- El controlador de puertos de Transmission distingue los tiempos de espera RPC transitorios de los errores persistentes. Tras un timeout mantiene el cierre seguro de UFW, intenta retirar UPnP y reconsulta el estado tras un segundo; solo vuelve a abrir si confirma una descarga pendiente.
- Cierra las reglas TCP/UDP antes de consultar nuevamente UPnP cuando ya no hay descargas. Conserva el sondeo de 15 segundos, el plazo RPC habitual, los ajustes de descarga y la apertura automática; no oculta fallos de autenticación ni del firewall.
- Validación: 222 pruebas Python en Ubuntu y escenarios Bash correctos. Las 28 pruebas específicas cubren la recuperación, fallo persistente, cierre seguro y continuidad del servicio. Instalación activa verificada sin reiniciar contenedores ni cambiar los parámetros de Transmission.

## v2.4.95

- El vigilante de Time Machine permanece ejecutándose en segundo plano; launchd lo recupera si termina inesperadamente. Comprueba el estado cada 30 segundos sin mantener el bloqueo entre comprobaciones.
- Unifica a 30 segundos la renovación de la pausa, la espera de finalización de la copia y el intervalo predeterminado de contacto con el Mac. Conserva la caducidad de 30 minutos, la reactivación al finalizar y el cierre limpio previo a la cadena.
- Validación: 210 pruebas en Ubuntu correctas y vigilante real comprobado con el mismo PID tras una comprobación completa, con Time Machine activado y sin pausa pendiente.

## v2.4.94

- La cadena nocturna espera cada cinco segundos a que termine cualquier copia de Time Machine en curso, sin cancelarla. Solo cuando está inactivo desactiva temporalmente nuevas copias y confirma el cierre limpio de la imagen y la conexión SMB antes de empezar.
- Los reinicios Samba se aplazan si Time Machine está ocupado. Se conservan la pausa global renovable, la recuperación automática de 30 minutos y los informes a las 06:45 y 20:45.
- Validación real: cadena nocturna completa correcta en 4 minutos y 45 segundos, con restauración de Time Machine. La comprobación independiente durante una copia activa confirmó que se espera sin interrumpirla ni desactivar las copias automáticas.

## v2.4.93

- Pausa Time Machine antes de comenzar toda la cadena nocturna y restaura el estado automático anterior al terminar, incluso con errores. Los pasos internos comparten la misma pausa; si no se confirma el cierre del Mac, no comienza la cadena.
- Renueva la pausa cada 5 segundos; el vigilante del Mac comprueba cada 5 segundos y recupera el estado al caducar tras 30 minutos sin renovación. La restauración normal es inmediata.
- Difiere los reinicios Samba de las actualizaciones Ubuntu gestionadas hasta cerrar limpiamente la conexión de Time Machine. Avisa si queda un reinicio pendiente; conserva los parches de seguridad y las actualizaciones Docker manuales.
- Protege el Mac del reposo durante la copia y su cierre cuando está conectado a corriente, sin mantener la pantalla encendida.
- Informes programados a las 06:45 y 20:45, con el mismo informe condicional y manual completo.
- Validación real: reinicio coordinado de SMB, reconexión y copia Time Machine de 1,65 GB completada y desmontada correctamente. Pruebas independientes de pausa global con éxito y fallo controlados restauraron Time Machine en ambos casos.

## v2.4.92

- Convierte los enlaces antiguos del código activo en copias independientes al instalar o actualizar, sin modificar el proyecto ni la configuración privada. Recupera los enlaces si falla la migración.
- Incluye un instalador del coordinador del Mac: clave SSH restringida, permisos sudo limitados y vigilante del sistema, con documentación y comprobaciones de recuperación.
- Usa 120 segundos de espera predeterminada para el Mac. Permite continuar los espejos independientes con baja prioridad si el Mac no responde, mediante `pause_required: false`; un error de pausa en un Mac accesible sigue siendo un fallo.
- Conserva diagnósticos de Telegram ocultando el token y el identificador de chat.
- `fumetaos report` manual envía siempre el informe completo. Los envíos programados mantienen «🟢 Server Status» solo cuando todas las comprobaciones son correctas, a las 07:15 y 21:45.
- El informe aprovecha el límite de 4096 unidades UTF-16 y omite el bloque redundante de cadena nocturna correcta, conservando su comprobación y sus errores. El informe habitual completo se ha validado en un único mensaje.
- Validación real: los dos espejos terminaron correctamente con coordinación del Mac, sin reiniciar Samba, y Time Machine quedó habilitado. Prueba de informe completo: un mensaje de 3552 unidades UTF-16. Las aplicaciones Docker siguen actualizándose manualmente.

## v2.4.91

- Separa la instalación activa del proyecto editable y comprueba su protección en Doctor y en los informes de seguridad.
- Limita la clave SSH del servidor al Mac a check/pause/renew/resume, sin consola, PTY ni reenvíos. Time Machine tiene pausa renovable y recuperación local por caducidad.
- Acota la coordinación a las dos copias a Data WD: si el Mac no responde, se omiten esas copias y continúa la recuperación y el mantenimiento. El guardián y la copia comparten servicio para detenerse juntos si hay un fallo.
- Oculta el token de Telegram en los argumentos de curl, corrige la comprobación SMART final y centraliza la red en configuración protegida, con interfaz explícita y prefijos IPv6 LAN.
- El mensaje de éxito es exactamente «🟢 Server Status». Conserva informes completos ante avisos, horarios 07:15/21:45 y actualizaciones Docker manuales.

## v2.4.90

- Conserva las comprobaciones completas de los informes de las 07:15 y 21:45, incluido SMART. Envía «🟢 Todo OK» solo si el informe, la cadena nocturna y la consulta de unidades fallidas se completan correctamente, sin avisos ni actualizaciones pendientes.
- Un resultado SMART con indicadores de error no se considera correcto aunque incluya la palabra PASSED.
- Cualquier aviso, error o comprobación incompleta envía el informe completo; los informes largos se dividen sin truncarlos. No añade monitores, horarios ni actualizaciones automáticas.

## v2.4.89

- Sobre la base exacta 2.4.74, aplica únicamente los puntos autorizados: lectores/aplicador protegidos, firewall Docker IPv6 y comprobación estricta, retención segura del histórico, arranque de protección con Docker y consulta del agente de VM solo cuando está conectado.
- Restaura la pausa/reanudación coordinada de Time Machine y Wake-on-LAN cada cinco segundos durante una hora. No instala el watchdog adicional del Mac.
- Añade la prueba SMART corta del WD USB tras las largas internas del lunes, conservando el bloqueo único. No cambia la verificación cifrada pendiente, los informes diarios ni las actualizaciones manuales de aplicaciones.

- Validación en producción: cadena diaria completa, SMART corto de los tres discos y pausa/reanudación de Time Machine terminados correctamente. Las tareas semanales largas conservan su programación.

## v2.4.74

- Evita que needrestart reinicie fumetaos-nightly.service y fumetaos-system-upgrade.service durante una actualización de Ubuntu, lo que podía interrumpir y relanzar la cadena y terminar por tiempo de espera.
- El instalador y el actualizador aplican la exclusión cuando needrestart está disponible. Los demás servicios mantienen su política de reinicio.

## v2.4.73

- Consolida la presentación de los temporizadores introducida en v2.4.72 para sincronizar proyecto, instalación y paquete tras el regreso a CasaOS.
- La sincronización de esta publicación restaura el informe original de servicios y actualizaciones de CasaOS.

## v2.4.72

- El informe vuelve a mostrar los nombres completos de los temporizadores activos, por ejemplo `✅ fumetaos-watch.timer`, en lugar de sus descripciones. Conserva los indicadores de estado y el detalle de los fallos.

## v2.4.71

- Retira la lista del orden nocturno del informe general y de Telegram, incluida la ruta real de envío diario sin --telegram. El plan manual sigue disponible.
- Corrige la próxima verificación para indicar que va después del TRIM semanal.
- Muestra en amarillo los avisos de actualizaciones de aplicaciones y CasaOS, conservando los umbrales de discos.
- Simplifica la versión de Transmission en los avisos de actualización.
- Documenta las actualizaciones locales verificadas: Jellyfin ls62, Transmission ls372 y AdGuard Home v1.0.1.
- Añade cobertura de las dos rutas del informe: 111 pruebas Python y 27 escenarios Bash.

## v2.4.70

- Integra TRIM semanal en la cadena de las 00:30, después de la limpieza de Docker y antes de la verificación cifrada y SMART; espera su finalización.
- Recupera TRIM pendiente cuando han pasado siete días desde su último éxito, o no existe una referencia. Un fallo se registra sin marcar éxito y permite continuar los pasos restantes.
- Deshabilita en este servidor el temporizador independiente fstrim.timer, conservando el comando de TRIM y los horarios de la cadena. La instalación no ejecuta TRIM ni copias reales.
- Amplía las simulaciones de la cadena a 16 escenarios; conserva 108 pruebas Python y 11 escenarios SMART corto.

## v2.4.69

- Amplía la vigilancia cada cinco minutos al espacio de SSD, Datos, Data WD y Time Machine WD. Notifica cambios de nivel y recuperaciones, sin repetir el mismo estado: amarillo 90–92 %, naranja 93 % y rojo desde 94 %.
- Registra una referencia por número de serie de los contadores SMART 5, 187, 196, 197, 198 y 199 y avisa si aumentan. No despierta discos en reposo ni presenta los errores históricos como nuevos.
- Añade referencias de rotación de registros rsyslog desde 50 MB, comprobadas cada hora, con cuatro archivos anteriores. Su aplicación administrativa se documenta por separado.
- Documenta la retirada del servicio de encendido duplicado, conservando macmini-powerrestore.service.
- Añade cuatro pruebas de umbrales, cambios de estado, reintento de notificación y contadores SMART: 108 pruebas Python y 24 escenarios Bash.

## v2.4.68

- Corrige las descripciones de los temporizadores en el monitor: las claves del array llevaban espacios y nunca coincidían, por lo que se mostraba el nombre técnico. Con las claves entrecomilladas también se evita el error de lectura de shfmt 3.14.
- Añade una prueba que exige descripción para cada temporizador de `FUMETAOS_TIMERS`.
- Actualiza la documentación de FileZilla a los montajes vigentes: `/Archivos/Datos` y `/Archivos/Data WD`, con arranque en `/Archivos`.
- Amplía la batería a 104 pruebas Python y conserva los 24 escenarios Bash.

## v2.4.67

- Intenta cerrar tanto TCP como UDP aunque falle una regla de UFW y mantiene el intento de retirar UPnP aunque falle el firewall.
- Añade un estado reciente del controlador de puertos, sin credenciales, para que Doctor detecte comprobaciones fallidas o interrumpidas aunque el proceso siga activo.
- Documenta la desactivación local del Wi-Fi Broadcom del servidor por cable. La configuración de referencia no se aplica automáticamente a otros equipos.
- Amplía la batería a 103 pruebas Python y conserva los 24 escenarios Bash.

## v2.4.66

- Aplaza la limpieza de Transmission durante la copia de recuperación y contempla que la copia comience durante una consulta. Los errores reales fuera de las copias siguen notificándose.
- El controlador de puertos distingue las pausas planificadas por las copias, manteniendo el intento de cierre del firewall y de UPnP.
- El monitor de copias usa la marca persistente de verificación semanal si su evento de éxito ya no está en el diario. Rechaza marcas no fiables y conserva los avisos por antigüedad, fechas futuras, errores de historial y fallos posteriores.
- Documenta el ajuste local de AppArmor para consultar nombres de usuario con who, con lectura limitada a dos archivos.
- Amplía la batería a 95 pruebas Python, además de los 24 escenarios Bash.

## v2.4.65

- Controla UPnP y las reglas de entrada de Transmission según sus descargas: abre para descargas activas o en cola y cierra cuando terminan o quedan pausadas. Comprueba el estado cada 15 segundos y trata de cerrar el acceso si falla la consulta.
- Conserva el controlador como servicio al instalar o actualizar una instalación con Transmission en red host.
- Añade pruebas del ciclo de apertura y cierre y documenta los ajustes locales de Samba, el WD USB y FileZilla, sin publicar credenciales ni configuraciones privadas.

## v2.4.64

- Muestra las actualizaciones de Jellyfin, Transmission, FileZilla, AdGuard Home y CasaOS en naranja.
- Discos y Time Capsule aparecen en amarillo del 90 al 92 %, naranja al 93 % y rojo desde el 94 %. El estado general reserva el nivel crítico para valores por encima del 93 %.

## v2.4.63

- Restaura el amarillo para los avisos de Telegram, incluidos los indicadores de uso y las actualizaciones disponibles.
- Mantiene los límites de discos: aviso desde el 90 % y rojo desde el 93 %.

## v2.4.62

- Consulta el progreso SMART cada cinco minutos, con un máximo de doce horas, y avisa en naranja si al alcanzar el límite la prueba sigue en curso.
- Mantiene suspendido el reposo del HDD Datos mientras el servicio espera y lo reactiva al salir.

## v2.4.61

- Aísla las simulaciones de la prueba SMART larga para que funcionen también en entornos sin smartctl instalado, como GitHub Actions.
- Comprueba explícitamente los resultados abortados y los errores de consulta del SSD. La batería incluye 80 pruebas de Python.

## v2.4.60

- Coordina las pruebas SMART con el reposo independiente de cada disco. La larga suspende el del HDD Datos y la corta los de los discos que comprueba. Al finalizar se reactivan siempre los controles disponibles, incluso tras un fallo, cancelación o tiempo máximo.
- Comprueba el resultado de la prueba larga del SSD y comunica los errores de consulta. Los informes manuales muestran el último resultado nocturno de los discos dormidos.
- Corrige estados engañosos del firewall UFW, los volúmenes desmontados, las máquinas virtuales y las aplicaciones con healthcheck fallido.
- Comunica los fallos al consultar o retirar torrents y al restaurar CasaOS, contenedores y máquinas virtuales después de la copia de recuperación.
- Limita las esperas de Telegram, las consultas HTTP de aplicaciones y el acceso a Time Capsule. Mejora la lectura de historiales de copias extensos y la sustitución de direcciones de aplicaciones.
- Agrupa las consultas de versiones Docker y ejecuta las comprobaciones de actualizaciones independientes en paralelo, conservando el orden de salida y los códigos de error.
- Ajusta el temporizador distribuido a las 07:15 y 21:45 en Europe/Madrid.
- Normaliza el formato, corrige las reglas de EditorConfig y amplía el control de calidad a la sintaxis Python. El constructor y el control de calidad resuelven el proyecto al ejecutarse mediante directorios enlazados.
- Añade pruebas de regresión. La batería alcanza 79 pruebas de Python y 24 escenarios simulados de Bash.

## v2.4.59

- El informe usa naranja para los avisos que antes se mostraban en amarillo.
- Las máquinas virtuales aparecen en verde al estar encendidas o apagadas, y en rojo si el monitor detecta un problema. El estado se muestra debajo de cada máquina.

## v2.4.58

- Los informes programados pueden despertar los tres discos para consultar SMART. Las consultas directas fuera del servicio programado omiten los discos en reposo y el USB WD se muestra según su último resultado nocturno.
- Documenta los horarios efectivos de los informes de esta instalación, a las 07:15 y a las 21:45.

## v2.4.57

- Documenta el ajuste de reposo de esta instalación. Ubuntu usa `hd-idle` con tres minutos de inactividad para el HDD Datos y el USB WD.

## v2.4.56

- La sección Discos aplica los umbrales de uso a todos los volúmenes, incluidos Data WD, Time Machine WD y Time Capsule SMB. Los valores predeterminados muestran amarillo desde el 90 % y rojo desde el 93 %.

## v2.4.55

- Telegram avisa cuando Time Capsule vuelve a responder por SMB desde CasaOS tras una alerta de recuperación fallida. Si el envío falla, el vigilante vuelve a intentarlo cuando confirma el acceso.

## v2.4.54

- El informe de Telegram muestra el espacio libre y el uso de Time Machine WD en Discos, entre Data WD y Time Capsule SMB.

## v2.4.53

- Los informes manuales y programados muestran el último resultado SMART nocturno del USB WD sin despertar el disco.
- La prueba SMART corta registra explícitamente los fallos de salud SMART para que aparezcan en el informe.

## v2.4.52

- Los informes de Telegram reintentan la lectura SMART del USB WD si tarda en responder al despertar.
- Si la lectura sigue sin estar disponible, el informe identifica el último resultado correcto cuando hay una prueba corta reciente que lo confirma.

## v2.4.51

- Añade el USB WD a la prueba SMART corta. Los informes de Telegram pueden despertarlo para consultar su estado SMART.
- Mueve Data WD y Time Capsule a la sección Discos. Time Capsule muestra el espacio libre y el uso cuando está disponible.
- Envía un aviso de Telegram con el diagnóstico y los intentos realizados si falla la recuperación automática de Time Capsule.

## v2.4.50

- Los espejos nocturnos a Data WD copian los atributos extendidos de archivos y carpetas, incluidos los metadatos de Finder expuestos por el origen. Los archivos de vistas `.DS_Store` siguen incluidos.
- El espejo de Time Capsule conserva el icono de cada carpeta principal del destino cuando el origen no aporta uno.
- El informe de estado muestra nombres descriptivos para los temporizadores de FumetaOS.

## v2.4.49

- Retira los siete temporizadores individuales de FumetaOS sustituidos por la cadena nocturna.
- El instalador y el actualizador eliminan las unidades antiguas de instalaciones existentes.
- El README y la guía de recuperación describen la programación de las copias, APT, la verificación y SMART.

## v2.4.48

- Ubuntu ejecuta los espejos de Time Capsule y de datos directamente en Data WD.
- Los espejos comprueban el UUID y el espacio libre del volumen. El espejo general excluye el archivo temporal de migración.
- La cadena nocturna y los informes identifican Data WD como destino.

## v2.4.47

- El constructor y el instalador guardan la configuración privada con permisos 0640 y propietario root:server.
- FumetaOS Doctor comprueba los permisos de la configuración que usa y de la copia del paquete, si existe.

## v2.4.46

- El instalador requiere un `fumetaos.conf` legible y con contenido en la instalación activa o en el paquete.
- Si falta la configuración, el instalador indica dónde prepararla a partir de `fumetaos.conf.example`. Si la configuración activa existe pero está vacía o no se puede leer, se detiene antes de aplicar cambios.

## v2.4.45

- El instalador y el actualizador comparten la rutina de respaldo verificado.
- Cada respaldo tiene un nombre único y permisos 0600, incluso si se generan dos en el mismo instante.
- El actualizador verifica que las dos copias coincidan y limpia los archivos parciales si falla la segunda.

## v2.4.44

- El instalador y el actualizador comparten la validación de los archivos y servicios requeridos del paquete.
- Los modos `--check`, `--dry-run` y `--install` rechazan paquetes incompletos antes de aplicar cambios.

## v2.4.43

- El respaldo previo del actualizador incluye los archivos reales de las rutas enlazadas y conserva los enlaces internos.
- Las dos copias se comprueban antes de guardarlas con permisos 0600. Si falla la creación de la segunda copia, se limpian los archivos temporales.

## v2.4.42

- El constructor prepara el paquete completo antes de sustituir el anterior.
- El actualizador incorpora `--check` para validar el paquete y detectar discrepancias en las rutas enlazadas. Prepara los directorios físicos antes de sustituirlos y revierte los ya sustituidos si falla un intercambio.
- Las pruebas cubren la coherencia del paquete en Doctor y los fallos del constructor y del actualizador.

## v2.4.41

- `fumetaos doctor` compara la versión y los directorios `bin`, `core` y `modules` del paquete con la instalación activa.
- Cuatro pruebas cubren la antigüedad de las copias, la consulta del historial y la verificación cifrada.
- GitHub Actions usa Ubuntu 26.04 y `actions/checkout` v7.0.1 con Node.js 24.

## v2.4.40

- `fumetaos doctor` muestra la última ejecución correcta de cada copia y de la verificación Restic, y avisa cuando están atrasadas.
- GitHub Actions ejecuta las pruebas de FumetaOS al subir cambios y al abrir o actualizar solicitudes de cambio.
- `fumetaos config` muestra la ruta de la configuración. `fumetaos update` indica cómo aplicar un paquete preparado.
- Se actualizan el README y las guías de arquitectura y recuperación.

## v2.4.39

- El informe distingue en amarillo las aplicaciones cuyo healthcheck de Docker todavía está en curso.

## v2.4.38

- El monitor de FileZilla reconoce las imágenes oficiales de LinuxServer en lscr.io y compara el manifiesto instalado con las variantes del índice remoto.

## v2.4.37

### Changed

- El espejo al Mac sincroniza por separado el repositorio cifrado de recuperación, fuera del cupo de borrados.
- El resto conserva el máximo persistente de 50 borrados diarios. PS4 & PS5 mantiene su exención.
- Se valida el repositorio de destino y se comparte el bloqueo de Restic durante el espejo.

## v2.4.36

### Changed

- Las pruebas SMART de HDD y SSD se ejecutan al final de la cadena nocturna, sin hora independiente: cortas de martes a domingo y larga los lunes, después de la verificación cifrada.
- Se retira la cita larga mensual redundante. Si se pierde un lunes, la siguiente larga queda para el siguiente lunes.
- El servicio corto comparte bloqueo con el largo y comprueba sus resultados; ambos evitan interrumpir pruebas ya en curso.
- Se conserva la vigilancia continua de smartd; en este despliegue se ha retirado su programación fija de pruebas.

Validados trece escenarios simulados de la cadena y nueve del SMART corto, sintaxis y análisis estático. Código, servicios y VERSION sincronizados en proyecto, instalación activa y paquete. Sin iniciar copias o pruebas SMART reales ni cambiar los horarios de Telegram.

## v2.4.35

### Added

- Guía del perfil DNS de Movistar para Ubuntu, Docker, AdGuard Home, macOS y Tailscale, con comprobaciones y límites de alcance.
- Perfil opcional de respaldo DNS para systemd-resolved; requiere instalación explícita del administrador.

Los cambios DNS de este despliegue se conservan fuera del repositorio; no se publican credenciales ni se cambia automáticamente el proveedor de otras instalaciones. Se conservan los nombres internos, las copias, los horarios y el parche de CasaOS.

## v2.4.34

### Added

- CasaOS aparece en el apartado Actualizaciones del informe mediante consulta de la última release estable oficial de IceWhaleTech.
- El aviso distingue versiones nuevas, ausencia de una nueva release y errores de consulta; excluye betas y borradores y compara versiones numéricamente.
- Cuando hay una versión superior, indica revisar el parche local antes de actualizar. No sustituye el binario instalado ni activa actualizaciones automáticas.

Validados once escenarios aislados, sintaxis Bash y consulta oficial real. Comprobador e informe sincronizados en proyecto, instalación y paquete. Sin reinicios, copias ni envío de informes.

## v2.4.33

### Fixed

- El informe y ambas copias al Mac esperan hasta 180 segundos al montaje del USB después de autenticar SSH, con comprobaciones cada 10 segundos y protección temporal contra reposo.
- La comprobación del USB valida su punto de montaje real y diferencia errores de conexión, montaje, permisos y espacio disponible.

### Changed

- AdGuard Home aparece en Actualizaciones mediante consulta de la imagen estable oficial de Docker Hub, sin descargar ni instalar imágenes. Se compara la imagen realmente ejecutada para detectar también reconstrucciones de una misma versión.
- Se retira el análisis histórico de fallos de CasaOS de las últimas 24 horas; se mantiene la comprobación del estado del servicio.
- La prueba de la cadena nocturna contempla el paso de limpieza Docker y su posible fallo.

Se conservan los 30 intentos SSH, horarios, reintentos de transferencias y cupos de borrado. Pruebas aisladas de USB y AdGuard, ocho escenarios de la cadena nocturna y cinco pruebas del guardián de Jellyfin superados. Proyecto, instalación y paquete comprobados. Esta publicación no ejecuta copias ni envía informes.

## v2.4.32

### Changed

- La apertura de la sesión SSH protegida con el Mac pasa de 20 a 30 intentos en ambas copias: Time Capsule y espejo general.
- Se mantienen los 15 segundos entre intentos, los demás tiempos de espera y la protección temporal contra reposo.
- Sin cambios de horarios, reintentos de transferencias ni límites de borrado: 50 diarios fuera de PS4 & PS5, PS4 & PS5 exenta y 20 por carpeta de Time Capsule.

Validado el cambio exacto de dos líneas, la sintaxis Bash, la coincidencia del código entre proyecto, instalación y paquete y una prueba aislada de 30 intentos fallidos, 29 pausas y limpieza de sesiones. La prueba no utiliza la red ni inicia copias. Aumentar los intentos no garantiza despertar macOS. Sin reinicios al publicar.

La prueba antigua tests/test-nightly.sh mantiene el fallo preexistente por no contemplar el paso de limpieza Docker; no se modifica en esta versión.

## v2.4.31

### Changed

- Ambas copias al Mac (Time Capsule y espejo general) permiten hasta 20 intentos para establecer la sesión SSH protegida.
- Se conservan los 15 segundos entre intentos, la sesión persistente y la protección temporal contra reposo.
- VERSION se actualiza a 2.4.31 y esta publicación incorpora el código de los 20 intentos.
- Sin cambios en horarios, reintentos de transferencias o límites de borrado: 50 diarios fuera de PS4 & PS5, carpeta PS4 & PS5 exenta y 20 por carpeta de Time Capsule.

El código de los 20 intentos ya estaba aplicado; esta versión lo consolida en una publicación nueva. Validado previamente con una prueba aislada de 20 intentos fallidos, 19 pausas y limpieza de sesiones, sin conexiones reales. Sintaxis y coincidencia del código entre proyecto, instalación y paquete comprobadas de nuevo. Aumentar los intentos no garantiza el despertar de macOS. Sin reinicios ni copias al publicar.

La prueba antigua tests/test-nightly.sh mantiene un fallo preexistente: no contempla el paso de limpieza Docker ya presente en la cadena. No se modifica en esta versión.

## v2.4.30

### Changed

- La apertura de la sesión SSH protegida con el Mac pasa de 10 a 20 intentos en ambas copias.
- Se mantienen los 15 segundos entre intentos y los demás tiempos de espera.
- Sin cambios en reintentos de transferencias, horarios ni límites de borrado: 50 diarios en el espejo general, PS4 & PS5 exenta y 20 por carpeta de Time Capsule.

Validado el cambio exacto de dos líneas, la sintaxis Bash y una prueba aislada de 20 intentos fallidos, 19 pausas y limpieza de sesiones, sin red ni copias reales. No garantiza el despertar de macOS. La prueba antigua tests/test-nightly.sh falla también en HEAD porque no contempla el paso ya existente de limpieza Docker; no se modifica en esta versión.

## v2.4.29

### Changed

- La apertura de la sesión SSH protegida con el Mac pasa de 3 a 10 intentos, tanto para Time Capsule como para el espejo general.
- Se mantienen los 15 segundos entre intentos y los demás tiempos de espera.
- No se añaden reintentos de transferencias ni borrados. Se conservan el cupo diario de 50, PS4 & PS5 exenta y los 20 borrados por carpeta de Time Capsule.

Validado el cambio exacto de dos líneas, la sintaxis Bash y la sincronización entre proyecto, instalación y paquete. No se ha forzado un fallo real de diez intentos; aumentar los intentos no garantiza que macOS despierte. Sin cambios de horarios o ajustes de energía.

## v2.4.28

### Fixed

- El espejo general al Mac mantiene una sesión SSH persistente con protección temporal contra reposo, igual que la copia Time Capsule → Mac.
- La sesión se cierra al terminar, fallar o recibir INT/TERM; si no se establece, no comienza la copia.
- Las comprobaciones de conexión utilizan la sesión compartida y reintentos limitados para errores SSH de transporte.
- Se mantienen el cupo persistente de 50 borrados diarios, la excepción PS4 & PS5 y la ausencia de reintentos automáticos de transferencias.

Validado con pruebas aisladas de cierre y fallo de sesión, sintaxis Bash/Python y una simulación programada en el servidor el 13/10/2026, terminada con código 0. Pendiente validar una transferencia prolongada y la siguiente copia nocturna. Sin cambios de horarios ni ajustes de energía del Mac.

## v2.4.27

### Added

- FileZilla aparece en el apartado Actualizaciones del informe, junto a Jellyfin y Transmission.
- La comprobación consulta el digest de la imagen LinuxServer publicada en Docker Hub y muestra la compilación instalada completa.
- Se distinguen los estados al día, actualización disponible y consulta no completada, sin descargar imágenes ni actualizar contenedores.
- La integración se incluye en el paquete de instalación y actualización mediante los directorios bin y modules existentes.

Validado con ocho pruebas aisladas y una consulta real: FileZilla 3.69.6-1-ls38 al día. Sin cambios de horarios, límites de borrado ni reinicios al publicar. La configuración privada de FileZilla no se publica.

## v2.4.26

### Fixed

- Time Capsule → Mac mantiene una sesión SSH persistente y una protección temporal contra reposo durante la copia.
- Las cuatro carpetas de destino se comprueban en una sola sesión, con reintentos limitados para fallos SSH de transporte.
- Los errores de conexión ya no se anuncian como carpetas inexistentes.
- La sesión temporal se cierra al finalizar o interrumpir la ejecución.
- Sin cambios de horarios ni límites: Time Capsule conserva 20 borrados por carpeta; el espejo general, 50 diarios con PS4 & PS5 exenta.

Validado mediante pruebas aisladas y simulaciones en el servidor, sin transferir ni borrar datos. Pendiente de comprobar una copia nocturna prolongada; no se certifica el despertar inicial de un Mac dormido.

## v2.4.20

### Fixed

- Corregido el contador preventivo de borrados de las copias espejo al Mac.
- La protección reconoce ahora las dos formas de salida utilizadas por rsync.
- Las copias se bloquean correctamente cuando se superarían los 50 borrados.
- Añadida una validación aislada del contador antes de publicar la corrección.


## v2.4.19

### Fixed

- Añadidos cinco reintentos antes de declarar inaccesible el USB del Mac.
- Evitados falsos avisos rojos provocados por fallos SSH transitorios en macOS 27.0.1.
- La comprobación realiza hasta seis intentos totales antes de afectar al estado general.



# Changelog

## v2.3.25

### Fixed

- Fixed FumetaOS backup script error handling.
- Fixed backup creation failure handling.
- Improved backup file ownership consistency.
- Backup files are now assigned to the `server` user and group.

## v2.3.24

### Fixed

- Fixed CasaOS crash caused by invalid SMB connection state.
- Improved stability after removing stale network mount references.
- Prevented SMB client state from breaking FumetaOS service operation.

## v2.3.23

### Improved

- Improved FumetaOS Watch service monitoring.
- Added warning state before reporting service failures.
- Prevented repeated Telegram alerts during persistent service outages.
- Improved service recovery detection.## v2.3.22

### Added

- Added application health monitoring.
- Added Jellyfin health validation.
- Added Transmission health validation.

### Improved

- Improved Telegram daily report formatting.
- Fixed duplicated Telegram report header.
- Improved application status reporting.

## v2.3.21

### Added

- Added application health monitoring.
- Added Docker health detection.
- Added custom health validation for Transmission.
- Added Jellyfin health validation.

### Improved

- Application reports now show real service health state.
- Jellyfin monitoring updated for CasaOS port mapping.

# 2.3.20

## Aplicaciones

- Corregida integración de Jellyfin con CasaOS.
- Migrada gestión de Jellyfin a instalación controlada por CasaOS.
- Corregidos montajes persistentes de biblioteca multimedia.
- Manteniendo configuración de usuario y datos mediante AppData.
- Actualizado Jellyfin a versión 10.11.10.

## Mantenimiento

- Eliminadas configuraciones antiguas de Jellyfin que podían interferir con CasaOS.
- Limpieza de definiciones duplicadas de aplicaciones.

# 2.3.0

## Nuevas funciones

- Añadido sistema de eventos persistente
- Añadido registro local de eventos del sistema
- Añadido visor de eventos FumetaOS Events
- Mejorado el sistema FumetaOS Watch
- Mejorado FumetaOS Doctor con nuevas comprobaciones


## Monitorización

- Añadida monitorización de timers FumetaOS
- Mejor integración entre Watch y Events
- Mejoras en diagnóstico del sistema
- Mejoras en comprobaciones de servicios


## Instalación y actualización

- Mejorado instalador FumetaOS
- Unificada gestión de timers en instalación y actualización
- Mejorado sistema de construcción de paquetes


## Interfaz

- Mejoras visuales en herramientas de consola
- Nuevos paneles de estado
- Preparación de vistas tipo dashboard


---

# 2.2.5

## Sistema

- Añadido gestor de servicios FumetaOS
- Añadido comando:
  - `fumetaos services`

## Monitorización

- Añadido sistema Watch
- Añadidas alertas Telegram
- Añadida monitorización de:
  - Servicios
  - Temperatura
  - Discos
  - Aplicaciones


## Dashboard

- Integración de servicios en Dashboard
- Mejoras en presentación del estado general


## Instalación

- Añadido generador de paquetes FumetaOS
- Mejoras en servicios systemd


---

# 2.2.0

## Base del sistema

- Nueva estructura modular FumetaOS
- Sistema de módulos de monitorización
- Gestión de aplicaciones Docker
- Configuración centralizada


## Monitorización

- Estado del sistema
- Memoria
- Temperaturas
- Discos
- SMART
- Aplicaciones


## Herramientas

- Dashboard principal
- Health check
- Doctor
- Backup
- History
- Update
