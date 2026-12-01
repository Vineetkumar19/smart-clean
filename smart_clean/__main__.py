"""Command line: smart-clean [videos or folders] [options]"""
import argparse
import os
from pathlib import Path
import sys
import warnings
import webbrowser

warnings.filterwarnings('ignore', category=FutureWarning)  # library notices, not problems

from . import __version__
from .settings import FORMATS, STYLES, Settings

# The run scripts set this so ./input and ./output always mean the project folder.
HOME = Path(os.environ.get('SMART_CLEAN_HOME') or '.').resolve()

BANNER = r'''
  SMART CLEAN  v{v}  -  remove silence from talking videos
  free & open source  |  runs 100% on your own computer
'''


def resolve_device(choice):
    if choice in ('cpu', 'cuda'):
        return choice
    try:
        import torch
        return 'cuda' if torch.cuda.is_available() else 'cpu'
    except Exception:
        return 'cpu'


def build_parser():
    p = argparse.ArgumentParser(
        prog='smart-clean',
        description='Remove silent pauses from talking-head videos. Exports a cleaned MP4 and an editable '
                    'Premiere Pro / DaVinci Resolve timeline. Everything runs locally.',
        epilog='Examples:\n'
               '  smart-clean                         clean everything in the input folder\n'
               '  smart-clean "my video.mp4"          clean one video\n'
               '  smart-clean D:\\Recordings --style tight --format vertical\n',
        formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('inputs', nargs='*', type=Path, help='video files or folders (default: ./input)')
    p.add_argument('-o', '--output', type=Path, default=HOME / 'output', help='results folder (default: ./output)')
    p.add_argument('-s', '--style', choices=STYLES, default='natural',
                   help='tight = fast jump cuts, natural = default, relaxed = keeps breathing room')
    p.add_argument('-f', '--format', choices=FORMATS, default='source',
                   help='output canvas: source, vertical (9:16 Reels), horizontal (16:9), square')
    p.add_argument('--threshold', type=float, help='speech sensitivity 0.05-0.95 (default 0.35, lower keeps quieter speech)')
    p.add_argument('--min-silence', type=float, help='only remove pauses longer than this many seconds')
    p.add_argument('--pad-before', type=float, help='seconds kept before speech')
    p.add_argument('--pad-after', type=float, help='seconds kept after speech')
    p.add_argument('--device', choices=('auto', 'cpu', 'cuda'), default='auto', help='auto uses an NVIDIA GPU if found')
    p.add_argument('--quality', type=int, default=18, help='MP4 quality 0-51, lower is better (default 18)')
    p.add_argument('--xml-only', action='store_true', help='skip the MP4, only make the editable timeline (fastest)')
    p.add_argument('--no-loudness', action='store_true',
                   help='keep the original volume (default: voice is set to -14 LUFS, the Reels/YouTube level)')
    p.add_argument('--open', action='store_true', help='open the results page when finished')
    p.add_argument('--premiere-timeline', type=Path, help=argparse.SUPPRESS)  # whole-timeline job from the panel
    p.add_argument('--premiere-panel', action='store_true', help=argparse.SUPPRESS)  # used by the Premiere panel
    p.add_argument('--doctor', action='store_true', help='check this computer and show what to fix, then exit')
    p.add_argument('--version', action='version', version=f'smart-clean {__version__}')
    return p


def main(argv=None):
    args = build_parser().parse_args(argv)
    print(BANNER.format(v=__version__), flush=True)
    if args.doctor:
        from .doctor import run_doctor
        return run_doctor(args.output)
    try:
        values = dict(STYLES[args.style])
        for key, arg in (('min_silence', args.min_silence), ('pre_padding', args.pad_before),
                         ('post_padding', args.pad_after)):
            if arg is not None:
                values[key] = arg
        if args.threshold is not None:
            values['threshold'] = args.threshold
        settings = Settings(**values, device=resolve_device(args.device), quality=args.quality)
        print(f'Style: {args.style} | Format: {args.format} | Running on: '
              f'{"NVIDIA GPU" if settings.device == "cuda" else "CPU"}', flush=True)
        if args.premiere_timeline:
            import json
            from .pipeline import clean_timeline
            job = json.loads(args.premiere_timeline.read_text(encoding='utf-8'))
            batch, report = clean_timeline(job, args.output, settings, lambda message: print(message, flush=True))
            print(f'\nFinished. Results: {batch}', flush=True)
            return 0 if report['status'] == 'READY' else 2
        inputs = args.inputs or [HOME / 'input']
        if not args.inputs:
            (HOME / 'input').mkdir(exist_ok=True)

        from .pipeline import run
        batch, entries = run(inputs, args.output, settings, args.format,
                             not (args.xml_only or args.premiere_panel),
                             lambda message: print(message, flush=True), loudness=not args.no_loudness,
                             panel=args.premiere_panel)
        page = batch / 'index.html'
        print(f'\nFinished. Results: {batch}\nOpen this page to watch them: {page}', flush=True)
        if args.open:
            webbrowser.open(page.as_uri())
        return 0 if all(e['status'] == 'READY' for e in entries) else 2
    except KeyboardInterrupt:
        print('\nStopped. Finished speech analysis is saved; run the same command again to continue.', file=sys.stderr)
        return 130
    except Exception as error:
        print(f'\nCould not complete: {error}', file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
