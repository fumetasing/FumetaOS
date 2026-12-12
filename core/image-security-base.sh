#!/bin/bash

# Una imagen local corregida conserva la referencia de su base oficial.
# Esta referencia sirve para buscar nuevas bases, no certifica ausencia de CVE.
fumetaos_image_security_base() {
	local image="$1" repository="$2" base overlay
	base=$(docker image inspect --format '{{index .Config.Labels "io.fumetaos.security.base-image"}}' "$image" 2>/dev/null) || base=""
	overlay=$(docker image inspect --format '{{index .Config.Labels "io.fumetaos.security.overlay"}}' "$image" 2>/dev/null) || overlay=""
	if [[ "$overlay" =~ ^[0-9]{8}$ ]] &&
		[[ "$base" == "$repository"@sha256:* ]] &&
		[[ "${base##*@}" =~ ^sha256:[0-9a-f]{64}$ ]]; then
		printf '%s\n' "$base"
	else
		printf '%s\n' "$image"
	fi
}
