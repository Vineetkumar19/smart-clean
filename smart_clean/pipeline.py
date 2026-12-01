"""Clean one video or a whole folder: detect speech -> plan cuts -> verify -> export."""
from dataclasses import asdict
from datetime import datetime
from fractions import Fraction
from pathlib import Path
import math
import os
import shutil
import time

from .detect import detect_speech, write_json
from .loudness import TARGET_LUFS, gain_for
from .media import EXTENSIONS, read_audio, SAMPLE_RATE, extract_audio, prepare_media, valid_analysis_wav, fingerprint
from .plan import plan_cuts, removed_ranges, verify_plan
from .premiere import export_xml
from .render import render_mp4
from .report import write_report, write_index
from .settings import FORMATS


def find_videos(inputs):
    found = []
    for item in inputs:
        path = Path(item).expanduser().resolve()
        if path.is_file():
            if path.suffix.lower() not in EXTENSIONS:
                raise ValueError(f'Not a supported video: {path.name} (use {", ".join(sorted(EXTENSIONS))})')
            found.append(path)
        elif path.is_dir():
            found += sorted(p for p in path.rglob('*') if p.is_file() and p.suffix.lower() in EXTENSIONS
                            and not any(part.startswith('.') for part in p.relative_to(path).parts))
        else:
            raise FileNotFoundError(f'Not found: {path}')
    if not found:
        raise ValueError('No videos found. Put videos in the "input" folder or pass a file/folder path.')
    return list(dict.fromkeys(found))


def _link_or_copy(source, destination):
    """The XML needs the media beside it; a hard link costs no extra disk space."""
    try:
        os.link(source, destination)
    except OSError:
        shutil.copyfile(source, destination)


def kept_loudness(wav, cuts, media):
    """Loudness of the audio that stays in the edit (measured on the 16 kHz analysis copy)."""
    import numpy as np
    fps = float(media.rate)
    parts = [read_audio(wav, c.start_frame / fps, c.end_frame / fps) for c in cuts]
    # The analysis copy is mono; a stereo export of the same voice measures about 3 dB louder.
    offset = 10 * math.log10(2) if media.channels >= 2 else 0.0
    return gain_for(np.concatenate(parts) if parts else None, SAMPLE_RATE, offset_db=offset)


def analyse(source, cache_root, settings, progress=print):
    """Speech detection + cut plan for one video (cached, so re-runs are fast)."""
    progress(f'Preparing {source.name}')
    cache = cache_root / fingerprint(source)
    media, note = prepare_media(source, cache_root / 'conformed', progress)
    cache = cache / Path(media.path).stem
    wav = cache / 'analysis.wav'
    if not valid_analysis_wav(wav, media):
        progress('  Reading audio')
        partial = cache / 'analysis.partial.wav'
        extract_audio(media, partial)
        partial.replace(wav)
    speech = detect_speech(wav, media.duration, cache / 'speech', settings, progress)
    cuts = plan_cuts(media, speech, settings)
    verify_plan(media, cuts, speech)
    return media, note, wav, speech, cuts


def clean_one(source, folder, cache_root, settings, output_format='source', mp4=True, progress=print, loudness=True,
              panel=False):
    started = time.monotonic()
    media, note, wav, speech, cuts = analyse(source, cache_root, settings, progress)

    folder.mkdir(parents=True, exist_ok=False)
    if panel and note is None:
        # Premiere panel: the timeline points at the user's own file, so nothing is copied.
        media_file = Path(media.path).resolve().as_uri()
    else:
        (folder / 'media').mkdir()
        media_file = 'media/source' + Path(media.path).suffix.lower()
        _link_or_copy(media.path, folder / media_file)
        media.path = str((folder / media_file).resolve())

    fps = float(media.rate)
    removed = removed_ranges(media, cuts) if cuts else []
    canvas = FORMATS[output_format]
    report = {
        'status': 'READY' if cuts else 'NO_SPEECH_DETECTED',
        'source_name': source.name, 'source_path': str(source),
        'media_file': media_file, 'conform_note': note,
        'original_seconds': media.duration,
        'edited_seconds': sum(c.duration for c in cuts) / fps,
        'removed_seconds': sum(b - a for a, b in removed) / fps,
        'cut_count': len(cuts), 'mp4_created': False, 'format': output_format,
        'settings': asdict(settings),
        'removed': [{'start_seconds': a / fps, 'end_seconds': b / fps} for a, b in removed],
        'kept_frames': [[c.start_frame, c.end_frame] for c in cuts],
        'speech_seconds': speech,
    }
    if cuts:
        export_xml(folder / 'timeline.xml', cuts, media, canvas)
        if panel:
            name = f'{source.stem} - Smart Clean'
            report['premiere_xml'] = str((folder / f'{name}.xml').resolve())
            export_xml(report['premiere_xml'], cuts, media, canvas, sequence_name=name)
        if mp4:
            progress(f'  Keeping {report["edited_seconds"]:.1f}s, removing {report["removed_seconds"]:.1f}s. Saving MP4...')
            try:
                gain = 1.0
                if loudness:
                    gain, measured = kept_loudness(wav, cuts, media)
                    report['loudness'] = {'target_lufs': TARGET_LUFS, 'measured_lufs': measured,
                                          'gain_db': round(20 * math.log10(gain), 1)}
                try:
                    report['render'] = render_mp4(media, cuts, folder / 'cleaned.mp4', canvas,
                                                  settings.device, settings.quality, progress, gain)
                except Exception as gpu_error:  # e.g. an old NVIDIA driver: redo it safely on the CPU
                    progress(f'  Fast encoder failed ({str(gpu_error)[:80]}); saving again with the standard encoder...')
                    report['render'] = render_mp4(media, cuts, folder / 'cleaned.mp4', canvas,
                                                  settings.device, settings.quality, progress, gain, force_x264=True)
                report['mp4_created'] = True
            except Exception as error:
                report['status'] = 'MP4_FAILED_XML_READY'
                report['render_error'] = str(error)
                progress(f'  MP4 export failed ({error}). The XML timeline is still ready.')
    report['elapsed_seconds'] = round(time.monotonic() - started, 2)
    write_json(folder / 'report.json', report)
    write_report(folder, report)
    if panel:
        progress(f'SMARTCLEAN_RESULT {(folder / "report.json").resolve()}')
    return report


def run(inputs, output_root, settings, output_format='source', mp4=True, progress=print, loudness=True, panel=False):
    videos = find_videos(inputs)
    output_root = Path(output_root).resolve()
    batch = output_root / datetime.now().strftime('%Y-%m-%d_%H-%M-%S')
    batch.mkdir(parents=True, exist_ok=False)
    cache_root = output_root / '.cache'
    entries = []
    for index, source in enumerate(videos, 1):
        progress(f'\nVideo {index}/{len(videos)}')
        folder = batch / f'{index:03d}-{source.stem}'
        try:
            report = clean_one(source, folder, cache_root, settings, output_format, mp4, progress, loudness, panel)
            entries.append({'source': source.name, 'status': report['status'], 'folder': folder.name,
                            'original_seconds': round(report['original_seconds'], 2),
                            'cleaned_seconds': round(report['edited_seconds'], 2)})
            progress(f'  Done: {report["status"]}  ({report["original_seconds"]:.1f}s -> {report["edited_seconds"]:.1f}s)')
        except Exception as error:
            progress(f'  Could not process {source.name}: {error}')
            entries.append({'source': source.name, 'status': 'FAILED', 'error': str(error)})
        write_json(batch / 'summary.json', entries)
    write_index(batch, entries)
    return batch, entries


def clean_timeline(job, output_root, settings, progress=print):
    """A whole Premiere timeline: every clip, in timeline order, keeping only each clip's used part.

    job = {"name": str, "fps": "30000/1001" | number, "width": int, "height": int,
           "clips": [{"path": str, "in": seconds, "out": seconds}, ...]}
    """
    from .plan import Cut
    from .premiere import export_pieces
    output_root = Path(output_root).resolve()
    batch = output_root / (datetime.now().strftime('%Y-%m-%d_%H-%M-%S') + '_timeline')
    batch.mkdir(parents=True, exist_ok=False)
    cache_root = output_root / '.cache'
    clips = [c for c in job['clips'] if c.get('path') and Path(c['path']).suffix.lower() in EXTENSIONS]
    if not clips:
        raise ValueError('The timeline has no video clips.')
    paths = list(dict.fromkeys(str(Path(c['path']).resolve()) for c in clips))
    analysed, failed = {}, []
    for index, path in enumerate(paths, 1):
        progress(f'\nVideo {index}/{len(paths)}')
        source = Path(path)
        try:
            media, note, _, _, cuts = analyse(source, cache_root, settings, progress)
        except Exception as error:
            progress(f'  Could not process {source.name}: {error}')
            failed.append(source.name)
            continue
        if note is not None:  # phone footage: the timeline uses the steady-frame-rate copy
            (batch / 'media').mkdir(exist_ok=True)
            copy = batch / 'media' / f'{index:03d}-{source.stem}{Path(media.path).suffix.lower()}'
            _link_or_copy(media.path, copy)
            media.path = str(copy.resolve())
        analysed[path] = (media, cuts)

    pieces, original, kept = [], 0.0, 0.0
    for clip in clips:
        found = analysed.get(str(Path(clip['path']).resolve()))
        if not found:
            continue
        media, cuts = found
        fps = float(media.rate)
        start = max(0, round(float(clip.get('in', 0)) * fps))
        end = min(round(float(clip.get('out', media.duration)) * fps), math.floor(media.duration * fps + 1e-6))
        original += max(0, end - start) / fps
        for cut in cuts:
            a, b = max(cut.start_frame, start), min(cut.end_frame, end)
            if b - a >= 2:
                pieces.append((media, Cut(a, b)))
                kept += (b - a) / fps

    report = {'status': 'READY' if pieces else 'NO_SPEECH_DETECTED', 'mode': 'timeline',
              'clip_count': len(clips), 'video_count': len(paths), 'failed': failed,
              'original_seconds': original, 'edited_seconds': kept, 'removed_seconds': original - kept,
              'cut_count': len(pieces), 'settings': asdict(settings)}
    if pieces:
        name = f"{job.get('name') or 'Timeline'} - Smart Clean"
        canvas = (int(job['width']), int(job['height'])) if job.get('width') and job.get('height') else None
        fps = job.get('fps')
        report['premiere_xml'] = str((batch / f'{_safe(name)}.xml').resolve())
        export_pieces(report['premiere_xml'], pieces, canvas, Fraction(str(fps)) if fps else None, name)
    write_json(batch / 'report.json', report)
    progress(f'SMARTCLEAN_RESULT {(batch / "report.json").resolve()}')
    progress(f'  Done: {report["status"]}  ({original:.1f}s -> {kept:.1f}s)')
    return batch, report


def _safe(name):
    return ''.join(ch if ch.isalnum() or ch in ' -_.()' else '_' for ch in name).strip() or 'Smart Clean'
