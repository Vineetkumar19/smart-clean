"""Check the newest Smart Clean result: video cleaned, silence removed, speech kept, A/V in sync.

    python tests/check_result.py output
"""
from pathlib import Path
import json
import sys


def main(output_root):
    import av
    batch = sorted(p for p in Path(output_root).iterdir() if p.is_dir() and not p.name.startswith('.'))[-1]
    entries = json.loads((batch / 'summary.json').read_text(encoding='utf-8'))
    assert entries and all(e['status'] == 'READY' for e in entries), entries
    for e in entries:
        report = json.loads((batch / e['folder'] / 'report.json').read_text(encoding='utf-8'))
        original, cleaned = report['original_seconds'], report['edited_seconds']
        assert report['mp4_created'], 'MP4 was not created'
        assert report['cut_count'] >= 3, f'expected 3+ kept pieces, got {report["cut_count"]}'
        assert cleaned < original - 4, f'silence not removed: {original:.1f}s -> {cleaned:.1f}s'
        assert cleaned > 3, f'too much removed: {cleaned:.1f}s left'
        with av.open(str(batch / e['folder'] / 'cleaned.mp4')) as video:
            v = video.streams.video[0]
            a = video.streams.audio[0]
            v_len = float(v.duration * v.time_base)
            a_len = float(a.duration * a.time_base)
        assert abs(v_len - cleaned) < 0.1 and abs(a_len - v_len) < 0.1, (v_len, a_len, cleaned)
        assert (batch / e['folder'] / 'timeline.xml').stat().st_size > 1000
        print(f'OK {e["source"]}: {original:.1f}s -> {cleaned:.1f}s, {report["cut_count"]} pieces, '
              f'loudness {report.get("loudness")}')


if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else 'output')
