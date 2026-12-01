# ✂️ Smart Clean

**Removes all the silent pauses from your talking videos. Free. Runs on your own laptop.**

Made by **Vineet** · Instagram [@thisis.vineet](https://instagram.com/thisis.vineet)

---

## ⭐ Easiest (Windows): offline download, nothing to install

1. On the right side of this page, click **Releases** → download **`smart-clean-windows-offline.zip`**
2. Unzip it → put your videos in the **`input`** folder
3. Double-click **`smart-clean.bat`**: your cleaned videos appear in **`output`**

Everything (Python, AI, video tools) is already inside. No internet needed.

---

## 🚀 Way 1: Run it on your laptop (free)

**1. Install Python** (only once; skip if you already have it)

Windows, paste in Command Prompt:
```
winget install -e --id Python.Python.3.12
```
Mac: download it from [python.org](https://www.python.org/downloads/)

**2. Download this project**

Click the green **Code** button above → **Download ZIP** → unzip it.

**3. Open the folder and run one command**

Open the unzipped `smart-clean` folder, click the address bar, type `cmd`, press **Enter**. Then paste:

Windows:
```
smart-clean.bat "C:\path\to\your video.mp4"
```
Mac / Linux:
```
./smart-clean.sh "/path/to/your video.mp4"
```

✅ The first run sets everything up by itself (a few minutes, only once).
✅ Your cleaned video appears in the **`output`** folder.

> 💡 **Graphics card?** If your laptop has an NVIDIA graphics card, Smart Clean uses it automatically (much faster).
> No graphics card? It runs on your normal processor (CPU). You don't need to change anything.

---

## 🎬 Premiere Pro panel: clean inside Premiere (no files to handle)

**1.** In the `smart-clean` folder run (only once):

Windows:
```
install-premiere.bat
```
Mac:
```
./install-premiere.sh
```

**2.** Restart Premiere Pro → **Window → Extensions → Smart Clean**

**3.** Open your timeline → press **Clean whole timeline**

✅ Every clip on the timeline is cleaned in one go (10, 50, any number), in the same order and with your trims.
✅ A new cleaned sequence opens in a **Smart Clean** bin. Every cut stays editable.
✅ Your original timeline is never changed. Works with Premiere Pro 2020 and newer.
ℹ️ It cleans the main video track (with its audio). Add titles, music and effects after cleaning.

---

## 🤖 Way 2: Let Claude or ChatGPT do it for you

Use this if you pay for **Claude (Pro/Max)** or **ChatGPT (Plus/Pro)**. Your AI will install and run everything for you.

**1. Install the AI helper** (only once)

Claude: paste in PowerShell (Windows)
```
irm https://claude.ai/install.ps1 | iex
```
ChatGPT: paste in PowerShell (Windows)
```
irm https://chatgpt.com/codex/install.ps1 | iex
```
Mac: `curl -fsSL https://claude.ai/install.sh | bash` (Claude) or `curl -fsSL https://chatgpt.com/codex/install.sh | sh` (ChatGPT)

**2. Download this project** (same as Way 1, step 2), open a terminal in the `smart-clean` folder and type:
```
claude
```
(or `codex` for ChatGPT) and sign in with your account.

**3. Just ask:**
```
Remove the silences from "C:\Videos\my reel.mp4" for Instagram Reels.
```

That's it. It tells you where your video is when it's done.

> Note: the normal chat websites (claude.ai / chatgpt.com) can't do this. Use the helper from step 1.

---

## ⚙️ Optional settings

Add these after your command:

| Add this | What it does |
|---|---|
| `--style tight` | Fast jump cuts (Reels style) |
| `--style relaxed` | Leaves a bit more breathing room |
| `--format vertical` | Makes a 9:16 video for Reels / Shorts |
| `--threshold 0.2` | Use this if it cuts your soft words |
| `--no-loudness` | Keep your original volume (by default the voice is set to the same loudness as other Reels) |

Example:
```
smart-clean.bat "C:\Videos\my reel.mp4" --style tight --format vertical
```

## 📁 What you get

- `cleaned.mp4`: your video, ready to post
- `timeline.xml`: open it in Premiere Pro or DaVinci Resolve if you want to adjust cuts
- `report.html`: open it in your browser to check the result

Your original video is never changed.

## ❓ Problems?

| Problem | Fix |
|---|---|
| "Python was not found" | Install Python (step 1), then **close and reopen** the window |
| "not recognized" | Your window is not inside the `smart-clean` folder |
| Soft words are cut | Add `--threshold 0.2` |
| Anything else | Run `smart-clean.bat --doctor`: it checks everything and tells you the fix |

---
Free and open source (MIT License). Built with Silero VAD, PyTorch and FFmpeg.
