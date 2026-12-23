# Soukbot Reels

A Claude skill that makes vertical reels (1080x1920) for Instagram, TikTok, YouTube Shorts and Meta ads. Describe the video, give Claude your recording or photos, and get a finished MP4.

Built for Algerian sellers: captions work in **Algerian darija**, Arabic, French and English, also mixed in one sentence. The darija guide and checker come from [DarijaDZ](https://github.com/MusAutomation/darijadz-skill) (MIT), so the text does not slip into Moroccan, Tunisian or formal Arabic.

## What it does

- Transcribes speech and highlights each word as it is spoken
- Removes long pauses without cutting words
- Adds scenes for prices, lists, before/after, photos, clips and orders
- Animates words, numbers and charts with HyperFrames or Remotion
- Lowers music under speech and sets the final loudness
- Writes the post text for each platform

## Install

| System | Skill |
|---|---|
| Mac | [`skills/soukbot-reels-mac`](skills/soukbot-reels-mac) |
| Windows 10/11 | [`skills/soukbot-reels-windows`](skills/soukbot-reels-windows) |

Copy the folder for your system into `.claude/skills/` in your home folder, open Claude Code and say: **set up soukbot-reels**. Claude asks before it installs anything.

Then try: *"Make a 20-second reel from juicer.mp4 with darija captions and the price at the end."*

## What it uses

| Tool | For | License |
|---|---|---|
| FFmpeg | Video and sound | LGPL/GPL |
| Whisper | Speech to text, on your computer | MIT |
| HyperFrames | Animation (default) | Apache-2.0 |
| Remotion | Animation (optional) | **Free only for individuals, non-profits and companies of up to 3 employees** |
| yt-dlp | Downloading your own videos | Unlicense |

None of these are bundled. They are installed on your computer when needed.

## Good to know

- Speech recognition makes mistakes in Algerian darija. Claude shows you the text to correct before rendering.
- Use videos, music and pictures only when you have the right to.
- Videos are edited on your computer. In Claude Code, the text and still frames Claude looks at are sent to Claude.

## Develop

Edit `src/` and `platforms/`, never `skills/`. Then:

```
python build.py
python tests/smoke.py skills/soukbot-reels-mac --motion
```

`build.py` also writes installable `.skill` files to `dist/`.

## License

MIT, see [LICENSE](LICENSE). Credits are in [NOTICE](src/NOTICE.md).
