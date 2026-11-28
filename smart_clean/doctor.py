"""`smart-clean --doctor`: check this computer and say in plain words what (if anything) to fix."""
from importlib import metadata
from pathlib import Path
import platform
import shutil
import sys
import tempfile

REINSTALL = 'delete the ".venv" folder, then run install.bat (Mac/Linux: ./install.sh)'


def run_doctor(output_folder):
    problems = 0

    def ok(text):
        print(f'  [OK]  {text}')

    def fix(text, how):
        nonlocal problems
        problems += 1
        print(f'  [FIX] {text}\n        -> {how}')

    print('\n  SMART CLEAN - checking this computer\n')
    ok(f'{platform.system()} {platform.release()} ({platform.machine()})')
    if sys.version_info >= (3, 10):
        ok(f'Python {platform.python_version()}')
    else:
        fix(f'Python {platform.python_version()} is too old', 'install Python 3.12 (see README step 1)')

    for module, package in (('torch', 'torch'), ('torchaudio', 'torchaudio'), ('silero_vad', 'silero-vad'),
                            ('av', 'av'), ('numpy', 'numpy'), ('pyloudnorm', 'pyloudnorm'), ('scipy', 'scipy')):
        try:
            __import__(module)
            ok(f'{package} {metadata.version(package)}')
        except Exception as error:
            fix(f'{package} is missing or broken ({str(error)[:90]})', REINSTALL)

    try:
        import torch
        if torch.cuda.is_available():
            ok(f'NVIDIA GPU: {torch.cuda.get_device_name(0)} (speech detection runs on the GPU)')
        else:
            ok('No NVIDIA GPU in use - speech detection runs on the CPU (works fine, just slower)')
    except Exception:
        pass

    try:
        from silero_vad import load_silero_vad
        load_silero_vad()
        ok('Speech detector loads')
    except Exception as error:
        fix(f'Speech detector failed to load ({str(error)[:90]})', REINSTALL)

    try:
        from .render import pick_encoder
        codec, _ = pick_encoder('auto', 18, 640, 360)
        ok('Video encoder: ' + ('NVIDIA NVENC (fast)' if codec == 'h264_nvenc' else 'x264 (standard)'))
    except Exception as error:
        fix(f'Video encoder unavailable ({str(error)[:90]})', REINSTALL)

    try:
        _encode_test()
        ok('Test video saved and read back')
    except Exception as error:
        fix(f'Could not save a test video ({str(error)[:90]})', REINSTALL)

    output = Path(output_folder)
    try:
        output.mkdir(parents=True, exist_ok=True)
        probe = output / '.write-test'
        probe.write_text('ok')
        probe.unlink()
        free = shutil.disk_usage(output).free / 1e9
        if free < 5:
            fix(f'Only {free:.1f} GB free where results are saved ({output})', 'free some disk space or use --output on another drive')
        else:
            ok(f'Results folder is writable, {free:.0f} GB free')
    except Exception as error:
        fix(f'Cannot write to {output} ({error})', 'move the smart-clean folder somewhere you can write, e.g. Desktop or Documents')

    print('\n  All good - you are ready to go!\n' if not problems else f'\n  {problems} thing(s) to fix above.\n')
    return 0 if not problems else 1


def _encode_test():
    import av
    import numpy as np
    from fractions import Fraction
    with tempfile.TemporaryDirectory() as folder:
        path = str(Path(folder) / 'test.mp4')
        with av.open(path, 'w') as out:
            video = out.add_stream('libx264', rate=30)
            video.width, video.height, video.pix_fmt = 64, 64, 'yuv420p'
            audio = out.add_stream('aac', rate=48000)
            audio.layout = 'mono'
            for i in range(30):
                frame = av.VideoFrame.from_ndarray(np.zeros((64, 64, 3), dtype=np.uint8), format='rgb24')
                frame.pts = i
                for packet in video.encode(frame):
                    out.mux(packet)
            samples = av.AudioFrame.from_ndarray(np.zeros((1, 48000), dtype=np.float32), format='fltp', layout='mono')
            samples.sample_rate, samples.time_base, samples.pts = 48000, Fraction(1, 48000), 0
            for packet in audio.encode(samples):
                out.mux(packet)
            for packet in video.encode():
                out.mux(packet)
            for packet in audio.encode():
                out.mux(packet)
        with av.open(path) as check:
            if check.streams.video[0].frames < 1:
                raise ValueError('empty test video')
