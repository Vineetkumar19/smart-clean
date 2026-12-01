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

    let targets = [];
    try { targets = JSON.parse(await premiere('sc_targets()')); } catch (e) { targets = []; }
    if (!targets.length) {
        setStatus('Select a clip in the timeline or the Project panel first.', true);
        return;
    }

    const args = ['-u', '-m', 'smart_clean', ...targets.map((t) => t.path), '--premiere-panel',
                  '--style', $('style').value, '--format', $('format').value, '--threshold', $('threshold').value];
    if ($('longOnly').checked) args.push('--min-silence', '0.8');

    $('log').textContent = '';
    progress(0.02);
    setBusy(true);
    setStatus('Cleaning ' + (targets.length === 1 ? targets[0].name : targets.length + ' videos') + ' ...');

    const reports = [];
    let video = 1, videos = targets.length, lastError = '';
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
    const done = [];
    for (const file of reports) {
        let report;
        try { report = JSON.parse(fs.readFileSync(file, 'utf8')); } catch (e) { continue; }
        if (!report.premiere_xml) {
            log(report.source_name + ': no speech found. Try a lower Sensitivity.');
            continue;
        }
        const answer = await premiere('sc_import(' + JSON.stringify(report.premiere_xml) + ')');
        if (String(answer).indexOf('OK|') === 0) {
            done.push(report);
            log('Added sequence: ' + String(answer).slice(3));
        } else {
            log(String(answer).replace(/^ERR\|/, ''));
        }
    }
    progress(done.length ? 1 : 0);
    if (!done.length) {
        setStatus(lastError || (code ? 'Smart Clean stopped with an error. Run smart-clean --doctor.' : 'Nothing to clean.'), true);
        return;
    }
    const before = done.reduce((s, r) => s + r.original_seconds, 0);
    const after = done.reduce((s, r) => s + r.edited_seconds, 0);
    setStatus('Done: ' + fmt(before) + ' -> ' + fmt(after) + ' (' + done.reduce((s, r) => s + r.cut_count, 0)
              + ' pieces). The cleaned sequence is open, in the "Smart Clean" bin.');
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
