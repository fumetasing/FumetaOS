#!/bin/bash
python3 -B - <<'PY'
import json
from pathlib import Path
import sys
if not Path('/etc/fumetaos/docker-auto-update.json').exists():
    print('ℹ️ Aplicaciones Docker: actualizaciones manuales')
    sys.exit(0)
p=Path('/var/lib/fumetaos/docker-update-status.json')
if not p.exists():
    sys.exit(0)
try:
    data=json.loads(p.read_text())
    pending=[name for name,r in data['apps'].items() if r['result']=='pending_security']
    failed=[name for name,r in data['apps'].items() if r['result'] in ('failed','blocked') or r.get('telegram_error')]
    if failed:
        print('🔴 Actualización automática Docker: revisar '+', '.join(failed))
        sys.exit(20)
    if pending:
        print('🟡 Imagen oficial pendiente de correcciones de seguridad: '+', '.join(pending))
        sys.exit(10)
except (ValueError,KeyError,OSError):
    print('🔴 No se pudo leer el resultado de actualizaciones Docker')
    sys.exit(20)
PY
