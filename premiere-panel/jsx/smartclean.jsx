// Smart Clean - Premiere Pro side (ExtendScript). Called from the panel.
// It only reads the timeline and adds a NEW sequence; it never changes the user's clips or timeline.

function sc_esc(text) {
    return String(text).replace(/\\/g, '\\\\').replace(/"/g, '\\"').replace(/[\r\n\t]/g, ' ');
}

// The active timeline: every clip on the main video track (V1), in timeline order, with the part that is used.
function sc_timeline() {
    var seq = app.project.activeSequence, i;
    if (!seq) return '{"error":"Open the timeline (sequence) you want to clean."}';
    var track = null;
    for (i = 0; i < seq.videoTracks.numTracks; i++) {
        if (seq.videoTracks[i].clips.numItems) { track = seq.videoTracks[i]; break; }
    }
    if (!track) return '{"error":"This timeline is empty."}';
    var clips = [];
    for (i = 0; i < track.clips.numItems; i++) {
        var item = track.clips[i], path = '';
        try { path = item.projectItem.getMediaPath(); } catch (e) {}
        if (!path) continue;
        clips.push({ start: item.start.seconds,
                     text: '{"path":"' + sc_esc(path) + '","in":' + item.inPoint.seconds + ',"out":' + item.outPoint.seconds + '}' });
    }
    clips.sort(function (a, b) { return a.start - b.start; });
    var parts = [];
    for (i = 0; i < clips.length; i++) parts.push(clips[i].text);
    return '{"name":"' + sc_esc(seq.name) + '","fps":"254016000000/' + seq.timebase + '","width":' + seq.frameSizeHorizontal
           + ',"height":' + seq.frameSizeVertical + ',"clips":[' + parts.join(',') + ']}';
}

function sc_bin(name) {
    var root = app.project.rootItem, i;
    for (i = 0; i < root.children.numItems; i++) {
        var child = root.children[i];
        if (child.type === ProjectItemType.BIN && child.name === name) return child;
    }
    var bin = root.createBin(name);
    if (bin) return bin;
    for (i = 0; i < root.children.numItems; i++) {
        if (root.children[i].type === ProjectItemType.BIN && root.children[i].name === name) return root.children[i];
    }
    return root;
}

// Imports the cleaned timeline as a NEW sequence and opens it.
function sc_import(xmlPath) {
    try {
        var known = {}, i, sequences = app.project.sequences;
        for (i = 0; i < sequences.numSequences; i++) known[sequences[i].sequenceID] = true;
        app.project.importFiles([xmlPath], true, sc_bin('Smart Clean'), false);
        sequences = app.project.sequences;
        var created = null;
        for (i = 0; i < sequences.numSequences; i++) {
            if (!known[sequences[i].sequenceID]) created = sequences[i];
        }
        if (!created) return 'ERR|Premiere did not create the sequence. Import this file with File > Import: ' + xmlPath;
        app.project.openSequence(created.sequenceID);
        return 'OK|' + created.name;
    } catch (e) {
        return 'ERR|' + e;
    }
}
