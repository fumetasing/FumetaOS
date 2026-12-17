#!/usr/bin/python3
"""Send the existing complete checks once, summarising only verified success."""
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile

HOME = Path(__file__).resolve().parents[1]
OK = '🟢 Server Status'
PERFECT = '🟢 Estado general: PERFECTO'
ATTENTION = ('🟡', '🔴', '⚠', '❓', '🚨')


def run(command, timeout=600):
    try:
        process = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                   text=True, start_new_session=True)
    except OSError as error:
        return 20, '', str(error)
    try:
        stdout, stderr = process.communicate(timeout=timeout)
        return process.returncode, stdout, stderr
    except subprocess.TimeoutExpired:
        os.killpg(process.pid, signal.SIGTERM)
        try:
            stdout, stderr = process.communicate(timeout=5)
        except subprocess.TimeoutExpired:
            os.killpg(process.pid, signal.SIGKILL)
            stdout, stderr = process.communicate()
        return 20, stdout, stderr + '\nTiempo de comprobación agotado'


def chunks(text, limit=4096):
    # Telegram counts UTF-16 code units; keep whole lines where possible.
    current = ''
    size = 0
    for line in text.splitlines(keepends=True):
        line_size = len(line.encode('utf-16-le')) // 2
        if current and size + line_size > limit:
            yield current.rstrip('\n')
            current, size = '', 0
        for char in line:
            width = len(char.encode('utf-16-le')) // 2
            if size + width > limit:
                yield current
                current, size = '', 0
            current += char
            size += width
    if current.strip():
        yield current.rstrip('\n')


def prepare(base=HOME, runner=run, full=False):
    code, report, diagnostics = runner([str(base / 'bin/fumetaos-health')])
    healthy = code == 0 and PERFECT in report and not diagnostics.strip()
    if not report.strip():
        report = '🔴 No se pudo obtener el informe completo de FumetaOS\n'
        healthy = False
    if any(mark in report for mark in ATTENTION) or 'USB WD: desconectado' in report:
        healthy = False
    if diagnostics.strip():
        report += '\n⚠️ Diagnóstico de las comprobaciones\n' + diagnostics.strip() + '\n'
    if code != 0:
        report += f'\nResultado de las comprobaciones: código {code}\n'
    nightly_code, nightly, nightly_errors = runner(
        ['bash', str(base / 'modules/monitor/nightly.sh')], timeout=30)
    if nightly_code != 0 or nightly_errors.strip() or not nightly.startswith('✅ Cadena nocturna completada'):
        healthy = False
        report += '\n🌙 Cadena nocturna\n' + nightly + nightly_errors
    failed_code, failed, failed_errors = runner(
        ['systemctl', '--failed', '--no-legend', '--plain', '--no-pager'], timeout=30)
    if failed_code != 0 or failed.strip() or failed_errors.strip():
        healthy = False
        report += '\n⚠️ Unidades del sistema\n' + failed + failed_errors
        if failed_code != 0:
            report += '\nNo se pudo completar la consulta de unidades fallidas\n'
    if healthy and not full:
        return OK, 0
    # Extra checks must never leave a misleading PERFECTO footer in a full report.
    if not healthy:
        report = report.replace(PERFECT, '🟡 Estado general: requiere revisión')
    format_code, formatted, format_errors = runner_with_input(
        [str(base / 'bin/fumetaos-report-format')], report)
    if format_code != 0 or not formatted.strip():
        formatted = '⚠️ FumetaOS: comprobaciones incompletas\n' + report
        if format_errors.strip():
            formatted += '\n' + format_errors
    return formatted, 0 if healthy and format_code == 0 else 10


def runner_with_input(command, content):
    try:
        result = subprocess.run(command, input=content, capture_output=True, text=True, timeout=30)
        return result.returncode, result.stdout, result.stderr
    except (OSError, subprocess.TimeoutExpired) as error:
        return 20, '', str(error)


def main(base=HOME, runner=run, sender=None, full=False):
    message, status = prepare(base, runner, full=full)
    for part in chunks(message):
        send_error = ''
        if sender is not None:
            sent = sender(part)
        else:
            # A regular stdin file avoids cross-user pipe reopening issues.
            with tempfile.TemporaryFile(mode='w+', encoding='utf-8') as stream:
                stream.write(part + '\n')
                stream.seek(0)
                result = subprocess.run([str(base / 'bin/telegram-notify')], stdin=stream,
                                        capture_output=True, text=True, timeout=45)
                sent = result.returncode
                send_error = result.stderr
        if sent != 0:
            print('No se pudo enviar el informe a Telegram', file=sys.stderr)
            if send_error.strip():
                print(send_error.strip()[:2000], file=sys.stderr)
            return 20
    return status


if __name__ == '__main__':
    try:
        if sys.argv[1:] not in ([], ['--scheduled']):
            raise ValueError('Uso: daily-report.py [--scheduled]')
        sys.exit(main(full=sys.argv[1:] != ['--scheduled']))
    except Exception:
        print('No se pudo completar el envío diario; no se confirma Todo OK', file=sys.stderr)
        sys.exit(20)
