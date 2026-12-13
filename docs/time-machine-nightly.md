# Coordinación opcional de Time Machine

El servidor pausa el Time Machine del Mac antes de iniciar la cadena nocturna y restaura su estado automático anterior al terminar, incluso cuando systemd marca fallo. No desmonta el volumen ni elimina copias. No garantiza eliminar todos los avisos de expulsión SMB.

El coordinador envía Wake-on-LAN y comprueba SSH cada cinco segundos, hasta una hora. En cuanto obtiene acceso, solicita la pausa y espera su confirmación. Si el Mac no responde, o la pausa falla, **no se ejecuta la cadena nocturna**. Debe estar activado el despertar por red del Mac; Wake-on-LAN por Wi-Fi o con la tapa cerrada depende del equipo y de la red. Una dirección DHCP o MAC privada que cambie exige actualizar la configuración.

## Servidor Linux

Copiar `config/nightly-time-machine.json.example` a `/etc/fumetaos/nightly-time-machine.json`, root:root 0600, y ajustar dirección IPv4, broadcast, MAC, usuarios y ruta de la clave. La clave permanece en el servidor; nunca incluirla en Git. La conexión SSH debe estar autorizada y su clave de host conocida para el usuario `local_user`.

El instalador/actualizador instala el coordinador en una ruta propiedad de root. Si encuentra configuración válida, instala el drop-in `config/systemd/fumetaos-nightly.service.d/90-time-machine.conf`. Sin configuración, no activa esta función. `--check` valida la configuración sin enviar paquetes ni conectar al Mac.

## Mac

Instalar `config/macos/fumetaos-time-machine-guard` como `/usr/local/libexec/fumetaos-time-machine-guard`, root:wheel 0755. Crear `/etc/fumetaos-time-machine.conf` a partir del ejemplo, root:wheel 0600. Requiere `MAC_USER`, `SERVER_USER`, `SERVER_HOST` y `SERVER_KEY`.

Autorizar en sudoers únicamente los argumentos `pause` y `resume` del helper, para el usuario SSH del Mac, sin contraseña. Validar con `visudo`; no autorizar órdenes arbitrarias. Instalar el plist incluido en `/Library/LaunchDaemons/`, root:wheel 0644, y cargarlo con `launchctl bootstrap system`.

El estado temporal se guarda en `/var/db/fumetaos-time-machine-pause`. El guardián comprueba cada minuto si la cadena terminó (tras dos minutos de margen) y recupera el estado previo. Si el servidor permanece inaccesible, restaura tras seis horas desde el inicio de la pausa. Si la cadena sigue confirmada como activa, mantiene la pausa. Un Mac apagado o dormido no ejecuta el guardián hasta volver a estar disponible.

## Verificación

Las pruebas unitarias no inician copias ni cambian Time Machine. La comprobación de instalación debe probar una pausa y reactivación breves con el Mac accesible, conservando el estado automático previo. Comprobar después la primera cadena real y un despertar desde reposo; la lógica simulada no acredita que el firmware despierte el Mac.

Para desactivar la coordinación, primero restaurar Time Machine (`resume`), retirar el drop-in del servidor y recargar systemd. Desinstalar los componentes del Mac solo después de comprobar que su estado anterior se ha restaurado.
