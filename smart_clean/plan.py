"""Turn detected speech into frame-accurate keep ranges, and prove nothing spoken is lost."""
from dataclasses import dataclass
import math


@dataclass
class Cut:
    """A kept piece of the source, in source frames [start_frame, end_frame)."""
    start_frame: int
    end_frame: int

    @property
    def duration(self):
        return self.end_frame - self.start_frame


def merge_ranges(ranges, gap=0):
    """Sort and join ranges that overlap or sit within `gap` of each other."""
    merged = []
    for start, end in sorted(ranges):
        if end <= start:
            continue
        if merged and start - merged[-1][1] <= gap + 1e-9:
            merged[-1] = (merged[-1][0], max(merged[-1][1], end))
        else:
            merged.append((start, end))
    return merged


def frame_count(media):
    return math.floor(media.duration * float(media.rate) + 1e-6)


def plan_cuts(media, speech, settings):
    """Keep speech in order. Short pauses stay; padding snaps outward to whole frames."""
    fps = float(media.rate)
    limit = frame_count(media)
    groups = merge_ranges(speech, settings.min_silence)
    frames = merge_ranges([
        (max(0, math.floor((a - settings.pre_padding) * fps + 1e-9)),
         min(limit, math.ceil((b + settings.post_padding) * fps - 1e-9)))
        for a, b in groups
    ])
    # Never leave a 1-frame flash between two kept pieces.
    frames = merge_ranges(frames, 1)
    return [Cut(int(a), int(b)) for a, b in frames]


def removed_ranges(media, cuts):
    cursor, removed = 0, []
    for cut in cuts:
        if cut.start_frame > cursor:
            removed.append((cursor, cut.start_frame))
        cursor = cut.end_frame
    limit = frame_count(media)
    if cursor < limit:
        removed.append((cursor, limit))
    return removed


def verify_plan(media, cuts, speech):
    """Safety check before anything is exported."""
    fps = float(media.rate)
    limit = frame_count(media)
    previous = 0
    for cut in cuts:
        if not previous <= cut.start_frame < cut.end_frame <= limit:
            raise ValueError('Invalid or overlapping edit ranges')
        previous = cut.end_frame
    for a, b in speech:
        if not any(c.start_frame / fps <= a + 1e-6 and c.end_frame / fps >= b - 1e-6 for c in cuts):
            raise ValueError('An edit would remove detected speech; export stopped')
