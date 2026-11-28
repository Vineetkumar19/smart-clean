"""Run with:  python -m pytest tests   (or: python tests/test_plan.py)"""
from dataclasses import dataclass
from fractions import Fraction
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

from smart_clean.plan import merge_ranges, plan_cuts, removed_ranges, verify_plan
from smart_clean.settings import Settings, STYLES


@dataclass
class FakeMedia:
    duration: float
    fps: str = '30'

    @property
    def rate(self):
        return Fraction(self.fps)


def test_merge_ranges():
    assert merge_ranges([(5, 6), (0, 1), (1, 2)]) == [(0, 2), (5, 6)]
    assert merge_ranges([(0, 1), (1.2, 2)], gap=0.3) == [(0, 2)]


def test_speech_is_always_kept():
    media = FakeMedia(10)
    speech = [(1.0, 2.0), (2.1, 3.0), (6.0, 7.5)]
    for style in STYLES.values():
        settings = Settings(**style)
        cuts = plan_cuts(media, speech, settings)
        verify_plan(media, cuts, speech)          # raises if any word would be cut
        kept = sum(c.duration for c in cuts) + sum(b - a for a, b in removed_ranges(media, cuts))
        assert kept == 300                        # every frame is either kept or removed


def test_short_pause_survives_long_pause_removed():
    media = FakeMedia(10)
    cuts = plan_cuts(media, [(1.0, 2.0), (2.1, 3.0), (6.0, 7.0)], Settings(**STYLES['natural']))
    assert len(cuts) == 2                         # 0.1 s pause kept, 3 s pause removed


if __name__ == '__main__':
    for name, fn in list(globals().items()):
        if name.startswith('test_'):
            fn(); print('ok', name)
