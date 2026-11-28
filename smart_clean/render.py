"""Stream the source into the cleaned MP4 using exactly the same frame ranges as the Premiere XML."""
from bisect import bisect_right
from fractions import Fraction
from pathlib import Path
import time


def pick_encoder(device, quality, width, height):
    """NVIDIA NVENC whenever this computer has it (fast), otherwise x264 (works everywhere)."""
    import av
    try:
        test = av.CodecContext.create('h264_nvenc', 'w')
        test.width, test.height, test.pix_fmt = width, height, 'yuv420p'
        test.time_base = Fraction(1, 30)
        test.open()
        return 'h264_nvenc', {'preset': 'p5', 'cq': str(quality), 'b': '0'}
    except Exception:
        return 'libx264', {'preset': 'fast', 'crf': str(quality)}


def render_mp4(media, cuts, destination, canvas=None, device='cpu', quality=18, progress=print, gain=1.0, force_x264=False):
    import av
    import numpy as np

    destination = Path(destination)
    partial = destination.with_name(destination.stem + '.partial.mp4')
    fps = media.rate
    width, height = canvas or (media.width // 2 * 2, media.height // 2 * 2)
    starts = [c.start_frame for c in cuts]
    offsets, total = [], 0
    for c in cuts:
        offsets.append(total)
        total += c.duration

    sr = 48000
    audio_ranges = [(round(Fraction(c.start_frame * sr) / fps), round(Fraction(c.end_frame * sr) / fps)) for c in cuts]
    # Cumulative rounding avoids audio drift across thousands of cuts.
    audio_offsets = [round(Fraction(n * sr) / fps) for n in offsets]
    audio_lengths = [round(Fraction((offsets[i] + c.duration) * sr) / fps) - audio_offsets[i]
                     for i, c in enumerate(cuts)]
    audio_ends = [b for _, b in audio_ranges]
    target_samples = round(Fraction(total * sr) / fps)
    video_count = audio_written = 0
    last_update = time.monotonic()
    codec, options = (('libx264', {'preset': 'fast', 'crf': str(quality)}) if force_x264
                      else pick_encoder(device, quality, width, height))

    with av.open(media.path) as source, av.open(str(partial), 'w', options={'movflags': '+faststart'}) as out:
        sv, sa = source.streams.video[0], source.streams.audio[0]
        sv.thread_type = 'AUTO'
        video = out.add_stream(codec, rate=fps)
        video.width, video.height, video.pix_fmt = width, height, 'yuv420p'
        video.options = options
        audio = out.add_stream('aac', rate=sr)
        audio.layout = 'mono' if media.channels == 1 else 'stereo'
        audio.bit_rate = 192000
        channels = len(audio.layout.channels)
        resampler = av.AudioResampler(format='fltp', layout=audio.layout.name, rate=sr)
        source_position = 0

        def encode_audio(samples):
            nonlocal audio_written
            if samples.shape[1] == 0:
                return
            frame = av.AudioFrame.from_ndarray(np.ascontiguousarray(samples), format='fltp', layout=audio.layout.name)
            frame.sample_rate, frame.time_base, frame.pts = sr, Fraction(1, sr), audio_written
            audio_written += frame.samples
            for packet in audio.encode(frame):
                out.mux(packet)

        def pad_audio(target):
            while audio_written < target:
                encode_audio(np.zeros((channels, min(4096, target - audio_written)), dtype=np.float32))

        def process_audio(frame):
            nonlocal source_position
            data = frame.to_ndarray()
            start = (round((float(frame.pts * frame.time_base) - media.video_start) * sr)
                     if frame.pts is not None else source_position)
            end = start + frame.samples
            source_position = end
            index = bisect_right(audio_ends, start)
            while index < len(cuts) and audio_ranges[index][0] < end:
                a, _ = audio_ranges[index]
                lo, hi = max(a, start), min(audio_ranges[index][1], end, a + audio_lengths[index])
                dest = audio_offsets[index] + lo - a
                lo += max(0, audio_written - dest)
                dest = max(dest, audio_written)
                if hi > lo:
                    pad_audio(dest)
                    samples = data[:, lo - start:hi - start].copy()
                    # 5 ms fade at every join removes clicks.
                    position = np.arange(lo - a, hi - a)
                    ramp = np.minimum(1.0, np.minimum(position / 240, (audio_lengths[index] - 1 - position) / 240))
                    samples *= ramp.clip(0, 1).astype(np.float32) * np.float32(gain)
                    encode_audio(np.clip(samples, -1.0, 1.0))
                index += 1

        scale = min(width / media.width, height / media.height)
        fit_w = max(2, min(width, int(media.width * scale) // 2 * 2))
        fit_h = max(2, min(height, int(media.height * scale) // 2 * 2))
        for packet in source.demux(sv, sa):
            for frame in packet.decode():
                if isinstance(frame, av.VideoFrame):
                    if frame.pts is None:
                        raise ValueError('Video frame has no timestamp')
                    number = round((float(frame.pts * frame.time_base) - media.video_start) * float(fps))
                    index = bisect_right(starts, number) - 1
                    if index < 0 or number >= cuts[index].end_frame:
                        continue
                    output_number = offsets[index] + number - cuts[index].start_frame
                    if output_number != video_count:
                        raise ValueError('Source frame timing changed; refusing an out-of-sync render')
                    if (fit_w, fit_h) == (width, height):
                        converted = frame.reformat(width=width, height=height, format='yuv420p')
                    else:  # letterbox: keep the whole picture, never crop
                        pixels = np.zeros((height, width, 3), dtype=np.uint8)
                        x, y = (width - fit_w) // 2, (height - fit_h) // 2
                        pixels[y:y + fit_h, x:x + fit_w] = frame.reformat(
                            width=fit_w, height=fit_h, format='rgb24').to_ndarray()
                        converted = av.VideoFrame.from_ndarray(pixels, format='rgb24').reformat(format='yuv420p')
                    converted.pts, converted.time_base = output_number, 1 / fps
                    for encoded in video.encode(converted):
                        out.mux(encoded)
                    video_count += 1
                else:
                    for converted in resampler.resample(frame):
                        process_audio(converted)
            if time.monotonic() - last_update > 5:
                progress(f'  Saving MP4: {100 * video_count / total:.0f}%')
                last_update = time.monotonic()
        for converted in resampler.resample(None):
            process_audio(converted)
        pad_audio(target_samples)
        if video_count != total or audio_written != target_samples:
            raise ValueError('Rendered duration does not match the edit plan')
        for encoded in video.encode():
            out.mux(encoded)
        for encoded in audio.encode():
            out.mux(encoded)

    with av.open(str(partial)) as check:
        if check.streams.video[0].frames != total or not check.streams.audio:
            raise ValueError('Export verification failed')
    partial.replace(destination)
    return {'encoder': codec, 'video_frames': video_count, 'audio_samples': audio_written}
