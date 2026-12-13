#!/bin/bash

###########################################################
# FumetaOS
# Events
###########################################################

source "$(dirname "${BASH_SOURCE[0]}")/common.sh"

EVENTS_FILE="$DATA_DIR/events.log"

mkdir -p "$DATA_DIR"

###########################################################
# Registrar evento
###########################################################

event_log() {

	TYPE="$1"
	TITLE="$2"
	MESSAGE="$3"

	DATE=$(date +"%Y-%m-%d %H:%M:%S")

	echo "$DATE | $TYPE | $TITLE | $MESSAGE" >>"$EVENTS_FILE"

}

###########################################################
# Enviar evento Telegram
###########################################################

event_send() {

	TYPE="$1"
	TITLE="$2"
	MESSAGE="$3"

	case "$TYPE" in

	info)

		ICON="🟢"
		HEADER="INFO"

		;;

	warning)

		ICON="🟡"
		HEADER="WARNING"

		;;

	orange)

		ICON="🟠"
		HEADER="WARNING"

		;;

	error)

		ICON="🔴"
		HEADER="ERROR"

		;;

	recovery)

		ICON="🟢"
		HEADER="RECOVERY"

		;;

	*)

		ICON="ℹ️"
		HEADER="EVENT"

		;;

	esac

	event_log \
		"$TYPE" \
		"$TITLE" \
		"$MESSAGE"

	if [ -f /etc/fumetaos/alerts-only ] && { [ "$TYPE" = info ] || [ "$TYPE" = recovery ]; }; then
		return 0
	fi

	DATE=$(date '+%d/%m/%Y %H:%M')

	TEXT="
━━━━━━━━━━━━━━━━

${ICON} FumetaOS ${HEADER}

${TITLE}

${MESSAGE}

🕒 ${DATE}

━━━━━━━━━━━━━━━━
"

	echo "$TEXT" | "$BIN_DIR/telegram-notify"

}

###########################################################
# Tipos de evento
###########################################################

event_warning() {

	event_send \
		warning \
		"$1" \
		"$2"

}

event_error() {

	event_send \
		error \
		"$1" \
		"$2"

}

event_recovery() {

	event_send \
		recovery \
		"$1" \
		"$2"

}

event_info() {

	event_send \
		info \
		"$1" \
		"$2"

}
