# Setup on Windows

Windows 10 or 11, 64-bit. Ask before installing anything. Name what will be installed.

```powershell
winget install Python.Python.3.12
winget install Gyan.FFmpeg
winget install OpenJS.NodeJS.LTS
```

Open a new terminal so the programs are found, then:

```powershell
py scripts\reel.py setup
```

- `setup` puts the Python packages in `%USERPROFILE%\.soukbot-reels` and changes nothing else. `reel.py` finds them by itself afterwards.
- If `py` is not found, use `python`.
- Node is needed only for animations.
- The first transcription downloads a speech model of roughly 1.6 GB. Later runs work offline. It uses the processor; with an NVIDIA card and CUDA installed, add `--device cuda` to `words` for more speed.
- In JSON files write paths with forward slashes: `"C:/Users/me/video.mp4"`.
- Keep the project outside OneDrive if files are reported as locked.
- If a package fails with a missing DLL, install the Microsoft Visual C++ Redistributable (x64).

HDR phone video: `doctor` says whether this ffmpeg can convert it. The Gyan.FFmpeg build above can.

## Claude app workspace

`pip install --break-system-packages arabic-reshaper python-bidi opencv-python-headless faster-whisper`. The speech model comes from huggingface.co, which may be blocked there: use `--srt` or `--script` then. If animations cannot download a browser, set `REEL_CHROME` to one that is already installed.
