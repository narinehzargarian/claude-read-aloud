"""Create the "Read Selection Aloud" macOS Quick Action and give it a keyboard shortcut.

Usage: install_quick_action.py [--shortcut '^$r'] [--remove]
Shortcut syntax (as macOS stores it): ^ = Control, $ = Shift, ~ = Option, @ = Command, then the key.
Default '^$r' is Control-Shift-R.

macOS hands the selected text straight to the Quick Action, so it needs no Cmd-C and no
Accessibility permission. It runs ~/.claude/skills/read-aloud/read-clipboard.sh --stdin.
"""
import argparse
import os
import plistlib
import shutil
import subprocess
import uuid

NAME = 'Read Selection Aloud'
BUNDLE = os.path.expanduser(f'~/Library/Services/{NAME}.workflow')
SCRIPT = '"$HOME/.claude/skills/read-aloud/read-clipboard.sh" --stdin'
STATUS_KEY = f'(null) - {NAME} - runWorkflowAsService'


def info_plist():
    return {
        'NSServices': [{
            'NSMenuItem': {'default': NAME},
            'NSMessage': 'runWorkflowAsService',
            'NSIconName': 'NSActionTemplate',
            'NSSendTypes': ['public.utf8-plain-text'],
        }],
    }


def document():
    u = lambda: str(uuid.uuid4()).upper()
    params = {
        'COMMAND_STRING': SCRIPT,
        'CheckedForUserDefaultShell': True,
        'inputMethod': 0,          # pass input to stdin
        'shell': '/bin/zsh',
        'source': '',
    }
    action = {
        'AMAccepts': {'Container': 'List', 'Optional': True, 'Types': ['com.apple.cocoa.string']},
        'AMActionVersion': '2.0.3',
        'AMApplication': ['Automator'],
        'AMParameterProperties': {k: {} for k in params},
        'AMProvides': {'Container': 'List', 'Types': ['com.apple.cocoa.string']},
        'ActionBundlePath': '/System/Library/Automator/Run Shell Script.action',
        'ActionName': 'Run Shell Script',
        'ActionParameters': params,
        'BundleIdentifier': 'com.apple.RunShellScript',
        'CFBundleVersion': '2.0.3',
        'CanShowSelectedItemsWhenRun': False,
        'CanShowWhenRun': True,
        'Category': ['AMCategoryUtilities'],
        'Class Name': 'RunShellScriptAction',
        'InputUUID': u(),
        'Keywords': ['Shell', 'Script', 'Command', 'Run', 'Unix'],
        'OutputUUID': u(),
        'UUID': u(),
        'UnlocalizedApplications': ['Automator'],
        # Run Shell Script needs its argument table; without it the action silently does nothing.
        'arguments': {
            '0': {'default value': 0, 'name': 'inputMethod', 'required': '0', 'type': '0', 'uuid': '0'},
            '1': {'default value': False, 'name': 'CheckedForUserDefaultShell', 'required': '0', 'type': '0',
                  'uuid': '1'},
            '2': {'default value': '', 'name': 'source', 'required': '0', 'type': '0', 'uuid': '2'},
            '3': {'default value': '', 'name': 'COMMAND_STRING', 'required': '0', 'type': '0', 'uuid': '3'},
            '4': {'default value': '/bin/sh', 'name': 'shell', 'required': '0', 'type': '0', 'uuid': '4'},
        },
        'conversionLabel': 0,
        'isViewVisible': 1,
        'location': '309.000000:253.000000',
        'nibPath': '/System/Library/Automator/Run Shell Script.action/Contents/Resources/Base.lproj/main.nib',
    }
    return {
        'AMApplicationBuild': '534',
        'AMApplicationVersion': '2.10',
        'AMDocumentVersion': '2',
        'actions': [{'action': action, 'isViewVisible': 1}],
        'connectors': {},
        'workflowMetaData': {
            'applicationBundleIDsByPath': {},
            'applicationPaths': [],
            'inputTypeIdentifier': 'com.apple.Automator.text',
            'outputTypeIdentifier': 'com.apple.Automator.nothing',
            'presentationMode': 11,
            'processesInput': False,
            'serviceInputTypeIdentifier': 'com.apple.Automator.text',
            'serviceOutputTypeIdentifier': 'com.apple.Automator.nothing',
            'serviceProcessesInput': False,
            'systemImageName': 'NSActionTemplate',
            'useAutomaticInputType': False,
            'workflowTypeIdentifier': 'com.apple.Automator.servicesMenu',
        },
    }


def refresh_services():
    subprocess.run(['/System/Library/CoreServices/pbs', '-flush'], capture_output=True)
    subprocess.run(['/System/Library/CoreServices/pbs', '-update'], capture_output=True)


def set_shortcut(key):
    entry = ('{ enabled_context_menu = 1; enabled_services_menu = 1; key_equivalent = "%s"; '
             'presentation_modes = { ContextMenu = 1; ServicesMenu = 1; }; }' % key)
    subprocess.run(['defaults', 'write', 'pbs', 'NSServicesStatus', '-dict-add', f'"{STATUS_KEY}"', entry],
                   check=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--shortcut', default='^$r')
    ap.add_argument('--remove', action='store_true')
    args = ap.parse_args()

    if args.remove:
        shutil.rmtree(BUNDLE, ignore_errors=True)
        subprocess.run(['defaults', 'delete', 'pbs', 'NSServicesStatus', STATUS_KEY], capture_output=True)
        refresh_services()
        print(f'Removed the "{NAME}" Quick Action.')
        return

    contents = os.path.join(BUNDLE, 'Contents')
    os.makedirs(contents, exist_ok=True)
    with open(os.path.join(contents, 'Info.plist'), 'wb') as f:
        plistlib.dump(info_plist(), f)
    with open(os.path.join(contents, 'document.wflow'), 'wb') as f:
        plistlib.dump(document(), f)
    set_shortcut(args.shortcut)
    refresh_services()
    print(f'Installed the "{NAME}" Quick Action with shortcut {args.shortcut} '
          '(^ Control, $ Shift, ~ Option, @ Command).')


if __name__ == '__main__':
    main()
