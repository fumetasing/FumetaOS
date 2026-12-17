# Arquitectura de FumetaOS

FumetaOS automatiza la operación de un servidor Ubuntu con CasaOS. El
[README](../README.md) describe los comandos y la programación de referencia.

## Componentes

- Los comandos de `bin/` usan las funciones comunes de `core/`. Las unidades
  de `services/` programan copias, mantenimiento y monitorización.
- CasaOS administra los proyectos Docker Compose. FumetaOS consulta sus
  contenedores y servicios para generar el informe de salud. El servidor
  conserva los Compose efectivos.
- El servidor monta los recursos de datos y SMB que utilizan las aplicaciones.
  Las máquinas virtuales dependen de libvirt y de sus discos.
- El instalador utiliza el paquete generado por el proyecto. El actualizador
  convierte los enlaces antiguos del código activo en copias protegidas sin modificar
  sus destinos en el proyecto. Conserva la configuración privada y dispone de
  recuperación si falla la sustitución de esos enlaces.

## Copias y recuperación

La cadena nocturna coordina la copia local, el espejo de Time Capsule a Data WD,
la recuperación cifrada y el espejo general a Data WD. Después ejecuta el
mantenimiento y las verificaciones programadas.

Ubuntu ejecuta ambos espejos directamente sobre `/mnt/data-wd`. El Mac puede
acceder a Data WD por SMB.

El espejo sincroniza por separado el repositorio Restic y comparte el bloqueo
de recuperación. Consulta la [guía de recuperación](RECUPERACION.md) y la
[guía del espejo Restic](ESPEJO-RESTIC-SIN-CUPO.md).

Conserva en privado el inventario de red, discos, montajes, Compose e identidades.
Guarda las credenciales de restauración fuera de Git y del repositorio cifrado.
