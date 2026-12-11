# Correcciones de la auditoría del 11/12/2026

Correcciones incluidas en FumetaOS v2.4.75. El código y los instaladores conservan las mejoras descritas; los ajustes específicos de SSH y CasaOS se aplicaron y verificaron por separado en el servidor el 11/12/2026.

## Código

- Lectores sudo independientes en `/usr/local/libexec/fumetaos`, instalados como root:root 0755, directorio root:root 0755. Las reglas sudoers y los consumidores usan esa ruta. Las copias del proyecto no reciben autorización NOPASSWD.
- Aplicador del firewall en la misma ruta controlada por root; la unidad del firewall utiliza esta copia.
- Cadenas Docker IPv4 e IPv6, con conexiones establecidas, Tailscale y puerto 51413 permitidos; IPv4 permite además 192.168.1.0/24. El resto entrante por la interfaz predeterminada se descarta. La política no equivale a bloquear toda interfaz futura y no sustituye UFW para servicios del host.
- Verificador comprueba contenido y orden completos de las cadenas propias y la posición/unicidad del salto. Un estado incorrecto devuelve error.
- Histórico: retención de 90 días con corte inclusivo, conservación de entradas desconocidas, permisos y propietario; reemplazo atómico y bloqueo compartido con el registro. `history` reenvía argumentos.
- Verificación cifrada pendiente si falta la marca, también fuera del lunes.

## Aplicación específica al servidor

La aplicación en el servidor se realizó con sudo autenticado. Se validaron hashes y versiones anteriores, se conservaron los originales tocados y se probó el firewall en una red aislada antes de aplicarlo. Los auxiliares temporales se retiraron tras comprobar el resultado.

- Directorios de aplicaciones CasaOS root:root 0755; Compose root:root 0600. Solo se cambian directorios de apps y sus Compose, no el árbol de datos ni los montajes Docker.
- SSH: contraseña y teclado interactivo desactivados, root deshabilitado, X11 deshabilitado, MaxAuthTries 3 y claves permitidas. Se comprueba sintaxis y contexto del cliente. Se recarga SSH conservando sesiones existentes; una reversión temporizada restaura la configuración anterior si no se confirma una conexión nueva por clave.
- No se reinician los contenedores ni Samba para aplicar permisos. La actualización normal de Ubuntu puede reiniciar servicios si necesitan actualizarse; se informa de ello al ejecutar el procedimiento.
- El firmware del Macmini6,1 informa DMAR sin remapeo de interrupciones. No se desactiva la IOMMU ni se oculta el aviso. La VM comprobada no tiene hostdev; no hay una solución de firmware verificada. Este punto permanece abierto, no corregido.

Validación: 122 pruebas Python y 28 escenarios simulados correctos en Ubuntu, prueba real del firewall en una red aislada y comprobación posterior de acceso por clave, permisos, servicios y aplicaciones. El control temporizado confirmó que debía conservar el endurecimiento SSH.

La publicación no aplica automáticamente el endurecimiento SSH ni cambia permisos de Compose en otras instalaciones. Esos ajustes requieren evaluar el acceso y la configuración propios. El aviso DMAR no se considera resuelto.
