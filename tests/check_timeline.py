"""CI check for whole-timeline cleaning (Premiere panel): python tests/check_timeline.py <video>"""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

video = str(Path(sys.argv[1]).resolve())
work = Path(tempfile.mkdtemp())
job = work / 'job.json'
job.write_text(json.dumps({'name': 'Test Reel', 'fps': '30', 'width': 1080, 'height': 1920, 'clips': [
    {'path': video, 'in': 0, 'out': 4}, {'path': video, 'in': 4, 'out': 9}, {'path': video, 'in': 0, 'out': 2}]}))
root = Path(__file__).resolve().parent.parent
env = dict(os.environ, PYTHONPATH=str(root), SMART_CLEAN_HOME=str(root))
subprocess.run([sys.executable, '-m', 'smart_clean', '--premiere-timeline', str(job), '-o', str(work / 'out')],
               check=True, env=env)
report = json.loads(next((work / 'out').glob('*_timeline/report.json')).read_text(encoding='utf-8'))
assert report['status'] == 'READY' and report['clip_count'] == 3, report
xml = Path(report['premiere_xml']).read_text(encoding='utf-8')
assert '<name>Test Reel - Smart Clean</name>' in xml
assert 0 < report['edited_seconds'] <= report['original_seconds'] <= 11.01, report
print(f"timeline OK: {report['original_seconds']:.1f}s -> {report['edited_seconds']:.1f}s, {report['cut_count']} pieces")
