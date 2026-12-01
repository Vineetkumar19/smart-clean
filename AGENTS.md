# Instructions for AI assistants (Claude Code, Codex, etc.)

This repository is **Smart Clean**: a local tool that removes silent pauses from talking videos.
The user is usually a content creator, not a programmer. Do the work for them and explain results simply.

## Setup (only once)
- Check whether `.venv/.smart-clean-ready-1.1` exists. If not, install:
  - Windows: `install.bat`
  - Mac / Linux: `./install.sh`
  - Add `--cpu` if the GPU install fails.
- If Python is missing, tell the user the one command from the README (Windows: `winget install -e --id Python.Python.3.12`, Mac: `brew install python@3.12`) and wait.
- Do not install packages globally. Do not change the code to "fix" a missing dependency; re-run the installer.

## Premiere Pro panel
- "Use it inside Premiere" / "Premiere plugin": run `install-premiere.bat` (Mac: `./install-premiere.sh`).
  Then the user restarts Premiere Pro and opens Window > Extensions > Smart Clean.
- Remove the panel: `install-premiere.bat --uninstall`.

## If anything fails
Run `smart-clean.bat --doctor` (Mac/Linux: `./smart-clean.sh --doctor`). It checks every part and prints the exact fix.

## Running
Always use the run script (it uses the project's private environment):
- Windows: `smart-clean.bat <video-or-folder> [options]`
- Mac / Linux: `./smart-clean.sh <video-or-folder> [options]`
- Quote paths that contain spaces.

Map the user's words to options:
| User says | Option |
|---|---|
| "fast cuts", "jump cut style", "tight", "Reels style" | `--style tight` |
| (nothing special) | default `--style natural` |
| "keep some breathing room", "not too choppy" | `--style relaxed` |
| "for Reels / Shorts / TikTok / vertical / 9:16" | `--format vertical` |
| "for YouTube / horizontal / 16:9" | `--format horizontal` |
| "I will edit it in Premiere / Resolve", "just the timeline" | `--xml-only` |
| "it cut my soft/quiet words" | lower `--threshold`, e.g. `0.2` |
| "it kept breaths / background noise" | raise `--threshold`, e.g. `0.5` |
| "only remove long pauses" | `--min-silence 0.8` |
| "keep my original volume" | `--no-loudness` (default sets the voice to -14 LUFS, the Reels/YouTube level) |

All options: `smart-clean.bat --help` (or `./smart-clean.sh --help`).

## After a run
- Results are in `output/<date-time>/<number>-<video name>/`:
  - `cleaned.mp4` - the finished video
  - `timeline.xml` - editable timeline for Premiere Pro / DaVinci Resolve (File > Import)
  - `report.html` - page to watch the result and spot-check each removed pause
  - `report.json` - numbers: `original_seconds`, `edited_seconds`, `removed_seconds`, `cut_count`, `status`
- Read `output/<date-time>/summary.json` and tell the user: original length -> cleaned length, and where the files are.
- `status` values: `READY` (ok), `NO_SPEECH_DETECTED` (suggest `--threshold 0.2`), `MP4_FAILED_XML_READY` (timeline still usable), `FAILED` (show the error).

## Rules
- Never modify, move or delete the user's original videos. The tool only reads them.
- Do not upload the user's videos anywhere. Everything runs on this computer.
- Long videos on CPU take a while (roughly 1-3x real time). Let the command finish; if stopped, re-running resumes from the saved analysis.
