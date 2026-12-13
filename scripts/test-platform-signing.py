"""Offline native-signing contracts; real certificates/Apple services are CI checks."""
from pathlib import Path
import base64,json,os,subprocess,tempfile,unittest,zipfile
from unittest.mock import patch
import platform_signing as signing

class PlatformSigningTests(unittest.TestCase):
    def test_signed_modes_require_secrets_without_unsigned_fallback(self):
        with patch.dict(os.environ,{},clear=True),patch.object(signing,'private_run') as run:
            with self.assertRaisesRegex(RuntimeError,'WINDOWS_CERTIFICATE_BASE64'):signing.sign_windows(Path('in.zip'),Path('out.zip'))
            with self.assertRaisesRegex(RuntimeError,'MACOS_CERTIFICATE_BASE64'):signing.sign_macos(Path('in.zip'),Path('out.zip'),'signed')
            run.assert_not_called()

    def test_windows_signs_and_verifies_binaries_before_repacking(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);source=root/'in.zip';destination=root/'out.zip'
            with zipfile.ZipFile(source,'w') as archive:
                archive.writestr('app/Test.exe',b'executable');archive.writestr('app/a.dll',b'library');archive.writestr('app/patch.pd',b'patch')
            env=dict(WINDOWS_CERTIFICATE_BASE64=base64.b64encode(b'private certificate').decode(),WINDOWS_CERTIFICATE_PASSWORD='private password')
            calls=[]
            def fake(*args):
                calls.append(args)
                if args[1]=='sign':
                    binary=Path(args[-1]);binary.write_bytes(binary.read_bytes()+b'-signed')
                return ''
            with patch.dict(os.environ,env,clear=True),patch.object(signing,'signtool',return_value=Path('signtool.exe')),patch.object(signing,'private_run',side_effect=fake):
                record=signing.sign_windows(source,destination)
            self.assertTrue(record['verified']);self.assertEqual(record['binaries'],2)
            self.assertEqual([c[1] for c in calls],['sign','verify','sign','verify'])
            self.assertIn('/tr',calls[0]);self.assertIn('/pa',calls[1]);self.assertIn('/tw',calls[1])
            with zipfile.ZipFile(destination) as archive:
                self.assertEqual(archive.read('app/Test.exe'),b'executable-signed')
                self.assertEqual(archive.read('app/patch.pd'),b'patch')
                self.assertFalse(any(n.endswith('.pfx') for n in archive.namelist()))

    def mac_environment(self):
        return dict(MACOS_CERTIFICATE_BASE64=base64.b64encode(b'private certificate').decode(),
                    MACOS_CERTIFICATE_PASSWORD='private password',MACOS_SIGNING_IDENTITY='Developer ID Application: Test (1234567890)',
                    APPLE_ID='test@example.com',APPLE_TEAM_ID='1234567890',APPLE_APP_SPECIFIC_PASSWORD='private app password')

    def mac_fake(self,calls,status='Accepted'):
        def fake(*args):
            calls.append(args)
            if args[:3]==('ditto','-x','-k'):
                app=Path(args[-1])/'Test.app/Contents/MacOS';app.mkdir(parents=True)
                (app/'Test').write_bytes(b'\xcf\xfa\xed\xfe'+b'macho')
            elif args[:2]==('security','create-keychain'):Path(args[-1]).touch()
            elif args[:3]==('xcrun','notarytool','submit'):return json.dumps(dict(status=status,id='test-notarization'))
            elif args[:3]==('ditto','-c','-k'):Path(args[-1]).write_bytes(b'zip')
            return ''
        return fake

    def test_macos_notarization_verifies_staples_and_repackages_then_cleans_keychain(self):
        calls=[]
        with tempfile.TemporaryDirectory() as d,patch.dict(os.environ,self.mac_environment(),clear=True),patch.object(signing,'private_run',side_effect=self.mac_fake(calls)):
            record=signing.sign_macos(Path('source.zip'),Path(d)/'out.zip','notarized')
        self.assertTrue(record['notarized']);self.assertTrue(record['verified'])
        signed=[c for c in calls if c[0]=='codesign' and '--sign' in c]
        self.assertEqual(Path(signed[0][-1]).name,'Test');self.assertEqual(Path(signed[-1][-1]).name,'Test.app')
        self.assertTrue(all('--deep' not in c for c in signed))
        staple=next(i for i,c in enumerate(calls) if c[:3]==('xcrun','stapler','staple'))
        repack=max(i for i,c in enumerate(calls) if c[:3]==('ditto','-c','-k'))
        self.assertGreater(repack,staple)
        self.assertEqual(calls[-1][:2],('security','delete-keychain'))
        self.assertFalse(Path(calls[-1][-1]).exists())

    def test_rejected_notarization_fails_and_still_cleans_keychain(self):
        calls=[]
        with tempfile.TemporaryDirectory() as d,patch.dict(os.environ,self.mac_environment(),clear=True),patch.object(signing,'private_run',side_effect=self.mac_fake(calls,'Invalid')):
            output=Path(d)/'out.zip'
            with self.assertRaisesRegex(RuntimeError,'Accepted'):signing.sign_macos(Path('source.zip'),output,'notarized')
            self.assertFalse(output.exists())
        self.assertEqual(calls[-1][:2],('security','delete-keychain'))
        self.assertFalse(any(c[:3]==('xcrun','stapler','staple') for c in calls))

    def test_signed_only_macos_never_contacts_notary_service(self):
        calls=[]
        env=self.mac_environment()
        for key in signing.NOTARY_SECRETS:env.pop(key)
        with tempfile.TemporaryDirectory() as d,patch.dict(os.environ,env,clear=True),patch.object(signing,'private_run',side_effect=self.mac_fake(calls)):
            record=signing.sign_macos(Path('source.zip'),Path(d)/'out.zip','signed')
        self.assertFalse(record['notarized']);self.assertFalse(any(c[0]=='xcrun' for c in calls))

    def test_failed_tools_do_not_expose_passwords_or_command_lines(self):
        result=subprocess.CompletedProcess([],1,stdout='my-password',stderr='my-password')
        with patch.object(signing.subprocess,'run',return_value=result):
            with self.assertRaises(RuntimeError) as context:signing.private_run('security','import','-P','my-password')
        self.assertNotIn('my-password',str(context.exception));self.assertNotIn('import',str(context.exception))

if __name__=='__main__':unittest.main()
