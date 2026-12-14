import copy
import json
from pathlib import Path
import runpy
import tempfile
import unittest
from unittest.mock import patch, Mock

ROOT = Path(__file__).resolve().parents[1]
M = runpy.run_path(str(ROOT / 'bin/fumetaos-docker-update'))
G = M['update'].__globals__
OLD = 'sha256:' + '1' * 64
NEW = 'sha256:' + '2' * 64
DIGEST = 'sha256:' + '3' * 64


class AutoUpdateTests(unittest.TestCase):
    def test_alerts_only_suppresses_success_but_not_error(self):
        with patch.object(Path, 'is_file', return_value=True), patch.object(M['notify'].__globals__['subprocess'], 'run') as run:
            M['notify']('jellyfin', {'result': 'updated'})
            run.assert_not_called()
            run.return_value.returncode = 0
            M['notify']('jellyfin', {'result': 'failed', 'detail': 'restaurada'})
            run.assert_called_once()

    def test_signature_includes_routes_permissions_and_ports(self):
        c = dict(HostConfig={'PortBindings': {}, 'Devices': []}, Config={'User': '1000'},
                 Mounts=[dict(Source='/data', Destination='/files', RW=True, Type='bind')])
        other = copy.deepcopy(c); other['Mounts'][0]['RW'] = False
        self.assertNotEqual(M['signature'](c), M['signature'](other))
        other = copy.deepcopy(c); other['HostConfig']['PortBindings']['80/tcp'] = []
        self.assertNotEqual(M['signature'](c), M['signature'](other))

    def test_changed_fields_report_names_without_values(self):
        before={'host':{'Memory':100,'NetworkMode':'private-name'},'user':'old-user','mounts':[]}
        after={'host':{'Memory':200,'NetworkMode':'secret-network'},'user':'other-user','mounts':[]}
        fields=M['signature_changes'](before,after)
        self.assertEqual(fields,['host.Memory','host.NetworkMode','user'])
        self.assertNotIn('secret-network',str(fields))

    def test_reviewed_retry_requires_one_app(self):
        for only in (None,[],['one','two']):
            with self.assertRaises(ValueError):M['validate_retry'](only)
        M['validate_retry'](['maquinas-virtuales'])

    def test_failed_candidate_is_kept_blocked_by_default(self):
        with tempfile.TemporaryDirectory() as name:
            folder=Path(name);prior=folder/'app'/'attempt';prior.mkdir(parents=True)
            (prior/'manifest.json').write_text(json.dumps({'candidate':NEW,'result':'rollback'}))
            with patch.dict(G,BACKUPS=folder):
                self.assertTrue(M['failed_candidate']('app',NEW))
                self.assertFalse(M['failed_candidate']('app',OLD))

    def test_filezilla_preferences_must_not_change(self):
        before = {'settings': {'sound': 'disabled', 'path': '/Archivos/Datos'}, 'sites': 'hash'}
        self.assertTrue(M['same_settings'](before, dict(before, extra='new default')))
        changed = copy.deepcopy(before); changed['settings']['sound'] = 'enabled'
        self.assertFalse(M['same_settings'](before, changed))
        self.assertFalse(M['same_settings'](before, {'sites': 'different'}))

    def test_no_new_builds_or_implicit_latest_in_rollback(self):
        source = (ROOT / 'bin/fumetaos-docker-update').read_text()
        self.assertNotIn("['docker', 'build'", source)
        self.assertIn("['image'] = old['Image']", source)
        self.assertIn("AppID=project", source)

    def test_switch_to_official_removes_only_our_old_security_labels(self):
        service={'image':'local','labels':{'io.fumetaos.security.base-image':'old','io.fumetaos.security.overlay':'date','casaos':'keep'}}
        M['official_service'](service,'official@digest')
        self.assertEqual(service['image'],'official@digest')
        self.assertEqual(service['labels'],{'casaos':'keep'})

    def test_jellyfin_candidate_checks_vaapi_before_touching_current_container(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)
            (path/'encoding.xml').write_text('<EncodingOptions><HardwareAccelerationType>vaapi</HardwareAccelerationType><VaapiDevice>/dev/dri/renderD128</VaapiDevice></EncodingOptions>')
            with patch.dict(G, run=Mock(return_value='')):
                M['graphics_probe']({'name':'jellyfin'},NEW,[path])
                args=G['run'].call_args.args[0]
                self.assertIn('--device',args);self.assertIn('h264_vaapi',args)
                self.assertNotIn('jellyfin',args)

    def test_unknown_image_policy_rejected(self):
        with patch.dict(G, trusted=Mock(), CONFIG=Mock()):
            G['CONFIG'].read_text.return_value = json.dumps({'keep_backups': 2, 'apps': [{'name': 'evil', 'image': 'unknown/evil:latest'}]})
            with self.assertRaises(ValueError):
                M['policy']()

    def test_minimum_security_version_blocks_official_candidate(self):
        with patch.dict(G, run=Mock(return_value='old')), patch.object(G['subprocess'], 'run', return_value=Mock(returncode=1)):
            with self.assertRaises(ValueError):
                M['minimum_packages']({'minimum_packages': {'libc6': '2.43-fixed'}}, NEW)

    def test_telegram_only_for_real_outcomes(self):
        with patch.object(G['subprocess'], 'run', return_value=Mock(returncode=0)) as run:
            M['notify']('app', {'result': 'current'});run.assert_not_called()
            M['notify']('filezilla', {'result': 'updated', 'old_version': 'one', 'new_version': 'two'})
            message = run.call_args.kwargs['input']
            self.assertIn('satisfactoriamente', message);self.assertIn('Silencio', message)
            M['notify']('app', {'result': 'failed', 'detail': 'rollback_failed'})
            self.assertIn('rollback_failed', run.call_args.kwargs['input'])

    def test_telegram_delivery_failure_is_visible(self):
        with patch.object(G['subprocess'], 'run', return_value=Mock(returncode=1)):
            with self.assertRaises(RuntimeError):
                M['notify']('app', {'result': 'failed', 'detail': 'rollback'})

    def transaction(self, unhealthy=False, with_data=False):
        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder)
            compose = base/'compose.yml'; compose.write_text('services:\n  app:\n    image: latest\n')
            old = {'Id':'container1', 'Image':OLD, 'State':{'Running':True}, 'HostConfig':{},
                   'Config':{'User':'', 'Env':[]}, 'Mounts':[]}
            new = copy.deepcopy(old);new['Image']=NEW
            image = {'Id': NEW, 'RepoDigests':['alpine@'+DIGEST], 'Config':{'Labels':{'org.opencontainers.image.version':'new'}}}
            commands=[]
            private=base/'private';private.mkdir();(private/'setting').write_text('original setting')
            real_run=G['subprocess'].run
            creations=[0]
            def run(args, **kw):
                commands.append(args)
                if args[0]=='tar':
                    result=real_run(args,capture_output=True,text=True,check=True)
                    return result.stdout.strip()
                if args[:2]==['compose','up']:
                    creations[0]+=1
                    if with_data and creations[0]==1:
                        (private/'setting').write_text('changed by new image')
                if args[-2:] == ['--format','json']:
                    return '{"services":{"app":{"environment":{}}}}'
                return ''
            def inspect(name, image=False):
                if name == 'alpine:3.24':return globals_image
                if image:return {'Id':OLD,'Config':{'Labels':{'org.opencontainers.image.version':'old'}}}
                return old
            globals_image=image
            health = Mock(side_effect=[RuntimeError('test failure'), old] if unhealthy else [new])
            with patch.dict(G, inspect=inspect, context=Mock(return_value=(compose,compose.read_text(),{'services':{'app':{'image':'latest'}}},['compose'],{})),
                            private_paths=Mock(return_value=[private] if with_data else []), run=run, minimum_packages=Mock(), health=health,
                            BACKUPS=base/'backups', PROTECTED=base/'protected'), patch.object(G['subprocess'], 'run', return_value=Mock(returncode=0)):
                if unhealthy:
                    with self.assertRaisesRegex(RuntimeError,'rollback'):
                        M['update']({'name':'test-app','image':'alpine:3.24'},2)
                    import yaml
                    self.assertEqual(yaml.safe_load(compose.read_text())['services']['app']['image'], OLD)
                    if with_data:
                        self.assertEqual((private/'setting').read_text(),'original setting')
                        self.assertTrue(list(base.glob('private.failed-update-*')))
                else:
                    result=M['update']({'name':'test-app','image':'alpine:3.24'},2)
                    self.assertEqual(result['result'],'updated')
                    self.assertIn(DIGEST,compose.read_text())
                self.assertIn(OLD,(base/'protected').read_text())

    def test_successful_update_keeps_configuration_and_protects_old_image(self):
        self.transaction()

    def test_health_failure_recovers_exact_old_image(self):
        self.transaction(unhealthy=True)

    def test_health_failure_restores_private_settings_and_keeps_failed_data(self):
        self.transaction(unhealthy=True,with_data=True)

    def test_shared_media_is_not_in_per_app_backup(self):
        c={'Mounts':[{'Source':'/mnt/datos','Type':'bind','RW':True},{'Source':'/mnt/data-wd','Type':'bind','RW':True}]}
        self.assertEqual(M['private_paths'](c),[])

    def test_security_gate_does_not_change_compose_or_stop_app(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'compose.yml';path.write_text('original')
            old={'Id':'current','Image':OLD,'State':{'Running':True},'HostConfig':{},'Config':{'User':''},'Mounts':[]}
            candidate={'Id':NEW,'RepoDigests':['alpine@'+DIGEST]}
            def inspect(name,image=False):
                return candidate if name=='alpine:3.24' else {'Id':OLD,'Config':{}} if image else old
            run=Mock(return_value='')
            with patch.dict(G, inspect=inspect, context=Mock(return_value=(path,'original',{},[],{})),
                            private_paths=Mock(return_value=[]), run=run,
                            minimum_packages=Mock(side_effect=ValueError('corrección pendiente'))):
                result=M['update']({'name':'test-app','image':'alpine:3.24'},2)
                self.assertEqual(result['result'],'pending_security')
                self.assertEqual(path.read_text(),'original')
                self.assertEqual(run.call_args_list[0].args[0],['docker','pull','alpine:3.24'])
                self.assertEqual(run.call_count,1)

    def test_stopped_container_not_started_or_pulled(self):
        with patch.dict(G, inspect=Mock(return_value={'State':{'Running':False}}), run=Mock()):
            self.assertEqual(M['update']({'name':'stopped'},2)['result'],'stopped')
            G['run'].assert_not_called()


if __name__ == '__main__':
    unittest.main()
