"""A small offline HTML page per video so you can watch and spot-check every removed pause."""
from html import escape
from urllib.parse import quote

STYLE = '''body{font:16px/1.5 system-ui,sans-serif;background:#111315;color:#eceae4;max-width:980px;margin:36px auto;padding:0 20px}
h1{font-size:30px;margin:.2em 0}.tag{color:#ff7a3d;letter-spacing:.18em;font-size:12px;font-weight:700}
.card{background:#1b1e21;border:1px solid #2a2e33;padding:22px;border-radius:14px;margin:18px 0}
video{width:100%;max-height:560px;background:#000;border-radius:8px}a{color:#ff9a66}
button{background:#ff7a3d;color:#111;border:0;border-radius:6px;padding:7px 12px;cursor:pointer;font-weight:600}
td,th{padding:9px;text-align:left;border-bottom:1px solid #2a2e33}table{width:100%;border-collapse:collapse}
.muted{color:#9aa0a6}.stats{font-size:22px;font-weight:650}summary{cursor:pointer}
footer{color:#6f757b;font-size:13px;margin:30px 0}'''

FOOTER = '<footer>Made with Smart Clean - free and open source.</footer>'


def stamp(seconds):
    return f'{int(seconds // 60):02d}:{seconds % 60:05.2f}'


def write_report(folder, report):
    rows = ''.join(
        f'<tr><td>{stamp(d["start_seconds"])} - {stamp(d["end_seconds"])}</td>'
        f'<td>{d["end_seconds"] - d["start_seconds"]:.2f}s</td>'
        f'<td><button data-start="{max(0, d["start_seconds"] - .5)}" '
        f'data-end="{min(report["original_seconds"], d["end_seconds"] + .5)}">Listen around cut</button></td></tr>'
        for d in report['removed'])
    if report['cut_count']:
        player = ('<video controls preload="metadata" src="cleaned.mp4"></video>' if report['mp4_created']
                  else '<p>MP4 was skipped. Import <b>timeline.xml</b> into Premiere Pro or DaVinci Resolve.</p>')
        result = (f'<div class="card"><h2>Cleaned video</h2>{player}'
                  '<p><a href="timeline.xml" download>Editable timeline (Premiere / Resolve XML)</a> &nbsp; '
                  '<a href="report.json">Edit details</a></p>'
                  '<p class="muted">Listen to the joins before publishing. Every detected word was kept.</p></div>')
    else:
        result = ('<div class="card"><h2>No speech detected</h2><p>Nothing was exported. For very quiet speech '
                  'or speech over loud music, try <code>--threshold 0.2</code>.</p></div>')
    html = f'''<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Smart Clean - {escape(report['source_name'])}</title><style>{STYLE}</style><body>
<p class="tag">SMART CLEAN / REMOVE SILENCE</p><h1>{escape(report['source_name'])}</h1>
<div class="stats">{stamp(report['original_seconds'])} original &nbsp;/&nbsp; {stamp(report['edited_seconds'])} cleaned
&nbsp;/&nbsp; {report['removed_seconds']:.1f}s removed</div>
{result}
<div class="card"><h2>Original</h2><video id="original" controls preload="metadata" src="{escape(report['media_file'], quote=True)}"></video></div>
<div class="card"><details><summary>{len(report['removed'])} removed pauses (original timestamps)</summary>
<table><thead><tr><th>Original time</th><th>Removed</th><th>Check</th></tr></thead><tbody>{rows}</tbody></table></details></div>
{FOOTER}
<script>const p=document.querySelector('#original');let stopAt=null;
document.querySelectorAll('button[data-start]').forEach(b=>b.addEventListener('click',()=>{{
p.currentTime=Number(b.dataset.start);stopAt=Number(b.dataset.end);p.play().catch(()=>{{}});p.scrollIntoView({{behavior:'smooth',block:'center'}});}}));
p.addEventListener('timeupdate',()=>{{if(stopAt!==null&&p.currentTime>=stopAt){{p.pause();stopAt=null;}}}});
</script></body></html>'''
    (folder / 'report.html').write_text(html, encoding='utf-8')


def write_index(batch, entries):
    items = ''.join(
        f'<li>{escape(e["source"])}: ' +
        (f'<a href="{quote(e["folder"], safe="")}/report.html">{escape(e["status"])}</a>' if 'folder' in e
         else f'<span class="muted">{escape(e.get("error", e["status"]))}</span>') + '</li>'
        for e in entries)
    (batch / 'index.html').write_text(
        f'<!doctype html><meta charset="utf-8"><title>Smart Clean results</title><style>{STYLE}</style>'
        f'<p class="tag">SMART CLEAN</p><h1>Results</h1><div class="card"><ul>{items}</ul></div>{FOOTER}',
        encoding='utf-8')
