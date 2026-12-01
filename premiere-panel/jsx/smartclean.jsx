// Smart Clean - Premiere Pro side (ExtendScript). Called from the panel.
// It only reads the project and adds a new sequence; it never changes or removes the user's clips.

function sc_esc(text) {
    return String(text).replace(/\\/g, '\\\\').replace(/"/g, '\\"').replace(/[\r\n\t]/g, ' ');
}

// The videos to clean: selected timeline clips, else selected Project items, else the one video on V1.
function sc_targets() {
    var out = [], seen = {}, i;
    function add(item) {
        if (!item || seen[item.nodeId]) return;
        var path = '';
        try { path = item.getMediaPath(); } catch (e) {}
        if (!path) return;
        seen[item.nodeId] = true;
        out.push('{"name":"' + sc_esc(item.name) + '","path":"' + sc_esc(path) + '"}');
    }
    var seq = app.project.activeSequence;
    if (seq) {
        var selected = seq.getSelection();
        if (selected) for (i = 0; i < selected.length; i++) add(selected[i].projectItem);
    }
    if (!out.length && app.getCurrentProjectViewSelection) {
        var items = app.getCurrentProjectViewSelection();
        if (items) for (i = 0; i < items.length; i++) add(items[i]);
    }
    if (!out.length && seq && seq.videoTracks.numTracks) {
        var clips = seq.videoTracks[0].clips;
        for (i = 0; i < clips.numItems; i++) add(clips[i].projectItem);
        if (out.length > 1) out = [];  // several different videos: ask the user to pick
    }
    return '[' + out.join(',') + ']';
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
