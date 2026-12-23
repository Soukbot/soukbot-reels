# Setup on a Mac

Ask before installing anything. Name what will be installed and where.

```bash
brew install ffmpeg node
python3 scripts/reel.py setup
```

- `setup` puts the Python packages in `~/.soukbot-reels` and changes nothing else. `reel.py` finds them by itself afterwards.
- Without Homebrew, send the user to https://brew.sh.
- Node is needed only for animations.
- The first transcription downloads a speech model of roughly 1.6 GB. Later runs work offline.
- If a package has no build for the newest Python: `brew install python@3.12`, delete `~/.soukbot-reels`, then run `python3.12 scripts/reel.py setup`.

## iPhone HDR video

`probe` shows `"hdr": true`. `doctor` says whether this ffmpeg can convert it. If not:

```bash
brew install ffmpeg-full
export PATH="$(brew --prefix ffmpeg-full)/bin:$PATH"
```

To avoid it when filming: iPhone Settings > Camera > Record Video > turn HDR Video off.

## Claude app workspace

`pip install --break-system-packages arabic-reshaper python-bidi opencv-python-headless faster-whisper`. The speech model comes from huggingface.co, which may be blocked there: use `--srt` or `--script` then. If animations cannot download a browser, set `REEL_CHROME` to one that is already installed.
