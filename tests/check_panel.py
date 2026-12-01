"""CI check for the Premiere panel mode: python tests/check_panel.py <output folder> <original video>"""
from pathlib import Path
import json
import sys

root, original = Path(sys.argv[1]), Path(sys.argv[2]).resolve()
reports = list(root.rglob('report.json'))
assert reports, 'no report.json'
report = json.loads(reports[0].read_text(encoding='utf-8'))
xml = Path(report['premiere_xml'])
text = xml.read_text(encoding='utf-8')
assert xml.name == f'{original.stem} - Smart Clean.xml', xml.name
assert f'<name>{original.stem} - Smart Clean</name>' in text
if report['conform_note'] is None:
    assert original.as_posix().lstrip('/').split('/')[-1] in text, 'timeline must use the original file'
    assert not (xml.parent / 'media').exists(), 'nothing should be copied'
print('panel mode OK:', xml.name, report['cut_count'], 'pieces')
