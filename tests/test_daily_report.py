import contextlib
import importlib.util
import io
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('daily_report', ROOT / 'core/daily-report.py')
M = importlib.util.module_from_spec(spec)
spec.loader.exec_module(M)


class DailyReportTests(unittest.TestCase):
    def run_report(self, health=(0, '🟢 Estado general: PERFECTO\n', ''),
                   nightly=(0, '✅ Cadena nocturna completada\n', ''), units=(0, '', ''), send_status=0, full=False):
        calls, messages = [], []
        def runner(args, **kw):
            calls.append(args)
            if args[0].endswith('fumetaos-health'):
                return health
            if args[0] == 'bash':
                return nightly
            return units
        def sender(message):
            messages.append(message)
            return send_status
        with contextlib.redirect_stderr(io.StringIO()):
            status = M.main(ROOT, runner, sender, full=full)
        self.assertEqual(sum(c[0].endswith('fumetaos-health') for c in calls), 1)
        return status, '\n'.join(messages), messages

    def test_only_exact_ok_after_all_checks_succeed(self):
        self.assertEqual(self.run_report()[:2], (0, '🟢 Server Status'))

    def test_manual_report_keeps_full_details_even_when_healthy(self):
        with patch.object(M, 'runner_with_input', side_effect=lambda command, text: (0, text, '')):
            status, text, messages = self.run_report(full=True)
        self.assertEqual(status, 0)
        self.assertIn(M.PERFECT, text)
        self.assertNotIn('🌙 Cadena nocturna', text)
        self.assertNotEqual(text, M.OK)

    def test_warning_update_or_error_keeps_full_report(self):
        for code in (10, 20, 127):
            with self.subTest(code=code):
                status, text, _ = self.run_report(health=(code, '📦 Aplicaciones\nDetalle importante\n', ''))
                self.assertEqual(status, 10)
                self.assertIn('Detalle importante', text)
                self.assertNotEqual(text, M.OK)

    def test_diagnostics_even_with_zero_exit_prevent_ok(self):
        _, text, _ = self.run_report(health=(0, M.PERFECT, 'consulta incompleta'))
        self.assertIn('consulta incompleta', text)
        self.assertNotIn(M.PERFECT, text)

    def test_missing_or_unexpected_health_output_prevents_ok(self):
        for output in ('', 'comprobación parcial'):
            self.assertNotEqual(self.run_report(health=(0, output, ''))[1], M.OK)

    def test_visible_warning_or_missing_usb_prevents_ok(self):
        for output in ('⚠️ SMART no disponible', '❓ consulta remota', '🚨 Disco', 'ℹ️ USB WD: desconectado'):
            self.assertNotEqual(self.run_report(health=(0, output + '\n' + M.PERFECT, ''))[1], M.OK)

    def test_nightly_missing_running_stale_failed_or_unreadable_prevents_ok(self):
        for result in [(0, 'ℹ️ pendiente', ''), (10, '🟡 en curso', ''),
                       (20, '🔴 atrasada', ''), (20, '🔴 fallida', ''),
                       (0, '✅ Cadena nocturna completada', 'No se pudo leer')]:
            self.assertNotEqual(self.run_report(nightly=result)[1], M.OK)

    def test_failed_or_unqueryable_units_prevent_ok(self):
        for result in [(0, 'backup.service loaded failed failed Copia', ''), (1, '', 'bus inaccesible')]:
            status, text, _ = self.run_report(units=result)
            self.assertEqual(status, 10)
            self.assertIn('Unidades del sistema', text)

    def test_formatter_failure_preserves_diagnostics_and_report(self):
        with patch.object(M, 'runner_with_input', return_value=(1, '', 'falló formato')):
            _, text, _ = self.run_report(health=(20, 'informe original', ''))
        self.assertIn('informe original', text)
        self.assertIn('falló formato', text)

    def test_telegram_failure_is_not_reported_as_success(self):
        self.assertEqual(self.run_report(send_status=1)[0], 20)

    def test_complete_report_between_3500_and_4096_is_one_message(self):
        report = '📦 Detalle del servidor\n' * 150 + '🟢 CasaOS al día\n🟢 Estado general: PERFECTO'
        self.assertGreater(len(report.encode('utf-16-le')) // 2, 3500)
        self.assertLessEqual(len(report.encode('utf-16-le')) // 2, 4096)
        self.assertEqual(list(M.chunks(report)), [report])

    def test_long_report_keeps_everything_within_telegram_limit(self):
        report = ('🚨 detalle de prueba 🌙' * 450) + '\nfinal de diagnóstico'
        status, _, messages = self.run_report(health=(20, report, ''))
        self.assertEqual(status, 10)
        self.assertGreater(len(messages), 1)
        self.assertTrue(all(len(p.encode('utf-16-le')) // 2 <= 4096 for p in messages))
        self.assertIn('final de diagnóstico', messages[-1])
        self.assertEqual(''.join(messages).count('detalle de prueba'), 450)

    def test_missing_check_command_is_failure(self):
        self.assertEqual(M.run(['/no/existe/fumetaos'])[0], 20)

    def test_hung_check_has_bounded_execution(self):
        code, _, error = M.run(['bash', '-c', 'sleep 10 & wait'], timeout=0.1)
        self.assertEqual(code, 20)
        self.assertIn('Tiempo', error)

    def test_smart_error_bits_cannot_be_hidden_by_passed(self):
        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder)
            common = base / 'common.sh'
            common.write_text('SSD_DEVICE=ssd\nHDD_DEVICE=hdd\ndisk_name() { echo "$1"; }\n'
                              'smartctl_cmd() { echo PASSED; return 64; }\n')
            script = base / 'smart.sh'
            script.write_text((ROOT / 'modules/monitor/smart.sh').read_text().replace(
                '/opt/fumetaos/core/common.sh', str(common)))
            p = subprocess.run(['bash', str(script)], capture_output=True, text=True,
                               env={'PATH': '/usr/bin:/bin', 'FUMETAOS_REPORT_WAKE_SMART': '1'})
            self.assertEqual(p.returncode, 10)
            self.assertIn('código 64', p.stdout)
            self.assertNotIn('✅', p.stdout)


if __name__ == '__main__':
    unittest.main()
