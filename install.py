"""One-time setup: private Python environment + the right PyTorch for this computer.

Called by install.bat (Windows) or install.sh (Mac/Linux). Safe to run again.
    python install.py          auto-detect NVIDIA GPU
    python install.py --cpu    force the smaller CPU-only install
"""
from pathlib import Path
import os
import platform
import shutil
import subprocess
import sys
import venv

ROOT = Path(__file__).resolve().parent
VENV = ROOT / '.venv'
PY = VENV / ('Scripts/python.exe' if os.name == 'nt' else 'bin/python')
TORCH_CPU = 'https://download.pytorch.org/whl/cpu'
TORCH_NVIDIA = 'https://download.pytorch.org/whl/cu128'   # RTX 20/30/40/50 series


def say(text):
    print(f'  {text}', flush=True)


def run(*args, required=True):
    result = subprocess.run([str(PY), '-m', *args])
    if result.returncode and not required:
        return False
    if result.returncode:
        raise SystemExit(f'\n  Install step failed: {" ".join(args[:3])}...\n'
                         '  Check your internet connection and run the installer again.')
    return True


def has_nvidia_gpu():
    tool = shutil.which('nvidia-smi')
    if not tool:
        return False
    try:
        return subprocess.run([tool, '-L'], capture_output=True, text=True, timeout=20).stdout.strip().startswith('GPU')
    except (OSError, subprocess.SubprocessError):
        return False


def main():
    print('\n  SMART CLEAN - one-time setup (about 2-6 minutes)\n', flush=True)
    if sys.version_info < (3, 10):
        raise SystemExit('  Python 3.10 or newer is required. Python 3.12 is recommended.')

    if not PY.exists():
        say('Creating a private Python environment in .venv ...')
        try:
            venv.create(VENV, with_pip=True)
        except Exception as error:
            raise SystemExit(f'  Could not create the environment ({error}).\n'
                             '  On Ubuntu/Debian run:  sudo apt install python3-venv   then try again.')
    run('pip', 'install', '--quiet', '--upgrade', 'pip')

    system = platform.system()
    if system == 'Darwin':
        say('Mac detected: installing PyTorch ...')
        run('pip', 'install', '--quiet', 'torch', 'torchaudio')
    elif '--cpu' not in sys.argv and has_nvidia_gpu():
        say('NVIDIA GPU detected: installing PyTorch with CUDA (bigger download, faster cleaning) ...')
        if not run('pip', 'install', '--quiet', 'torch', 'torchaudio', '--index-url', TORCH_NVIDIA, required=False):
            say('GPU version could not be installed; installing the CPU version instead ...')
            run('pip', 'install', '--quiet', 'torch', 'torchaudio', '--index-url', TORCH_CPU)
    else:
        say('Installing the CPU version of PyTorch (works on every computer) ...')
        run('pip', 'install', '--quiet', 'torch', 'torchaudio', '--index-url', TORCH_CPU)

    say('Installing Smart Clean requirements ...')
    run('pip', 'install', '--quiet', '-r', str(ROOT / 'requirements.txt'))

    say('Checking the installation ...')
    check = subprocess.run([str(PY), '-c',
                            'import torch, silero_vad, av, pyloudnorm, scipy; silero_vad.load_silero_vad();'
                            'print("cuda" if torch.cuda.is_available() else "cpu")'],
                           capture_output=True, text=True)
    if check.returncode:
        raise SystemExit('  The check failed:\n' + check.stderr[-1500:])
    device = check.stdout.strip().splitlines()[-1]
    (VENV / '.smart-clean-ready-1.1').write_text(device, encoding='utf-8')
    runner = 'smart-clean.bat' if os.name == 'nt' else './smart-clean.sh'
    print(f'''
  Done! Smart Clean will run on: {"NVIDIA GPU" if device == "cuda" else "CPU"}

  Next:  put videos in the "input" folder and run   {runner}
     or: {runner} "path/to/your video.mp4"
''', flush=True)


if __name__ == '__main__':
    main()
