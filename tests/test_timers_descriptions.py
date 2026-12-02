from pathlib import Path
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[1]


class TimerDescriptionTests(unittest.TestCase):
    def test_every_timer_has_a_description(self):
        script = (
            '. "$1/core/services.conf"\n'
            'eval "$(sed -n \'/^declare -A descripciones=(/,/^)/p\' '
            '"$1/modules/monitor/timers.sh")"\n'
            'for timer in $FUMETAOS_TIMERS; do\n'
            '  [ -n "${descripciones[$timer]:-}" ] || echo "$timer"\n'
            'done\n'
        )
        result = subprocess.run(
            ["bash", "-c", script, "_", str(ROOT)],
            capture_output=True,
            text=True,
            check=True,
        )
        self.assertEqual(result.stdout.strip(), "", "timers sin descripción")


if __name__ == "__main__":
    unittest.main()
