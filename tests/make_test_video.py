"""Build a test video with REAL speech (the computer's own text-to-speech) and long silent gaps.

Used by the automatic tests on Windows, Mac and Linux:
    python tests/make_test_video.py out.mp4
"""
from fractions import Fraction
from pathlib import Path
import platform
import subprocess
import sys
import tempfile
import wave

LINES = ['Hello everyone, welcome back to my channel.',
         'Today I will show you how to remove silence automatically.',
         'It is free and it runs on your own laptop.']
GAP_SECONDS = 2.0


def speak(text, path):
    system = platform.system()
    if system == 'Windows':
        script = ('Add-Type -AssemblyName System.Speech;'
                  '$s = New-Object System.Speech.Synthesis.SpeechSynthesizer;'
                  f'$s.SetOutputToWaveFile("{path}"); $s.Speak("{text}"); $s.Dispose()')
        subprocess.run(['powershell', '-NoProfile', '-Command', script], check=True)
    elif system == 'Darwin':
        subprocess.run(['say', '-o', str(path), '--file-format=WAVE', '--data-format=LEI16@22050', text], check=True)
    else:
        subprocess.run(['espeak-ng', '-w', str(path), text], check=True)


def read_mono(path):
    import numpy as np
    with wave.open(str(path), 'rb') as f:
        rate, channels, width = f.getframerate(), f.getnchannels(), f.getsampwidth()
        data = np.frombuffer(f.readframes(f.getnframes()), dtype={1: np.uint8, 2: '<i2', 4: '<i4'}[width])
    data = data.astype(np.float32)
    data = (data - 128) / 128 if width == 1 else data / float(2 ** (8 * width - 1))
    return data.reshape(-1, channels).mean(axis=1), rate


def resample(samples, rate, target=48000):
    import numpy as np
    positions = np.linspace(0, len(samples) - 1, int(len(samples) * target / rate))
    return np.interp(positions, np.arange(len(samples)), samples).astype(np.float32)


def main(destination):
    import av
    import numpy as np
    sr, fps = 48000, 30
    gap = np.zeros(int(GAP_SECONDS * sr), dtype=np.float32)
    pieces = [gap]
    with tempfile.TemporaryDirectory() as folder:
        for i, line in enumerate(LINES):
            path = Path(folder) / f'line{i}.wav'
            speak(line, path)
            samples, rate = read_mono(path)
            pieces += [resample(samples, rate), gap]
    audio = np.concatenate(pieces) * 0.5
    frames = int(len(audio) / sr * fps)
    audio = audio[:int(frames * sr / fps)]
    with av.open(str(destination), 'w') as out:
        video = out.add_stream('libx264', rate=fps)
        video.width, video.height, video.pix_fmt = 640, 360, 'yuv420p'
        sound = out.add_stream('aac', rate=sr)
        sound.layout = 'mono'
        for n in range(frames):
            shade = 40 + (n * 3) % 180
            picture = np.full((360, 640, 3), shade, dtype=np.uint8)
            frame = av.VideoFrame.from_ndarray(picture, format='rgb24')
            frame.pts = n
            for packet in video.encode(frame):
                out.mux(packet)
        for start in range(0, len(audio), 1024):
            chunk = audio[start:start + 1024].reshape(1, -1)
            frame = av.AudioFrame.from_ndarray(np.ascontiguousarray(chunk), format='fltp', layout='mono')
            frame.sample_rate, frame.time_base, frame.pts = sr, Fraction(1, sr), start
            for packet in sound.encode(frame):
                out.mux(packet)
        for packet in video.encode():
            out.mux(packet)
        for packet in sound.encode():
            out.mux(packet)
    print(f'Test video: {destination} ({frames / fps:.1f} s, {len(LINES)} spoken lines, {GAP_SECONDS:.0f} s gaps)')


if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else 'test-speech.mp4')
