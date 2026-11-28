"""Speech detection with Silero VAD: small, free, offline, works on CPU or NVIDIA GPU."""
from pathlib import Path
import hashlib
import json
import math

from .media import SAMPLE_RATE, read_audio
from .plan import merge_ranges


def write_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix('.tmp')
    temp.write_text(json.dumps(value, indent=2, ensure_ascii=False), encoding='utf-8')
    temp.replace(path)


class SpeechDetector:
    def __init__(self, settings):
        import torch
        from silero_vad import load_silero_vad
        torch.set_num_threads(settings.cpu_threads)
        if settings.device == 'cuda' and not torch.cuda.is_available():
            raise RuntimeError('NVIDIA GPU was requested but CUDA is not available')
        self.model = load_silero_vad().to(settings.device)
        self.settings = settings

    def __call__(self, samples):
        import torch
        from silero_vad import get_speech_timestamps
        found = get_speech_timestamps(
            torch.from_numpy(samples.copy()).to(self.settings.device), self.model,
            sampling_rate=SAMPLE_RATE, threshold=self.settings.threshold,
            min_speech_duration_ms=50, min_silence_duration_ms=100,
            speech_pad_ms=0, return_seconds=False)
        return [(r['start'] / SAMPLE_RATE, r['end'] / SAMPLE_RATE) for r in found]


def detect_speech(wav, duration, cache, settings, progress=print):
    """Analyse in blocks with 2 s overlap so a word on a block edge is never split.

    Each finished block is cached, so a stopped run resumes where it left off.
    """
    identity = {'version': 1, 'threshold': settings.threshold, 'block_seconds': settings.block_seconds}
    cache = Path(cache) / hashlib.sha256(json.dumps(identity, sort_keys=True).encode()).hexdigest()[:12]
    detector, regions = None, []
    for index, start in enumerate(range(0, math.ceil(duration), settings.block_seconds)):
        end = min(duration, start + settings.block_seconds)
        cached = cache / f'{index:06d}.json'
        if cached.exists():
            data = json.loads(cached.read_text(encoding='utf-8'))
            if data['start'] != start or data['end'] != end:
                raise ValueError(f'Analysis cache mismatch: {cached}. Delete the .cache folder and retry.')
            block = [tuple(x) for x in data['speech']]
        else:
            progress(f'  Detecting speech {start:.0f}-{end:.0f}s of {duration:.0f}s')
            detector = detector or SpeechDetector(settings)
            left, right = max(0, start - 2), min(duration, end + 2)
            block = [(max(start, left + a), min(end, left + b))
                     for a, b in detector(read_audio(wav, left, right))
                     if left + a < end and left + b > start]
            write_json(cached, {'start': start, 'end': end, 'speech': block})
        for a, b in block:
            if not (math.isfinite(a) and math.isfinite(b) and start <= a < b <= end):
                raise ValueError(f'Invalid speech bounds in {cached}')
        regions.extend(block)
    return merge_ranges(regions)

