"""Tests for macos/install_quick_action.py. The bundle goes to a temp folder and every
`defaults`/`pbs` call is recorded instead of run, so the real Services setup is never touched."""
import importlib.util
import os
import plistlib
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

from helpers import REPO

SCRIPT = os.path.join(REPO, 'macos', 'install_quick_action.py')
KEY = '(null) - Read Selection Aloud - runWorkflowAsService'
OTHER = '(null) - Some Other Service - runWorkflowAsService'


def load():
    spec = importlib.util.spec_from_file_location('install_quick_action', SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class QuickActionTests(unittest.TestCase):
    def setUp(self):
        self.qa = load()
        self.tmp = tempfile.mkdtemp(prefix='read-aloud-qa-')
        self.qa.BUNDLE = os.path.join(self.tmp, 'Read Selection Aloud.workflow')
        self.calls = []
        # An in-memory stand-in for the `pbs` defaults domain, with another service's entry in it.
        self.domain = {'NSServicesStatus': {OTHER: {'key_equivalent': '@$k', 'enabled_services_menu': True}},
                       'SomethingElse': 1}

        def fake_run(cmd, **kw):
            cmd = list(cmd)
            self.calls.append(cmd)
            out = b''
            if cmd[:4] == ['defaults', 'export', 'pbs', '-']:
                out = plistlib.dumps(self.domain)
            elif cmd[:4] == ['defaults', 'import', 'pbs', '-']:
                self.domain = plistlib.loads(kw['input'])
            elif cmd[:2] == ['defaults', 'write'] or cmd[:2] == ['defaults', 'delete']:
                raise AssertionError(f'unexpected {cmd}')
            return subprocess.CompletedProcess(cmd, 0, out, b'')

        self.patches = [mock.patch.object(self.qa.subprocess, 'run', side_effect=fake_run)]
        for p in self.patches:
            p.start()

    def tearDown(self):
        for p in self.patches:
            p.stop()
        shutil.rmtree(self.tmp, ignore_errors=True)

    def status(self):
        return self.domain.get('NSServicesStatus', {})

    def ours(self):
        return self.status().get(KEY)

    def run_main(self, *args):
        with mock.patch.object(sys, 'argv', ['install_quick_action.py', *args]), \
                mock.patch('builtins.print') as pr:
            self.qa.main()
        return ' '.join(str(a) for c in pr.call_args_list for a in c.args)

    def read_plist(self, name):
        with open(os.path.join(self.qa.BUNDLE, 'Contents', name), 'rb') as f:
            return plistlib.load(f)

    def test_install_writes_a_valid_text_service(self):
        self.run_main()
        info = self.read_plist('Info.plist')['NSServices'][0]
        self.assertEqual(info['NSMenuItem']['default'], 'Read Selection Aloud')
        self.assertEqual(info['NSMessage'], 'runWorkflowAsService')
        self.assertIn('public.utf8-plain-text', info['NSSendTypes'])

        doc = self.read_plist('document.wflow')
        meta = doc['workflowMetaData']
        self.assertEqual(meta['workflowTypeIdentifier'], 'com.apple.Automator.servicesMenu')
        self.assertEqual(meta['serviceInputTypeIdentifier'], 'com.apple.Automator.text')
        action = doc['actions'][0]['action']
        params = action['ActionParameters']
        self.assertEqual(params['COMMAND_STRING'], '"$HOME/.claude/skills/read-aloud/read-clipboard.sh" --stdin')
        self.assertEqual(params['inputMethod'], 0, 'the selection must go to stdin')
        self.assertEqual(params['shell'], '/bin/zsh')

    def test_run_shell_script_argument_table_is_present(self):
        # Without this table the action silently did nothing (the bug found while building it).
        self.run_main()
        args = self.read_plist('document.wflow')['actions'][0]['action']['arguments']
        self.assertEqual({a['name'] for a in args.values()},
                         {'inputMethod', 'CheckedForUserDefaultShell', 'source', 'COMMAND_STRING', 'shell'})

    def test_action_uuids_are_distinct(self):
        self.run_main()
        a = self.read_plist('document.wflow')['actions'][0]['action']
        self.assertEqual(len({a['UUID'], a['InputUUID'], a['OutputUUID']}), 3)

    def test_default_shortcut_is_control_shift_r(self):
        self.run_main()
        self.assertEqual(self.ours()['key_equivalent'], '^$r')
        self.assertTrue(self.ours()['enabled_context_menu'])
        self.assertTrue(self.ours()['enabled_services_menu'])

    def test_other_services_and_settings_are_kept(self):
        self.run_main()
        self.assertEqual(self.status()[OTHER], {'key_equivalent': '@$k', 'enabled_services_menu': True})
        self.assertEqual(self.domain['SomethingElse'], 1)

    def test_custom_shortcut(self):
        self.run_main('--shortcut', '^~r')
        self.assertEqual(self.ours()['key_equivalent'], '^~r')

    def test_reinstall_keeps_the_users_shortcut(self):
        self.run_main('--shortcut', '@~r')
        self.run_main()
        self.assertEqual(self.ours()['key_equivalent'], '@~r')
        self.assertTrue(os.path.isfile(os.path.join(self.qa.BUNDLE, 'Contents', 'Info.plist')))

    def test_warns_when_another_service_has_the_shortcut(self):
        out = self.run_main('--shortcut', '@$k')
        self.assertIn('Some Other Service', out)
        self.assertIn('already uses this shortcut', out)
        self.assertNotIn('already uses', self.run_main('--shortcut', '^$r'))

    def test_install_refreshes_services(self):
        self.run_main()
        pbs = [c for c in self.calls if c[0].endswith('/pbs')]
        self.assertEqual([c[1] for c in pbs], ['-flush', '-update'])

    def test_remove_deletes_bundle_and_only_our_shortcut(self):
        self.run_main()
        self.run_main('--remove')
        self.assertFalse(os.path.exists(self.qa.BUNDLE))
        self.assertNotIn(KEY, self.status())
        self.assertIn(OTHER, self.status())
        self.assertEqual(self.domain['SomethingElse'], 1)

    def test_remove_when_not_installed_is_fine(self):
        self.calls.clear()
        self.run_main('--remove')
        self.assertFalse(os.path.exists(self.qa.BUNDLE))
        self.assertNotIn(['defaults', 'import', 'pbs', '-'], self.calls, 'nothing to change, so no rewrite')

    def test_remove_fails_loudly_if_the_shortcut_survives(self):
        self.run_main()
        real = self.qa.write_status
        with mock.patch.object(self.qa, 'write_status', lambda status: None):
            with self.assertRaises(SystemExit):
                self.run_main('--remove')
        self.assertIs(self.qa.write_status, real)

    @unittest.skipUnless(shutil.which('plutil'), 'plutil is macOS only')
    def test_plists_pass_plutil_lint(self):
        self.run_main()
        for name in ('Info.plist', 'document.wflow'):
            with self.subTest(name=name):
                r = subprocess.run(['plutil', '-lint', os.path.join(self.qa.BUNDLE, 'Contents', name)],
                                   capture_output=True, text=True)
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)


class InstallerTests(unittest.TestCase):
    def test_install_sh_adds_the_quick_action(self):
        with open(os.path.join(REPO, 'install.sh')) as f:
            self.assertIn('macos/install_quick_action.py', f.read())

    def test_readme_documents_removal(self):
        with open(os.path.join(REPO, 'README.md')) as f:
            self.assertIn('install_quick_action.py --remove', f.read())


if __name__ == '__main__':
    unittest.main()
