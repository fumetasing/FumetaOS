# Avisos por incidencias

La instalación actual usa `/etc/fumetaos/alerts-only` (root:root, 0644). Silencia éxitos Docker, eventos informativos y recuperaciones; mantiene errores y avisos que requieren atención. El resultado de cada actualización sigue registrado localmente.

`fumetaos-report.timer` queda desactivado; instalador y actualizador no lo reactivan. `fumetaos-report` sigue disponible a demanda. No se modifican las copias ni su horario.

Watch mantiene su frecuencia de cinco minutos. El monitor adicional comprueba aplicaciones, protección, timers, antigüedad y resultado de copias/cadena, reinicio pendiente, temperatura, VM y actualizaciones Docker pendientes/bloqueadas. También consulta el estado de las unidades de copia, actualizaciones y SMART sin iniciar pruebas ni consultar discos. Espera dos observaciones consecutivas (aproximadamente 5–10 minutos), envía una vez por sección y gravedad, se rearma cuando desaparece y reintenta si Telegram falla. Una incidencia distinta en la misma sección y gravedad puede no generar otro aviso hasta que se recupere: no sustituye un registro detallado de cada evento.

Durante una cadena nocturna activa omite estos chequeos para evitar falsos positivos por pausas de mantenimiento. Los avisos de error propios de cada tarea siguen funcionando y pueden coincidir con una alerta del monitor. Los monitores existentes de servicios, recursos y Time Capsule se conservan.

`python3 -B /opt/fumetaos/core/watch-alerts.py --check` solo consulta: no envía Telegram ni guarda estado.

Límites: el servidor no puede avisar de su apagado total ni de una caída de Internet/Telegram mientras dure. Haría falta vigilancia externa para detectarlos. No se configura aquí. No se han añadido reparaciones automáticas nuevas ni reinicios automáticos.

## Confirmación diaria

`fumetaos-heartbeat.timer` ejecuta la comprobación a las 07:00 Europe/Madrid y envía exactamente «Todo OK» solo si todos sus resultados son correctos. Comprueba también servicios, espacio y memoria. No hace consultas SMART: consulta las unidades de las pruebas nocturnas. No es una certificación de ausencia de vulnerabilidades ni prueba de todas las funciones. Si la cadena nocturna aún está activa, no envía el OK.

Sin envío retroactivo al arrancar: `Persistent=false`. Deduplica por día y solo registra el envío después de que Telegram lo acepte. La falta de mensaje requiere revisar: puede ser servidor, tarea, red o Telegram. No confirma que la notificación haya llegado o sido leída en el teléfono.
