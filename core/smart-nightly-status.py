#!/usr/bin/python3
"""Validate recent SMART test evidence for SSD, HDD and USB WD, without disk queries."""
import json
import subprocess
import time

SHORT = 'fumetaos-smart-short-test.service'
LONG = 'fumetaos-smart-test.service'
DRIVES = ('SSD Sistema', 'HDD Datos', 'USB WD')
MAX_AGE = 30 * 3600


def evaluate(records, now):
    status = {name: None for name in DRIVES}
    for record in sorted(records, key=lambda r: int(r.get('__REALTIME_TIMESTAMP', '0'))):
        timestamp = int(record.get('__REALTIME_TIMESTAMP', '0')) / 1_000_000
        if timestamp > now + 300 or now - timestamp > MAX_AGE:
            continue
        unit = record.get('UNIT') or record.get('_SYSTEMD_UNIT', '')
        if unit not in (SHORT, LONG):
            continue
        message = record.get('MESSAGE', '')
        if not isinstance(message, str):
            continue
        affected = DRIVES if unit == SHORT else DRIVES[:2]
        if message.startswith(('🔴', '🚨')) or 'Failed with result' in message or 'status=20/' in message or 'status=21/' in message:
            for name in affected:
                status[name] = (False, timestamp)
        elif message.startswith('✅ HDD, SSD y WD USB: pruebas SMART cortas terminadas sin errores; salud SMART correcta'):
            for name in DRIVES:
                status[name] = (True, timestamp)
        elif message.startswith('✅ HDD y SSD: pruebas SMART cortas terminadas sin errores; salud SMART correcta'):
            for name in DRIVES[:2]:
                status[name] = (True, timestamp)
        elif message == '✅ USB WD: prueba corta terminada sin errores; salud SMART correcta':
            status['USB WD'] = (True, timestamp)
        elif message == '✅ HDD Datos: prueba larga completada correctamente':
            status['HDD Datos'] = (True, timestamp)
        elif message == '✅ SSD Sistema: prueba larga terminada y SMART correcto':
            status['SSD Sistema'] = (True, timestamp)
        elif 'WD USB desconectado' in message:
            status['USB WD'] = (False, timestamp)
    problems = []
    for name, result in status.items():
        if result is None:
            problems.append(name + ': falta un resultado SMART correcto de las últimas 30 horas')
        elif not result[0]:
            problems.append(name + ': la última comprobación SMART registrada falló o no se completó')
    return (20, '\n'.join(problems)) if problems else (0, 'SSD, HDD y WD USB: resultados SMART nocturnos correctos y recientes')


def main():
    result = subprocess.run(['journalctl', '-q', '-u', SHORT, '-u', LONG, '--since', '31 hours ago',
                             '-o', 'json', '--no-pager'], capture_output=True, text=True, timeout=30)
    if result.returncode:
        print('No se pudieron leer los resultados SMART; no se puede confirmar su estado')
        return 20
    try:
        code, message = evaluate([json.loads(line) for line in result.stdout.splitlines() if line], time.time())
    except (ValueError, TypeError, KeyError):
        print('Registro SMART no válido; no se puede confirmar su estado')
        return 20
    print(message)
    return code


if __name__ == '__main__':
    raise SystemExit(main())
