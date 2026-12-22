#!/bin/bash

set -eo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

###########################################################
# FumetaOS
# Installer
###########################################################

BASE="/opt/fumetaos"
PACKAGE="$BASE/install/package"
BACKUP_DIR="/mnt/datos/backups/fumetaos"

FUMETAOS_TIMERS="
fumetaos-watch.timer
fumetaos-history.timer
fumetaos-history-clean.timer
fumetaos-nightly.timer
fumetaos-timecapsule-watch.timer
"

source "$SCRIPT_DIR/../core/package-validation.sh"
source "$SCRIPT_DIR/../core/installation-backup.sh"

check_system() {
	echo "🔎 Comprobando sistema..."
	echo

	if [ -f /etc/os-release ]; then
		. /etc/os-release
		echo "✅ Sistema: $PRETTY_NAME"
	else
		echo "❌ Sistema no detectado"
		exit 20
	fi

	echo "🏗️ Arquitectura: $(uname -m)"

	if command -v systemctl >/dev/null; then
		echo "✅ Systemd disponible"
	else
		echo "❌ Systemd no disponible"
		exit 20
	fi

	echo
}

crear_backup_previo() {
	[[ -f "$BASE/VERSION" ]] || return 0
	echo "⚠️ Instalación existente detectada"

	local extras=()
	if [[ -d "$BASE/apps" ]]; then
		extras+=(apps)
	fi
	crear_respaldo_instalacion "$BASE" "$BACKUP_DIR" fumetaos-preinstall "" "" "${extras[@]}"
}

validar_configuracion_instalacion() {
	local activa="$BASE/config/fumetaos.conf"
	local incluida="$PACKAGE/config/fumetaos.conf"

	if [[ -e "$activa" || -L "$activa" ]]; then
		if [[ -f "$activa" && -s "$activa" && -r "$activa" ]]; then
			return 0
		fi
		printf '❌ Revisa %s. La configuración existente debe ser un archivo legible y no vacío.\n' "$activa" >&2
		return 20
	fi
	if [[ -f "$incluida" && -s "$incluida" && -r "$incluida" ]]; then
		return 0
	fi
	printf '❌ Prepara %s o %s a partir de fumetaos.conf.example antes de instalar.\n' "$activa" "$incluida" >&2
	return 20
}

copiar_configuracion() (
	shopt -s dotglob nullglob
	local archivo

	install -D -o root -g server -m 640 -- \
		"$PACKAGE/config/fumetaos.conf" "$BASE/config/fumetaos.conf"
	for archivo in "$PACKAGE/config/"*; do
		[[ "${archivo##*/}" != fumetaos.conf ]] || continue
		cp -r -- "$archivo" "$BASE/config/"
	done
)

simular() {
	echo
	echo "🧪 Modo simulación"
	echo

	echo "📁 Crearía:"
	echo "$BASE/data"

	echo

	echo "📦 Copiaría:"
	echo "✅ bin"
	echo "✅ core"
	echo "✅ modules"
	echo "✅ apps"

	echo

	echo "⚙️ Instalaría servicios:"

	for SERVICE in "$PACKAGE/services/"*; do
		echo "✅ $(basename "$SERVICE")"
	done

	echo

	echo "⏱️ Activaría timers:"

	for TIMER in $FUMETAOS_TIMERS; do
		echo "✅ $TIMER"
	done

	echo

	echo "🏷️ Versión final:"
	echo "$FUMETAOS_VERSION"

	echo

	echo "✅ Simulación completada"
}

configurar_needrestart() {
 python3 -B "$PACKAGE/install/smb-upgrade-policy.py" "$PACKAGE" || return 20
	local origen="$PACKAGE/config/needrestart/99-fumetaos-nightly.conf"

	if ! command -v needrestart >/dev/null 2>&1; then
		return 0
	fi
	perl -c "$origen" || return 20
	install -D -m 644 "$origen" \
		/etc/needrestart/conf.d/99-fumetaos-nightly.conf || return 20
	echo "✅ needrestart conserva la cadena nocturna y la actualización en curso"
}

configurar_arranque_proteccion_docker() {
	install -D -o root -g root -m 644 \
		"$PACKAGE/config/systemd/docker.service.d/90-fumetaos-firewall.conf" \
		/etc/systemd/system/docker.service.d/90-fumetaos-firewall.conf
}

configurar_journald() {
	local JOURNALD_SOURCE="$PACKAGE/config/systemd/journald.conf.d/90-fumetaos.conf"
	local JOURNALD_DEST="/etc/systemd/journald.conf.d/90-fumetaos.conf"

	echo "🧾 Configurando retención del journal"

	[ -f "$JOURNALD_SOURCE" ] || {
		echo "❌ No existe la configuración de journald"
		exit 20
	}

	install -D -m 644 \
		"$JOURNALD_SOURCE" \
		"$JOURNALD_DEST" || exit 20

	systemctl restart systemd-journald.service || exit 20
	systemctl is-active --quiet systemd-journald.service || exit 20

	journalctl --rotate || exit 20
	journalctl --vacuum-size=1G || exit 20

	echo "✅ Journal limitado a 1 GB"
}
instalar() {
	echo
	echo "🚀 Instalando FumetaOS $FUMETAOS_VERSION"
	echo

	if [[ "$EUID" -ne 0 ]]; then
		echo "❌ Ejecuta el instalador con sudo." >&2
		exit 20
	fi

	crear_backup_previo
	python3 -B "$PACKAGE/core/migrate-runtime.py" "$BASE" || return 20
	configurar_journald
	configurar_needrestart
	configurar_arranque_proteccion_docker

	mkdir -p "$BASE/data"

	echo "📦 Copiando binarios"
	cp -r "$PACKAGE/bin" "$BASE/"

	echo "📦 Copiando core"
	cp -r "$PACKAGE/core" "$BASE/"

	echo "📦 Copiando módulos"
	cp -r "$PACKAGE/modules" "$BASE/"

	echo "📦 Copiando apps"
	cp -r "$PACKAGE/apps" "$BASE/"

	if [ ! -f "$BASE/config/fumetaos.conf" ]; then
		echo "📦 Copiando configuración"
		copiar_configuracion
	else
		echo "⏭️ Conservando configuración existente"
	fi

	for runtime_dir in services sudoers; do
		[[ ! -L "$BASE/$runtime_dir" ]] || return 20
		mkdir -p "$BASE/$runtime_dir"
		cp -r -- "$PACKAGE/$runtime_dir/." "$BASE/$runtime_dir/" || return 20
	done
	install -o root -g root -m 644 "$PACKAGE/VERSION" "$BASE/VERSION"
	python3 -B "$PACKAGE/core/runtime-security.py" --harden "$BASE" || return 20
	python3 -B "$BASE/core/watch-state-permissions.py" "$BASE" || return 20

	# Copias independientes: /opt/fumetaos/bin puede enlazar a un proyecto editable.
	for TRUST_PATH in /usr/local /usr/local/libexec /usr/local/libexec/fumetaos; do
		[[ ! -L "$TRUST_PATH" ]] || return 20
		if [[ -e "$TRUST_PATH" ]]; then
			[[ -d "$TRUST_PATH" && "$(stat -c %u "$TRUST_PATH")" == 0 ]] || return 20
			[[ $(stat -c %a "$TRUST_PATH") =~ ^[0-7][0145][0145]$ ]] || return 20
		fi
	done
	install -d -o root -g root -m 755 /usr/local/libexec/fumetaos
	for HELPER in fumetaos-casaos-journal fumetaos-docker-firewall-status fumetaos-docker-firewall fumetaos-nightly-time-machine fumetaos-network fumetaos-docker-manual; do
		[[ ! -L "/usr/local/libexec/fumetaos/$HELPER" ]] || return 20
		install -o root -g root -m 755 "$PACKAGE/bin/$HELPER" "/usr/local/libexec/fumetaos/$HELPER"
	done

	if [ ! -e /etc/fumetaos/network.json ]; then
		install -D -o root -g root -m 644 "$PACKAGE/config/network.json.example" /etc/fumetaos/network.json
	fi
	/usr/local/libexec/fumetaos/fumetaos-network interface >/dev/null || return 20

	# La coordinación es opcional: solo se activa con configuración privada válida.
	if [ -e /etc/fumetaos/nightly-time-machine.json ] || [ -L /etc/fumetaos/nightly-time-machine.json ]; then
		/usr/local/libexec/fumetaos/fumetaos-nightly-time-machine --check || return 20
		install -o root -g root -m 755 "$PACKAGE/bin/fumetaos-nightly-time-machine" /usr/local/libexec/fumetaos-nightly-time-machine
		install -D -o root -g root -m 644 "$PACKAGE/config/systemd/fumetaos-nightly.service.d/90-time-machine.conf" /etc/systemd/system/fumetaos-nightly.service.d/90-time-machine.conf
	fi

	if [ -d "$PACKAGE/sudoers" ]; then
		echo "🔐 Instalando permisos limitados"
		find "$PACKAGE/sudoers" -maxdepth 1 -type f -print0 |
			while IFS= read -r -d "" REGLA_SUDOERS; do
				install -m 440 "$REGLA_SUDOERS" "/etc/sudoers.d/$(basename "$REGLA_SUDOERS")"
			done
	fi

	echo "⚙️ Instalando servicios"
	find "$PACKAGE/services" -type f -print0 |
		while IFS= read -r -d "" SERVICE; do
			DESTINO="/etc/systemd/system/${SERVICE#"$PACKAGE/services/"}"
			install -D -m 644 "$SERVICE" "$DESTINO"
		done

	echo "🔄 Recargando systemd"
	systemctl daemon-reload

	# UPnP y firewall abiertos solo mientras haya descargas pendientes.
	if [ -f "$BASE/core/transmission-ports.py" ] &&
		[ "$(docker inspect --format '{{.HostConfig.NetworkMode}}' transmission 2>/dev/null)" = host ]; then
		systemctl enable --now fumetaos-transmission-ports.service || exit 20
	fi

	# Recuperación exclusiva de Jellyfin tras montajes tardíos al arrancar.
	if [ -f "$BASE/bin/fumetaos-jellyfin-mount-guard" ] &&
		systemctl cat fumetaos-jellyfin-mount-guard.service >/dev/null 2>&1; then
		echo "🛠️ Activando recuperación de montajes de Jellyfin"
		systemctl enable fumetaos-jellyfin-mount-guard.service || exit 20
		systemctl start --no-block fumetaos-jellyfin-mount-guard.service || exit 20
	fi

	if systemctl cat fumetaos-docker-firewall.service >/dev/null 2>&1; then
		echo "🔒 Activando protección Docker"
		systemctl enable --now fumetaos-docker-firewall.service
		systemctl reload fumetaos-docker-firewall.service
	fi

	echo
	echo "⛓️ Retirando temporizadores sustituidos por la cadena"
	for TIMER in \
		fumetaos-backup.timer \
		fumetaos-timecapsule-mac-backup.timer \
		fumetaos-mac-backup.timer \
		fumetaos-recovery-backup.timer \
		fumetaos-recovery-verify.timer \
		fumetaos-system-upgrade.timer \
		fumetaos-smart-test.timer; do
		if systemctl cat "$TIMER" >/dev/null 2>&1; then
			systemctl disable --now "$TIMER" || exit 20
		fi
		rm -f -- "/etc/systemd/system/$TIMER" || exit 20
	done
	systemctl daemon-reload || exit 20

	# Ubuntu proporciona estas unidades. Solo se desactivan.
	for TIMER in apt-daily.timer apt-daily-upgrade.timer; do
		systemctl disable --now "$TIMER" || true
	done

	# Evitar que Persistent=true lance una copia al activar el timer por primera vez.
	if [ ! -e /var/lib/systemd/timers/stamp-fumetaos-nightly.timer ]; then
		install -d -m 755 /var/lib/systemd/timers || exit 20
		touch /var/lib/systemd/timers/stamp-fumetaos-nightly.timer || exit 20
	fi

	echo
	echo "⏱️ Activando timers"

	# Los informes completos se reservan al comando manual.
	systemctl disable --now fumetaos-report.timer || exit 20

	for TIMER in $FUMETAOS_TIMERS; do
		systemctl enable "$TIMER"
		systemctl start "$TIMER"
	done

	echo
	echo "🏷️ Actualizando versión"
	echo "$FUMETAOS_VERSION" >"$BASE/VERSION"

	echo
	echo "🩺 Doctor"
	if "$BASE/bin/fumetaos-doctor"; then
		:
	else
		ESTADO_DOCTOR=$?
		echo "❌ Doctor ha detectado problemas; revisa las comprobaciones anteriores." >&2
		echo "Los cambios aplicados no se han revertido." >&2
		exit "$ESTADO_DOCTOR"
	fi

	echo
	echo "✅ FumetaOS instalado correctamente"
}

if [[ "${BASH_SOURCE[0]}" == "$0" ]]; then
	case "${1:-}" in
	--check | --dry-run | --install)
		if [[ "$1" == --install ]]; then
			exec 9<"$BASE/install"
			flock -n 9 || {
				echo "❌ Ya hay una operación sobre el paquete en curso." >&2
				exit 20
			}
		fi
		check_system
		validar_contenido_paquete "$PACKAGE" $FUMETAOS_TIMERS
		validar_configuracion_instalacion
		echo "✅ Paquete $FUMETAOS_VERSION validado."
		case "$1" in
		--dry-run) simular ;;
		--install) instalar ;;
		esac
		;;
	*)
		printf 'Uso: %s --check | --dry-run | --install\n' "$0"
		exit 2
		;;
	esac
fi
