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

El vigilante permanece ejecutándose en segundo plano y comprueba el estado cada
30 segundos. launchd lo vuelve a iniciar si termina inesperadamente. Desde el servidor, con la identidad y usuario de la
configuración privada, la orden remota
`/usr/local/libexec/fumetaos-time-machine-ssh check` debe funcionar; `id` debe
ser rechazada. La comprobación de la pausa y su caducidad requiere una prueba
real autorizada, además de esas comprobaciones de acceso.

## Configuración del servidor

`/etc/fumetaos/nightly-time-machine.json` pertenece a root y no debe poder ser
modificado por otros. El ejemplo público no contiene credenciales.

- `wait_seconds`: 120 por defecto, también si se omite. Una configuración
  explícita anterior se conserva: revísala al actualizar.
- `interval_seconds`: 30 por defecto.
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
al caducar el permiso de 1800 segundos (30 minutos), comprobado por el vigilante cada 30 segundos.

### Reinicios de Samba y reposo durante la copia

Las actualizaciones gestionadas por `fumetaos-system-upgrade` difieren los
reinicios de Samba mediante una política APT limitada a esa ejecución. Los
parches se instalan; el reinicio pendiente queda visible en el informe hasta
poder cerrar limpiamente el destino de Time Machine en el Mac. No se fuerza
ningún desmontaje ni se bloquean las actualizaciones de otros servicios.
La instalación se detiene si existe una `policy-rc.d` ajena, para no sustituir
una política administrativa sin revisarla.

El instalador del Mac admite `--server-name` y `--share` para identificar solo
ese destino. La operación SSH fija `prepare-smb-restart` pausa Time Machine,
cierra su imagen y desmonta exclusivamente su recurso SMB; mantiene la pausa
con caducidad hasta que el servidor termina y solicita `resume`.

El vigilante existente añade una protección de reposo de 90 segundos,
renovada mientras hay copia o permiso de mantenimiento y durante un breve
margen de cierre. Solo actúa con corriente, no mantiene la pantalla encendida
ni cambia la configuración de energía. No evita cortes físicos, pérdidas de
Wi-Fi ni garantiza vencer el reposo por cerrar la tapa. Las actualizaciones
manuales ajenas a esta cadena deben coordinarse antes de reiniciar Samba.

### Pausa de toda la cadena nocturna

Con configuración del Mac instalada, el servicio nocturno utiliza una única
pausa renovable: cierra limpiamente Time Machine antes del primer paso y
restaura su estado automático original al acabar, incluso si un paso falla.
Si no se confirma la pausa, no comienza la cadena. La espera sigue acotada
por la configuración privada; no se convierte en una espera indefinida.

El coordinador renueva cada 30 segundos el permiso de 1800 segundos (30 minutos) del Mac.
Las copias internas solo renuevan ese permiso; no lo liberan. Un reinicio
Samba dentro de la cadena tampoco reactiva Time Machine. Fuera de la cadena
se conserva la coordinación independiente de cada copia o reinicio SMB.

El cierre normal, un resultado fallido y una interrupción intentan restaurar
el estado previo. `ExecStopPost` recupera una sesión abandonada y detiene las
copias dedicadas; no mata APT a mitad de una actualización. Ante pérdida de
renovación se interrumpe la orquestación y se detienen sus copias. Si el
servidor desaparece, el vigilante del Mac restaura el estado al caducar el
permiso. Un Mac que ya tuviera desactivadas las copias automáticas sigue así.

La cadena nocturna espera cada 30 segundos mientras Time Machine copia, sin
llamar a stopbackup ni desmontar el destino durante la copia. Cuando está
inactivo, desactiva temporalmente nuevas copias automáticas, comprueba de nuevo
que no haya una copia en curso y solo entonces cierra la imagen y la conexión.
Si el Mac no confirma el estado o no permite el cierre, la cadena no empieza.
El reinicio SMB independiente se aplaza si Time Machine está ocupado.
