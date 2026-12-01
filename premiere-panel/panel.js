// Smart Clean panel: finds the selected clip, runs Smart Clean on this computer, imports the cleaned sequence.
const childProcess = require('child_process');
const fs = require('fs');
const path = require('path');

const $ = (id) => document.getElementById(id);
const isWindows = process.platform === 'win32';
let job = null;

function extensionFolder() {
    let folder = decodeURI(window.__adobe_cep__.getSystemPath('extension'));
    return folder.replace(isWindows ? /^file:\/{3}/ : /^file:\/{2}/, '');
}

// install-premiere writes the Smart Clean folder into home.txt
function smartCleanHome() {
    const ext = extensionFolder();
    for (const file of [path.join(ext, 'home.txt'), path.join(ext, '..', 'home.txt')]) {
        try { return fs.readFileSync(file, 'utf8').trim(); } catch (e) { /* try the next */ }
    }
    return path.resolve(ext, '..');
}

function premiere(code) {
    return new Promise((resolve) => window.__adobe_cep__.evalScript(code, resolve));
}

function setStatus(text, error) {
    $('status').textContent = text;
    $('status').className = error ? 'error' : '';
}

function log(line) {
    const box = $('log');
    box.textContent = (box.textContent + line + '\n').split('\n').slice(-60).join('\n');
    box.scrollTop = box.scrollHeight;
}

function setBusy(busy) {
    $('run').disabled = busy;
    $('stop').hidden = !busy;
    if (!busy) job = null;
}

function progress(fraction) {
    $('fill').style.width = Math.round(Math.max(0, Math.min(1, fraction)) * 100) + '%';
}

// Normal install (.venv) or the Windows offline download (python folder).
function findPython(home) {
    const venv = isWindows ? path.join(home, '.venv', 'Scripts', 'python.exe') : path.join(home, '.venv', 'bin', 'python');
    if (fs.existsSync(venv) && fs.existsSync(path.join(home, '.venv', '.smart-clean-ready-1.1'))) return venv;
    const offline = path.join(home, 'python', 'python.exe');
    return isWindows && fs.existsSync(offline) ? offline : null;
}

async function run() {
    const home = smartCleanHome();
    const python = findPython(home);
    if (!python) {
        setStatus('Smart Clean is not installed yet. Run ' + (isWindows ? 'install-premiere.bat' : './install-premiere.sh')
                  + ' in the Smart Clean folder, then restart Premiere.', true);
        return;
    }

    let timeline;
    try { timeline = JSON.parse(await premiere('sc_timeline()')); } catch (e) { timeline = { error: 'Could not read the timeline.' }; }
    if (timeline.error) { setStatus(timeline.error, true); return; }
    if (!timeline.clips.length) { setStatus('No video clips found on the timeline.', true); return; }
    if ($('format').value !== 'source') {
        const size = { vertical: [1080, 1920], horizontal: [1920, 1080], square: [1080, 1080] }[$('format').value];
        timeline.width = size[0]; timeline.height = size[1];
    }
    const jobFile = path.join(require('os').tmpdir(), 'smart-clean-timeline-' + Date.now() + '.json');
    fs.writeFileSync(jobFile, JSON.stringify(timeline), 'utf8');

    const args = ['-u', '-m', 'smart_clean', '--premiere-timeline', jobFile,
                  '--style', $('style').value, '--threshold', $('threshold').value];
    if ($('longOnly').checked) args.push('--min-silence', '0.8');

    $('log').textContent = '';
    progress(0.02);
    setBusy(true);
    setStatus('Cleaning "' + timeline.name + '" (' + timeline.clips.length + ' clips) ...');

    const reports = [];
    let video = 1, videos = 1, lastError = '';
    job = childProcess.spawn(python, args, {
        cwd: home, windowsHide: true,
        env: Object.assign({}, process.env, { SMART_CLEAN_HOME: home, PYTHONPATH: home, PYTHONIOENCODING: 'utf-8' }),
    });
    let pending = '';
    const onText = (chunk) => {
        pending += chunk.toString();
        const lines = pending.split(/\r?\n/);
        pending = lines.pop();
        for (const line of lines) {
            if (!line.trim()) continue;
            let m;
            if ((m = line.match(/^SMARTCLEAN_RESULT (.+)$/))) { reports.push(m[1].trim()); continue; }
            if ((m = line.match(/^Video (\d+)\/(\d+)/))) { video = +m[1]; videos = +m[2]; }
            if ((m = line.match(/Detecting speech [\d.]+-([\d.]+)s of ([\d.]+)s/)) && +m[2] > 0) {
                progress(((video - 1) + 0.9 * (+m[1] / +m[2])) / videos);
            }
            if (/Could not|failed|Error/i.test(line)) lastError = line.trim();
            log(line);
        }
    };
    job.stdout.on('data', onText);
    job.stderr.on('data', onText);
    job.on('error', (error) => { setStatus('Could not start Smart Clean: ' + error.message, true); setBusy(false); });
    job.on('close', async (code) => {
        const stopped = job && job.killedByUser;
        setBusy(false);
        if (stopped) { setStatus('Stopped. Press the button again to continue (finished analysis is saved).'); progress(0); return; }
        await importResults(reports, code, lastError);
    });
}

async function importResults(reports, code, lastError) {
    let report = null;
    try { report = JSON.parse(fs.readFileSync(reports[reports.length - 1], 'utf8')); } catch (e) { /* none */ }
    if (!report || !report.premiere_xml) {
        progress(0);
        setStatus(report ? 'No speech found. Move Sensitivity lower and try again.'
                         : (lastError || 'Smart Clean stopped with an error. Run smart-clean --doctor.'), true);
        return;
    }
    const answer = String(await premiere('sc_import(' + JSON.stringify(report.premiere_xml) + ')'));
    if (answer.indexOf('OK|') !== 0) { setStatus(answer.replace(/^ERR\|/, ''), true); return; }
    progress(1);
    let text = 'Done: ' + fmt(report.original_seconds) + ' -> ' + fmt(report.edited_seconds) + ' (' + report.clip_count
               + ' clips). New sequence "' + answer.slice(3) + '" is open, in the "Smart Clean" bin.';
    if (report.failed && report.failed.length) text += ' Skipped: ' + report.failed.join(', ');
    setStatus(text);
}

function fmt(seconds) {
    const s = Math.round(seconds);
    return Math.floor(s / 60) + ':' + String(s % 60).padStart(2, '0');
}

$('threshold').addEventListener('input', () => { $('thresholdValue').textContent = Number($('threshold').value).toFixed(2); });
$('run').addEventListener('click', () => { run().catch((e) => { setStatus(String(e), true); setBusy(false); }); });
$('stop').addEventListener('click', () => {
    if (!job) return;
    job.killedByUser = true;
    if (isWindows) childProcess.spawn('taskkill', ['/pid', String(job.pid), '/T', '/F'], { windowsHide: true });
    else job.kill();
});
