#!/bin/sh
# Scoped to FumetaOS-managed APT only. No effect on manual service administration.
if [ "${FUMETAOS_MANAGED_UPGRADE:-}" = 1 ]; then
 case "${1:-}" in --quiet) shift ;; esac
 service=${1:-}; action=${2:-}
 case "$service" in smbd|smbd.service|nmbd|nmbd.service|winbind|winbind.service|samba|samba.service|samba-ad-dc|samba-ad-dc.service)
  case "$action" in start|stop|restart|try-restart|force-reload|reload-or-restart)
   umask 022
   printf '%s\n' 'Reinicio SMB pendiente: actualización instalada; falta cierre seguro de Time Machine.' > /var/lib/fumetaos/smb-restart-pending
   exit 101 ;;
  esac ;;
 esac
fi
exit 0
