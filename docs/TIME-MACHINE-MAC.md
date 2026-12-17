# Coordinación de Time Machine en el Mac

El servidor copia multimedia y datos a `FumetaOS-Server`; estos espejos no son
copias del paquete de Time Machine. La pausa reduce la actividad simultánea
en el disco USB. No es un requisito de consistencia de esos dos espejos.

## Instalar o recuperar el coordinador

En el Mac, prepara una copia de este proyecto y la **clave pública** Ed25519
que usa el servidor para esta coordinación. No copies su clave privada al Mac.
Comprueba la huella de esa clave con `ssh-keygen -lf clave-publica.pub`.
Desde la raíz del proyecto, ejecuta (sustituyendo usuario e IP por los reales):

```sh
sudo python3 install/macos-time-machine.py \
  --mac-user usuario_del_mac \
  --server-address 192.168.1.3 \
  --public-key /ruta/clave-publica.pub
```

El instalador protege los dos programas de `config/macos/`, valida e instala
la regla de sudo limitada y carga `com.fumetaos.timemachine-guard` como servicio
del sistema. Añade o sustituye únicamente la clave indicada en `authorized_keys`,
con `from`, `restrict` y comando forzado. Conserva las demás claves. La operación
no inicia copias ni pide ni transmite contraseñas del Mac al servidor.

Comprueba después en el Mac:

```sh
launchctl print system/com.fumetaos.timemachine-guard
```

El vigilante se ejecuta cada 30 segundos y normalmente figura como `not running`
entre ejecuciones. Desde el servidor, con la identidad y usuario de la
configuración privada, la orden remota
`/usr/local/libexec/fumetaos-time-machine-ssh check` debe funcionar; `id` debe
ser rechazada. La comprobación de la pausa y su caducidad requiere una prueba
real autorizada, además de esas comprobaciones de acceso.

## Configuración del servidor

`/etc/fumetaos/nightly-time-machine.json` pertenece a root y no debe poder ser
modificado por otros. El ejemplo público no contiene credenciales.

- `wait_seconds`: 120 por defecto, también si se omite. Una configuración
  explícita anterior se conserva: revísala al actualizar.
- `interval_seconds`: 5 por defecto.
- `pause_required`: `false` permite ejecutar los dos espejos independientes
  con prioridad de E/S inactiva y prioridad de CPU baja si el Mac no responde.
  No modifica los paquetes de Time Machine ni reinicia Samba. La carga de E/S
  puede seguir afectando al rendimiento; no garantiza evitar desconexiones USB.
- Si `pause_required` se omite o vale `true`, se mantiene el comportamiento
  conservador: se omite la copia que no pudo coordinarse y se registra el error.
- Si el Mac responde pero falla la pausa, se conserva el error en ambos modos.
  No se oculta un coordinador mal instalado como si el portátil estuviera fuera.

Cuando la pausa se consigue, el servidor la renueva cada 30 segundos. Si pierde
la renovación, detiene la copia. El Mac recupera el estado automático anterior
al caducar el permiso de 180 segundos, comprobado por el vigilante cada 30.
