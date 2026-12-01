"""Editable timeline export: FCP7 XML (xmeml v5). Opens in Premiere Pro, DaVinci Resolve and Final Cut 7."""
from fractions import Fraction
from pathlib import Path
from urllib.parse import quote
import xml.etree.ElementTree as ET

from .plan import frame_count


def _add(parent, name, value=None):
    element = ET.SubElement(parent, name)
    if value is not None:
        element.text = str(value)
    return element


def _rate(parent, fps):
    value = Fraction(fps)
    nominal = round(float(value))
    r = _add(parent, 'rate')
    _add(r, 'timebase', nominal)
    _add(r, 'ntsc', 'TRUE' if value.denominator == 1001 else 'FALSE')


def _video_format(parent, width, height, fps):
    _rate(parent, fps)
    for tag, value in (('width', width), ('height', height), ('anamorphic', 'FALSE'),
                       ('pixelaspectratio', 'square'), ('fielddominance', 'none')):
        _add(parent, tag, value)


def _timecode(parent, fps):
    tc = _add(parent, 'timecode')
    _rate(tc, fps)
    _add(tc, 'string', '00:00:00:00')
    _add(tc, 'frame', 0)
    _add(tc, 'displayformat', 'NDF')


def pathurl(path):
    # "file://localhost/C:/..." is the form Premiere on Windows resolves as a local drive.
    return 'file://localhost/' + quote(Path(path).resolve().as_posix().lstrip('/'), safe='/:')


def export_xml(path, cuts, media, canvas=None, sequence_name=None):
    """One video: keep `cuts` of `media`."""
    export_pieces(path, [(media, cut) for cut in cuts], canvas, media.fps, sequence_name)


def export_pieces(path, pieces, canvas=None, sequence_fps=None, sequence_name=None):
    """Any number of videos, in order: pieces = [(media, Cut), ...]. Each Cut is in its own video's frames."""
    if not pieces:
        raise ValueError('Nothing to export')
    first = pieces[0][0]
    seq_fps = Fraction(sequence_fps or first.fps)
    width, height = canvas or (first.width, first.height)
    channels = max(m.channels for m, _ in pieces) or 1

    def seq_frames(media, frames):  # a clip's length on the sequence clock
        return frames if Fraction(media.fps) == seq_fps else max(1, round(frames / Fraction(media.fps) * seq_fps))

    total = sum(seq_frames(m, c.duration) for m, c in pieces)
    root = ET.Element('xmeml', version='5')
    seq = ET.SubElement(root, 'sequence', id='sequence-1')
    _add(seq, 'name', sequence_name or Path(path).stem)
    _add(seq, 'duration', total)
    _rate(seq, seq_fps)
    _timecode(seq, seq_fps)
    med = _add(seq, 'media')
    video = _add(med, 'video')
    _video_format(_add(_add(video, 'format'), 'samplecharacteristics'), width, height, seq_fps)
    video_track = _add(video, 'track')
    audio = _add(med, 'audio')
    _add(audio, 'numOutputChannels', channels)
    fmt = _add(_add(audio, 'format'), 'samplecharacteristics')
    _add(fmt, 'depth', 16)
    _add(fmt, 'samplerate', 48000)
    audio_tracks = [_add(audio, 'track') for _ in range(channels)]

    file_ids, position = {}, 0
    for i, (media, cut) in enumerate(pieces, 1):
        name = Path(media.path).name
        length = frame_count(media)
        span = seq_frames(media, cut.duration)
        ids = [f'v-{i}'] + [f'a-{i}-{ch + 1}' for ch in range(media.channels)]
        targets = [('video', video_track)] + [('audio', t) for t in audio_tracks[:media.channels]]
        for slot, ((kind, track), clip_id) in enumerate(zip(targets, ids)):
            clip = ET.SubElement(track, 'clipitem', id=clip_id)
            _add(clip, 'name', f'{name} | kept speech')
            _add(clip, 'enabled', 'TRUE')
            _add(clip, 'duration', length)
            _rate(clip, media.fps)
            for tag, value in (('start', position), ('end', position + span),
                               ('in', cut.start_frame), ('out', cut.end_frame)):
                _add(clip, tag, value)
            if kind == 'video' and canvas and (media.width, media.height) != (width, height):
                scale = min(width / media.width, height / media.height) * 100
                effect = _add(_add(clip, 'filter'), 'effect')
                for tag, value in (('name', 'Basic Motion'), ('effectid', 'basic'),
                                   ('effecttype', 'motion'), ('mediatype', 'video')):
                    _add(effect, tag, value)
                parameter = _add(effect, 'parameter')
                _add(parameter, 'parameterid', 'scale')
                _add(parameter, 'name', 'Scale')
                _add(parameter, 'value', f'{scale:.4f}')
            key = str(Path(media.path).resolve())
            first_use = key not in file_ids
            file_ids.setdefault(key, f'file-{len(file_ids) + 1}')
            file_node = ET.SubElement(clip, 'file', id=file_ids[key])
            if first_use:  # full file description once; later clips reference it
                _add(file_node, 'name', name)
                _add(file_node, 'pathurl', pathurl(media.path))
                _rate(file_node, media.fps)
                _add(file_node, 'duration', length)
                _timecode(file_node, media.fps)
                file_media = _add(file_node, 'media')
                _video_format(_add(_add(file_media, 'video'), 'samplecharacteristics'),
                              media.width, media.height, media.fps)
                file_audio = _add(file_media, 'audio')
                characteristics = _add(file_audio, 'samplecharacteristics')
                _add(characteristics, 'depth', 16)
                _add(characteristics, 'samplerate', media.sample_rate)
                _add(file_audio, 'channelcount', media.channels)
            if kind == 'audio':
                source_track = _add(clip, 'sourcetrack')
                _add(source_track, 'mediatype', 'audio')
                _add(source_track, 'trackindex', slot)
            for link_slot, link_id in enumerate(ids):
                link = _add(clip, 'link')
                _add(link, 'linkclipref', link_id)
                _add(link, 'mediatype', 'video' if link_slot == 0 else 'audio')
                _add(link, 'trackindex', 1 if link_slot == 0 else link_slot)
                _add(link, 'clipindex', i)
                if link_slot:
                    _add(link, 'groupindex', 1)
        position += span

    ET.indent(root, space='  ')
    data = ET.tostring(root, encoding='utf-8', xml_declaration=True)
    Path(path).write_bytes(data.replace(b'?>', b'?>\n<!DOCTYPE xmeml>', 1))
