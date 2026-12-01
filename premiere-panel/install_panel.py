"""Adds the Smart Clean panel to Premiere Pro (Window > Extensions > Smart Clean).

Usage:  python premiere-panel/install_panel.py [--uninstall]
Uses only the Python standard library. Changes nothing outside the Adobe extensions folder
and the Adobe "PlayerDebugMode" setting that lets free, unsigned panels load.
"""
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys

PANEL = Path(__file__).resolve().parent
HOME = PANEL.parent
BUNDLE_ID = 'com.smartclean.panel'
CSXS_VERSIONS = range(9, 16)  # Premiere 2020 ... future versions


def extensions_folder():
    system = platform.system()
    if system == 'Windows':
        return Path(os.environ['APPDATA']) / 'Adobe' / 'CEP' / 'extensions'
    if system == 'Darwin':
        return Path.home() / 'Library' / 'Application Support' / 'Adobe' / 'CEP' / 'extensions'
    raise SystemExit('  Premiere Pro runs on Windows and Mac only.')


def allow_unsigned_panels():
    if platform.system() == 'Windows':
        import winreg
        for version in CSXS_VERSIONS:
            with winreg.CreateKey(winreg.HKEY_CURRENT_USER, rf'Software\Adobe\CSXS.{version}') as key:
                winreg.SetValueEx(key, 'PlayerDebugMode', 0, winreg.REG_SZ, '1')
    else:
        for version in CSXS_VERSIONS:
            try:
                subprocess.run(['defaults', 'write', f'com.adobe.CSXS.{version}', 'PlayerDebugMode', '1'], check=False)
            except OSError:
                pass


def remove(target):
    if target.is_symlink() or (hasattr(os.path, 'isjunction') and os.path.isjunction(target)):
        os.unlink(target) if target.is_symlink() else os.rmdir(target)  # removes the link, not this folder
    elif target.exists():
        if (target / 'CSXS' / 'manifest.xml').exists():
            shutil.rmtree(target)
        else:
            raise SystemExit(f'  {target} exists and is not a Smart Clean panel. Remove it yourself and run again.')


def link(target):
    """A link keeps the panel up to date with this folder; a copy is the fallback."""
    try:
        if os.name == 'nt':
            subprocess.run(['cmd', '/c', 'mklink', '/J', str(target), str(PANEL)], check=True, capture_output=True)
        else:
            target.symlink_to(PANEL, target_is_directory=True)
        return 'linked'
    except (OSError, subprocess.CalledProcessError):
        shutil.copytree(PANEL, target, ignore=shutil.ignore_patterns('__pycache__', 'install_panel.py'))
        (target / 'home.txt').write_text(str(HOME), encoding='utf-8')
        return 'copied'


def main():
    target = extensions_folder() / BUNDLE_ID
    remove(target)
    if '--uninstall' in sys.argv:
        print('  Smart Clean panel removed from Premiere Pro.')
        return
    (PANEL / 'home.txt').write_text(str(HOME), encoding='utf-8')
    target.parent.mkdir(parents=True, exist_ok=True)
    how = link(target)
    allow_unsigned_panels()
    print(f'''
  Premiere Pro panel installed ({how}).

  1. Close Premiere Pro completely and open it again.
  2. Window > Extensions > Smart Clean
  3. Open your timeline, press "Clean whole timeline". A cleaned sequence opens.
''')


if __name__ == '__main__':
    main()
