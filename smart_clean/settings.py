"""User-facing settings, presets and output formats."""
from dataclasses import dataclass
import math

# How aggressively pauses are removed. "tight" is the creator-style jump-cut look.
STYLES = {
    'tight':   {'min_silence': 0.15, 'pre_padding': 0.03, 'post_padding': 0.05},
    'natural': {'min_silence': 0.30, 'pre_padding': 0.08, 'post_padding': 0.12},
    'relaxed': {'min_silence': 0.60, 'pre_padding': 0.12, 'post_padding': 0.20},
}

# Output canvas. The whole picture is always kept visible (fit, never crop).
FORMATS = {
    'source': None,
    'vertical': (1080, 1920),    # Instagram Reels / Shorts / TikTok
    'horizontal': (1920, 1080),  # YouTube
    'square': (1080, 1080),
}


@dataclass
class Settings:
    threshold: float = 0.35      # speech confidence (lower = keeps quieter speech)
    min_silence: float = 0.30    # pauses shorter than this are kept
    pre_padding: float = 0.08    # seconds kept before each word
    post_padding: float = 0.12   # seconds kept after each word
    block_seconds: int = 60      # audio analysed per step (keeps memory low)
    cpu_threads: int = 4
    device: str = 'cpu'          # 'cpu' or 'cuda'
    quality: int = 18            # H.264 quality, lower = better (0-51)

    def __post_init__(self):
        if self.device not in ('cpu', 'cuda'):
            raise ValueError('device must be cpu or cuda')
        if not math.isfinite(self.threshold) or not 0.05 <= self.threshold <= 0.95:
            raise ValueError('--threshold must be between 0.05 and 0.95')
        for name in ('min_silence', 'pre_padding', 'post_padding'):
            value = getattr(self, name)
            if not math.isfinite(value) or not 0 <= value <= 5:
                raise ValueError(f'{name} must be between 0 and 5 seconds')
        if not 10 <= self.block_seconds <= 300:
            raise ValueError('block_seconds must be 10 to 300')
        if not 1 <= self.cpu_threads <= 64:
            raise ValueError('cpu_threads must be 1 to 64')
        if not 0 <= self.quality <= 51:
            raise ValueError('quality must be 0 to 51')
