#!/bin/bash

# Estado de la última cadena nocturna, dentro del informe diario existente.
STATUS_FILE="${FUMETAOS_NIGHTLY_STATUS_FILE:-/var/lib/fumetaos-nightly-status}"

format_time() {
	date -d "@$1" '+%d/%m/%Y %H:%M' 2>/dev/null ||
		date -r "$1" '+%d/%m/%Y %H:%M'
}

if [ ! -e "$STATUS_FILE" ]; then
	echo 'ℹ️ Cadena nocturna: pendiente de registrar la primera ejecución'
	exit 0
fi

if [ ! -r "$STATUS_FILE" ]; then
	echo '🔴 Cadena nocturna: no se puede leer el resultado'
	exit 20
fi

version='' start='' end='' result='' step='' failed=''
while IFS= read -r line || [ -n "$line" ]; do
	key=${line%%=*}
	value=${line#*=}
	case "$key" in
	version) version=$value ;;
	start) start=$value ;;
	end) end=$value ;;
	result) result=$value ;;
	step) step=$value ;;
	failed) failed=$value ;;
	esac
done <"$STATUS_FILE"

if [ "$version" != 1 ] ||
	! [[ "$start" =~ ^[1-9][0-9]*$ ]] ||
	! [[ "$end" =~ ^(0|[1-9][0-9]*)$ ]] ||
	[[ "$step" == *$'\n'* ]] ||
	[[ "$failed" == *$'\n'* ]]; then
	echo '🔴 Cadena nocturna: resultado no válido'
	exit 20
fi

now=$(date +%s)
if [ "$start" -gt $((now + 300)) ]; then
	echo '🔴 Cadena nocturna: hora de inicio no válida'
	exit 20
fi

started_at=$(format_time "$start")

case "$result" in
success | failed)
	if [ "$failed" = 'Actualización de aplicaciones Docker' ] && [ ! -e /etc/fumetaos/docker-auto-update.json ] && [ $((now - start)) -le $((36 * 3600)) ]; then
		echo 'ℹ️ Última cadena: falló la actualización automática Docker, ya retirada'
		echo "   Fin: $ended_at; el fallo original se conserva en el histórico"
		exit 0
	fi
	if [ "$end" -lt "$start" ] || [ "$end" -gt $((now + 300)) ]; then
		echo '🔴 Cadena nocturna: hora de fin no válida'
		exit 20
	fi
	ended_at=$(format_time "$end")
	;;
running)
	if [ "$end" -ne 0 ]; then
		echo '🔴 Cadena nocturna: resultado no válido'
		exit 20
	fi
	;;
*)
	echo '🔴 Cadena nocturna: resultado no válido'
	exit 20
	;;
esac

case "$result" in
success)
	if [ $((now - start)) -gt $((36 * 3600)) ]; then
		echo "🔴 Cadena nocturna: sin ejecución reciente (última: $started_at)"
		exit 20
	fi
	echo '✅ Cadena nocturna completada'
	echo "   Inicio: $started_at"
	echo "   Fin: $ended_at"
	;;
failed)
	if [ "$failed" = 'Actualización de aplicaciones Docker' ] && python3 - "$end" <<'PY_DOCKER_RETRY'; then
import json,sys
from pathlib import Path
p=Path('/var/lib/fumetaos/docker-update-status.json')
try:
 info=p.lstat()
 if not p.is_file() or p.is_symlink() or info.st_uid!=0 or info.st_mode & 0o022 or info.st_mtime<=int(sys.argv[1]):raise ValueError()
 apps=json.loads(p.read_text())['apps']
 if not apps or any(r['result'] not in ('updated','current','stopped') or r.get('telegram_error') for r in apps.values()):raise ValueError()
except (OSError,ValueError,TypeError,KeyError):raise SystemExit(1)
PY_DOCKER_RETRY
		echo '✅ Incidencia Docker corregida con una ejecución posterior'
		echo "   La cadena original terminó con error el $ended_at; su histórico se conserva"
		exit 0
	fi
	# Preserve the failed-chain history, but recognize a later successful retry.
	if [ "$failed" = 'Copia local' ] && python3 - "$end" <<'PY_RECOVERY'; then
import json,subprocess,sys
since=int(sys.argv[1])
r=subprocess.run(['journalctl','-q','-u','fumetaos-backup.service','--since','@'+str(since),'-o','json','--no-pager'],capture_output=True,text=True,timeout=15)
if r.returncode:raise SystemExit(1)
last=None
for line in r.stdout.splitlines():
 try:
  item=json.loads(line);text=item.get('MESSAGE','');timestamp=int(item.get('__REALTIME_TIMESTAMP','0'))/1000000
 except (ValueError,TypeError):raise SystemExit(1)
 if timestamp<=since:continue
 if text.startswith('Finished fumetaos-backup.service'):last=True
 elif 'Failed with result' in text or text.startswith('Failed to start fumetaos-backup.service'):last=False
raise SystemExit(0 if last is True else 1)
PY_RECOVERY
		echo '✅ Incidencia de copia local corregida con una ejecución posterior'
		echo "   La cadena original terminó con error el $ended_at; su histórico se conserva"
		exit 0
	fi
	echo '🔴 Cadena nocturna terminada con errores'
	echo "   Inicio: $started_at"
	echo "   Fin: $ended_at"
	echo "   Falló: ${failed:-${step:-paso desconocido}}"
	exit 20
	;;
running)
	if [ $((now - start)) -gt $((12 * 3600)) ]; then
		echo "🔴 Cadena nocturna interrumpida (desde $started_at)"
		echo "   Último paso: ${step:-desconocido}"
		exit 20
	fi
	echo "🟡 Cadena nocturna en curso desde $started_at"
	echo "   Paso: ${step:-preparación}"
	exit 10
	;;
esac
