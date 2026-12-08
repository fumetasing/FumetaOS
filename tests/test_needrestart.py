from pathlib import Path
import shutil
import subprocess
import unittest

CONFIG = Path(__file__).resolve().parents[1] / 'config/needrestart/99-fumetaos-nightly.conf'


@unittest.skipUnless(shutil.which('perl'), 'Perl no está disponible')
class NeedrestartPolicyTest(unittest.TestCase):
    def test_coordinator_is_excluded_without_changing_other_services(self):
        code = r'''
our %nrconf = (override_rc => {qr(^ssh\.service$) => 1});
do $ARGV[0];
die $@ if $@;
for my $unit ('fumetaos-nightly.service', 'fumetaos-system-upgrade.service') {
    my @matches = grep {$unit =~ $_} keys %{$nrconf{override_rc}};
    die "No se excluye $unit" unless @matches;
    die "Se permite reiniciar $unit" if grep {$nrconf{override_rc}->{$_} != 0} @matches;
}
for my $unit ('smbd.service', 'fumetaos-watch.service', 'other-fumetaos-nightly.service') {
    die "Se excluye indebidamente $unit" if grep {$unit =~ $_} keys %{$nrconf{override_rc}};
}
my @ssh = grep {'ssh.service' =~ $_} keys %{$nrconf{override_rc}};
die 'Cambió la política SSH' unless @ssh == 1 && $nrconf{override_rc}->{$ssh[0]} == 1;
'''
        subprocess.run(['perl', '-e', code, str(CONFIG)], check=True)
