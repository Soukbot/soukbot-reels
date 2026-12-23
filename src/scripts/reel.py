#!/usr/bin/env python3
"""Soukbot Reels: vertical reels on macOS, Windows and Linux.

  reel.py setup                                install the Python packages in ~/.soukbot-reels
  reel.py doctor                               what is installed, what is missing
  reel.py probe SOURCE                         size, duration, frame rate, HDR
  reel.py words SOURCE -o words.json [--lang ar|fr|en] [--prompt "names"] [--srt F | --script F]
  reel.py draft SOURCE --words words.json -o edit.json [--pause 0.45] [--keep 0.18] [--no-cut]
  reel.py darija FILE...                       find words that are not Algerian (edit.json, words.json or text)
  reel.py check edit.json                      validate the edit without rendering
  reel.py still edit.json --at 3.2 -o x.png    one exact output frame (repeat --at for several)
  reel.py render edit.json -o out.mp4 [--draft]
  reel.py qa out.mp4 [-o sheet.jpg]            measured facts and a contact sheet
  reel.py motion new DIR --engine hyperframes|remotion       start an animation project
  reel.py motion render DIR [--data x.json] -o clip.mov      render it (.mov keeps transparency)
  reel.py fetch URL -o clip.mp4 --rights "my own video"      download with yt-dlp
"""
import argparse, functools, json, os, platform, re, shutil, subprocess, sys, tempfile, unicodedata, wave
from pathlib import Path

HERE = Path(__file__).resolve().parent
FONTS = HERE.parent / "assets" / "fonts"
MOTION = HERE.parent / "assets" / "motion"
VENV = Path.home() / ".soukbot-reels"
VENV_PY = VENV / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
W, H, SR = 1080, 1920, 48000
SAFE_TOP, SAFE_X, CONTENT_BOTTOM = 230, 90, 1230   # content stays above the captions and the app buttons
ARABIC = re.compile(r"[\u0620-\u064a\u066e-\u06d3\u0750-\u08ff\ufb50-\ufefc]")   # letters, not punctuation or digits
TAIL = re.compile(r"^(.*?[^.!?؟،,:;؛…])([.!?؟،,:;؛…]+)$")
LATIN = re.compile(r"[A-Za-z\u00c0-\u024f]")
BRAND = {"background": "#101828", "surface": "#1D2939", "text": "#FFFFFF", "muted": "#B8C0CC",
         "accent": "#FFB020", "on_accent": "#101828", "font_bold": None, "font_regular": None}


def die(msg):
    sys.exit("ERROR: " + msg)


def run(cmd, **kw):
    r = subprocess.run([str(c) for c in cmd], capture_output=True, **kw)
    if r.returncode:
        die(f"{cmd[0]} failed: " + r.stderr.decode("utf8", "replace")[-1200:])
    return r


def load_json(p):
    try:
        return json.loads(Path(p).read_text("utf8"))
    except FileNotFoundError:
        die(f"file not found: {p}")
    except json.JSONDecodeError as e:
        die(f"{p} is not valid JSON: {e}")


def save_json(p, data):
    Path(p).write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", "utf8")


# ---------------------------------------------------------------- media

@functools.lru_cache(None)
def has_filter(name):
    out = subprocess.run(["ffmpeg", "-hide_banner", "-filters"], capture_output=True, text=True).stdout
    return bool(re.search(rf"\s{name}\s", out))


@functools.lru_cache(None)
def probe(path):
    if not Path(path).is_file():
        die(f"file not found: {path}")
    d = json.loads(run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", path]).stdout)
    v = next((s for s in d["streams"] if s["codec_type"] == "video"
              and not s.get("disposition", {}).get("attached_pic")), None)
    a = next((s for s in d["streams"] if s["codec_type"] == "audio"), None)
    info = {"duration": float(d["format"].get("duration", 0)), "audio": bool(a), "video": bool(v)}
    if v:
        n, _, m = v.get("avg_frame_rate", "0/1").partition("/")
        w, h = v["width"], v["height"]
        rot = next((abs(int(s["rotation"])) for s in v.get("side_data_list", []) if "rotation" in s), 0)
        if rot in (90, 270):
            w, h = h, w
        info.update(width=w, height=h, fps=round(float(n) / float(m or 1), 3) if float(m or 1) else 0,
                    hdr=v.get("color_transfer") in ("arib-std-b67", "smpte2084"),
                    matrix=v.get("color_space", "unknown"))
    return info


def video_filter(info, fps, framing, focus):
    f = []
    if info["hdr"]:
        if has_filter("zscale"):
            f.append("zscale=t=linear:npl=100,format=gbrpf32le,zscale=p=bt709,tonemap=hable:desat=0,"
                     "zscale=t=bt709:m=bt709:r=tv,format=yuv420p")
        else:
            print("WARNING: HDR source but this ffmpeg has no zscale filter; colours will look washed out.", file=sys.stderr)
    f.append(f"fps={fps}")
    m = "bt709" if info["hdr"] or (info["matrix"] in ("unknown", "bt709") and info["height"] * info["width"] > 600000) else "auto"
    s = f"flags=lanczos:in_color_matrix={m}"
    if framing == "fit":     # whole picture on a blurred copy: screen recordings, wide footage
        f.append(f"split[a][b];[a]scale=270:480:force_original_aspect_ratio=increase:{s},crop=270:480,gblur=12,"
                 f"eq=brightness=-0.12,scale={W}:{H}[bg];[b]scale={W}:{H}:force_original_aspect_ratio=decrease:{s}[fg];"
                 "[bg][fg]overlay=(W-w)/2:(H-h)/2")
    else:
        x, y = focus
        f.append(f"scale={W}:{H}:force_original_aspect_ratio=increase:{s},crop={W}:{H}:(iw-{W})*{x}:(ih-{H})*{y}")
    return ",".join(f) + ",setsar=1,format=rgb24"


class Frames:
    """Exactly n rgb frames from a file; the last frame is held if the file ends early."""
    def __init__(self, path, start, n, fps, framing="fill", focus=(0.5, 0.5), alpha=False):
        self.n, self.last, self.ch = n, None, 4 if alpha else 3
        vf = (f"fps={fps},format=rgba,scale={W}:{H}:force_original_aspect_ratio=decrease,"
              f"pad={W}:{H}:(ow-iw)/2:(oh-ih)/2:color=black@0,format=rgba") if alpha else video_filter(probe(path), fps, framing, focus)
        dec = ["-c:v", "libvpx-vp9"] if alpha and path.lower().endswith(".webm") else []      # the default decoder drops alpha
        self.p = subprocess.Popen(["ffmpeg", "-v", "error", "-ss", f"{start:.4f}", *dec, "-i", path, "-an", "-sn", "-filter_complex",
                                   "[0:v:0]" + vf, "-frames:v", str(n), "-f", "rawvideo", "-"], stdout=subprocess.PIPE)

    def read(self):
        import numpy as np
        size = W * H * self.ch
        buf = self.p.stdout.read(size) if self.p else b""
        if len(buf) == size:
            self.last = np.frombuffer(buf, np.uint8).reshape(H, W, self.ch)
        elif self.last is None:
            die("could not decode a video frame")
        return self.last.copy()

    def close(self):
        if self.p:
            self.p.kill()
            self.p.stdout.close()
            self.p.wait()
            self.p = None


def read_audio(path, sr=SR, ch=2):
    import numpy as np
    raw = run(["ffmpeg", "-v", "error", "-i", path, "-vn", "-ac", ch, "-ar", sr, "-f", "s16le", "-"]).stdout
    return np.frombuffer(raw, np.int16).reshape(-1, ch).astype(np.float32) / 32768


# ---------------------------------------------------------------- words and cuts

def cmd_words(a):
    words, note = [], ""
    if a.srt:
        ts = r"(\d+):(\d+):(\d+)[,.](\d+)"
        sec = lambda g: int(g[0]) * 3600 + int(g[1]) * 60 + int(g[2]) + int(g[3].ljust(3, "0")[:3]) / 1000
        for block in re.split(r"\n\s*\n", Path(a.srt).read_text("utf-8-sig").replace("\r", "").strip()):
            m = re.search(ts + r"\s*-->\s*" + ts + r"[^\n]*\n(.*)", block, re.S)
            if m:
                g = m.groups()
                words += spread(re.sub(r"<[^>]+>", "", g[8]).split(), [(sec(g[:4]), sec(g[4:8]))])
        note = "timing inside each subtitle line is estimated"
    elif a.script:
        words = spread(Path(a.script).read_text("utf-8-sig").split(), speech(a.source))
        note = "timing is estimated from the speech, not recognised: check captions against the sound"
    else:
        words = whisper(a)
    if not words:
        die("no words were found")
    save_json(a.output, {"status": "draft", "note": note, "words": words})
    print(f"{len(words)} words -> {a.output}. DRAFT: correct the text before rendering. {note}")


def spread(tokens, spans):
    """Lay words over the speaking time, longer words getting more of it."""
    total = sum(e - s for s, e in spans)
    weight = sum(len(t) + 1.5 for t in tokens) or 1
    out, pos = [], 0.0

    def at(p, end):
        for i, (s, e) in enumerate(spans):
            if p < e - s - 1e-6 or (end and p <= e - s + 1e-6) or i == len(spans) - 1:
                return min(s + p, e)
            p -= e - s
    for t in tokens:
        d = (len(t) + 1.5) / weight * total
        s, e = at(pos, False), at(pos + d, True)
        a, b = max(spans, key=lambda x: min(e, x[1]) - max(s, x[0]))
        s, e = max(s, a), min(e, b)
        out.append({"text": t, "start": round(s, 3), "end": round(max(e, s + 0.05), 3)})
        pos += d
    return out


def whisper(a):
    lang = {"auto": None, "dz": "ar"}.get(a.lang, a.lang)
    if a.lang == "dz":                                         # steer spelling towards Algerian darija
        a.prompt = DZ_PROMPT + (" " + a.prompt if a.prompt else "")
    try:
        import mlx_whisper
    except ImportError:
        mlx_whisper = None
    if mlx_whisper:
        r = mlx_whisper.transcribe(a.source, path_or_hf_repo=a.model or "mlx-community/whisper-large-v3-turbo",
                                   word_timestamps=True, language=lang, initial_prompt=a.prompt)
        raw = [(w["word"], w["start"], w["end"], w.get("probability", 1)) for s in r["segments"] for w in s.get("words", [])]
    else:
        try:
            from faster_whisper import WhisperModel
        except ImportError:
            die("no transcriber. On an Apple Silicon Mac: pip install mlx-whisper. Elsewhere: pip install faster-whisper. "
                "Or pass --srt FILE or --script FILE.")
        try:
            model = WhisperModel(a.model or "large-v3-turbo", device=a.device, compute_type="int8")
        except Exception as e:
            die(f"the speech model could not be downloaded or loaded ({type(e).__name__}). It comes from huggingface.co. "
                "Allow that host, or pass --srt FILE or --script FILE.")
        segs, _ = model.transcribe(a.source, language=lang, word_timestamps=True, initial_prompt=a.prompt, vad_filter=True)
        raw = [(w.word, w.start, w.end, w.probability) for s in segs for w in (s.words or [])]
    out = []
    for t, s, e, p in raw:
        if out and not t.startswith(" ") and t.strip():      # continuation piece of the same word
            out[-1]["text"] += t.strip(); out[-1]["end"] = round(float(e), 3)
        elif t.strip():
            out.append({"text": t.strip(), "start": round(float(s), 3), "end": round(float(e), 3)})
            if p < 0.5:
                out[-1]["unsure"] = True
    return out


def speech(path, min_pause=0.3, step=0.02):
    """Speaking spans, from loudness relative to this recording's own floor and voice level."""
    import numpy as np
    x = read_audio(path, 16000, 1)[:, 0]
    n = int(16000 * step)
    if len(x) < n * 5:
        die("the source has no usable sound")
    db = 20 * np.log10(np.sqrt((x[:len(x) // n * n].reshape(-1, n) ** 2).mean(1)) + 1e-6)
    lo, hi = np.percentile(db, 10), np.percentile(db, 90)
    if hi < -65:
        die("the source is silent")
    if hi - lo < 8:                                          # no clear pauses (music, noise)
        return [(0.0, len(x) / 16000)]
    on = db > max(lo + 0.35 * (hi - lo), hi - 32)
    spans = []
    for i in np.flatnonzero(on):
        if spans and (i - spans[-1][1]) * step <= min_pause:
            spans[-1][1] = i + 1
        else:
            spans.append([i, i + 1])
    return [(s * step, e * step) for s, e in spans if (e - s) * step >= 0.08] or [(0.0, len(x) / 16000)]


DZ_PROMPT = "واش راكم؟ ليوم راني نهضر بالدارجة الجزائرية: دروك، بزاف، تاع، كاين، ما كانش، علاش، شحال، نبعثلك، الكوموند، السومة، دج، الولايات."


def cmd_darija(a):
    sys.path.insert(0, str(HERE.parent / "references" / "darijadz" / "scripts"))
    from darija_lint import lint_line
    keys = ("text", "kicker", "sub", "title", "name", "price", "note", "before", "after", "button", "caption", "label", "suffix")
    found = 0
    for path in a.files:
        lines = []
        if path.lower().endswith(".json"):
            d = load_json(path)
            if isinstance(d.get("words"), list):               # speech: report, never rewrite what was said
                w = [x["text"] for x in d["words"]]
                lines = [("speech", " ".join(w[i:i + 10])) for i in range(0, len(w), 10)]
            for s in [d, d.get("intro"), d.get("outro"), *(d.get("scenes") or [])]:
                if isinstance(s, dict):
                    lines += [(s.get("type", "text"), str(s[k])) for k in keys if s.get(k)] + [(s.get("type"), str(x)) for x in s.get("items") or []]
        else:
            lines = [(f"line {n}", t) for n, t in enumerate(Path(path).read_text("utf-8-sig").splitlines(), 1)]
        for where, text in lines:
            for f in lint_line(text):
                found += 1
                print(f"{path} [{where}] {f['level']} {f['dialect']}: «{f['word']}» -> {f['use']}   | {text[:90]}")
    print(f"{found} words to look at" if found else "no foreign or formal words found")


def cmd_draft(a):
    info, words = probe(a.source), []
    if a.words:
        words = load_json(a.words)["words"]
    dur = info["duration"]
    if a.no_cut or not info["audio"]:
        segs = [[0, round(dur, 3)]]
    else:
        spans = speech(a.source, a.pause) + [(w["start"], min(w["end"], w["start"] + .9)) for w in words]   # a word is never cut
        segs = []
        for s, e in sorted(spans):
            s, e = max(0, s - a.keep), min(dur, e + a.keep)
            if segs and s - segs[-1][1] <= max(0.05, a.pause - 2 * a.keep):
                segs[-1][1] = max(segs[-1][1], e)
            else:
                segs.append([s, e])
        segs = [[round(s, 3), round(e, 3)] for s, e in segs]
    wide = info["video"] and info["width"] > info["height"]
    def rel(p):
        try:
            return Path(os.path.relpath(Path(p).resolve(), Path(a.output).resolve().parent)).as_posix()
        except ValueError:                                     # another drive on Windows
            return Path(p).resolve().as_posix()
    save_json(a.output, {"source": rel(a.source), "words": rel(a.words) if a.words else None, "fps": 30,
                         "framing": "fit" if wide else "fill", "focus": [0.5, 0.5], "segments": segs, "brand": {},
                         "captions": {"style": "box", "size": 78, "y": 0.72, "max_words": 4},
                         "scenes": [], "intro": None, "outro": None, "music": None})
    kept = sum(e - s for s, e in segs)
    print(f"{a.output}: {len(segs)} segments, {dur:.1f}s -> {kept:.1f}s, framing {'fit' if wide else 'fill'}")


# ---------------------------------------------------------------- text

def rtl(text):
    return len(ARABIC.findall(text)) > 0 and len(ARABIC.findall(text)) * 2 >= len(LATIN.findall(text))


@functools.lru_cache(None)
def raqm():
    from PIL import features
    return bool(features.check("raqm") and features.check("fribidi")) and not os.environ.get("REEL_NO_RAQM")


@functools.lru_cache(None)
def font(path, size):
    from PIL import ImageFont
    return ImageFont.truetype(path, size, layout_engine=ImageFont.Layout.RAQM if raqm() else ImageFont.Layout.BASIC)


@functools.lru_cache(4096)
def shape(word):
    """(string to draw, kwargs) for one word; Arabic letters stay joined with or without raqm."""
    ar = bool(ARABIC.search(word))
    if raqm():
        return word, {"direction": "rtl" if ar else "ltr"}
    if not ar:
        return word, {}
    import arabic_reshaper
    from bidi.algorithm import get_display
    s = get_display(arabic_reshaper.reshape(word), base_dir="R")
    # standalone letters go back to their basic code: many fonts have no separate glyph for them
    return "".join(unicodedata.normalize("NFKC", c) if "<isolated>" in unicodedata.decomposition(c)
                   and len(unicodedata.normalize("NFKC", c)) == 1 else c for c in s), {}


def width(word, f):
    s, kw = shape(word)
    return f.getlength(s, **kw)


def visual_order(words, right):
    """Indices from left to right. Runs of Latin words and numbers keep their own order inside Arabic."""
    if not right:
        runs, cur = [], []
        for i, w in enumerate(words):
            if ARABIC.search(w):
                cur.insert(0, i)
            else:
                runs += cur + [i]; cur = []
        return runs + cur
    out, run_ = [], []
    for i, w in enumerate(words):
        if not ARABIC.search(w) and (LATIN.search(w) or run_):
            run_.append(i)
        else:
            out = run_ + out; run_ = []
            out = [i] + out
    return run_ + out


def wrap(words, f, max_w):
    sp, lines, cur, cw = width(" ", f) or f.size * 0.25, [], [], 0
    for i, w in enumerate(words):
        ww = width(w, f)
        if cur and cw + sp + ww > max_w:
            lines.append(cur); cur, cw = [], 0
        cw += ww + (sp if cur else 0)
        cur.append(i)
    return lines + [cur] if cur else lines


def text_image(text, path, size, color, max_w, align="center", stroke=0, active=None, style=None, brand=None, max_lines=None):
    """RGBA sprite of wrapped, correctly ordered text. active = index of the spoken word."""
    from PIL import Image, ImageDraw
    words = text if isinstance(text, list) else text.split()
    right = rtl(" ".join(words))
    while True:
        f = font(path, size)
        lines = wrap(words, f, max_w)
        widest = max(width(w, f) for w in words)
        if size <= 24 or (widest <= max_w and (not max_lines or len(lines) <= max_lines)):
            break
        size -= 2
    sp = (width(" ", f) or size * 0.25) + (size * 0.12 if style == "box" else 0)
    lh, pad = int(size * 1.38), int(size * 0.3) + stroke
    lw = [sum(width(words[i], f) for i in ln) + sp * (len(ln) - 1) for ln in lines]
    iw = int(max(lw)) + 2 * pad
    img = Image.new("RGBA", (iw, lh * len(lines) + 2 * pad), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    side = {"center": 0.5, "start": 1.0 if right else 0.0}[align]
    spots = []
    for n, ln in enumerate(lines):
        x = pad + (iw - 2 * pad - lw[n]) * side
        base = pad + lh * n + lh * 0.72
        order, tails = [ln[k] for k in visual_order([words[i] for i in ln], right)], {}
        if right:       # "Soukbot MCP؟" in Arabic: the mark belongs at the left end of the Latin run
            for i in ln:
                m = None if ARABIC.search(words[i]) else TAIL.match(words[i])
                if m and (i + 1 == len(words) or ARABIC.search(words[i + 1])):
                    k = order.index(i)
                    while k and not ARABIC.search(words[order[k - 1]]):
                        k -= 1
                    tails[order[k]] = (i, m[1], m[2])
        cut = {i: core for i, core, _ in tails.values()}
        for i in order:
            if i in tails:
                j, _, mark = tails[i]
                spots.append((j, x, base, width(mark, f), mark)); x += width(mark, f)
            t = cut.get(i, words[i])
            ww = width(t, f)
            spots.append((i, x, base, ww, t))
            x += ww + sp
    for i, x, y, ww, t in spots:
        if i == active and style == "box":
            d.rounded_rectangle([x - size * .16, y - size * .84, x + ww + size * .16, y + size * .38], size * .2, fill=brand["accent"])
    for i, x, y, ww, t in spots:
        s, kw = shape(t)
        on = i == active
        fill = brand["on_accent"] if on and style == "box" else brand["accent"] if on and style == "color" else color
        st = 0 if on and style == "box" else stroke
        d.text((x, y), s, font=f, fill=fill, anchor="ls", stroke_width=st, stroke_fill="#000000", **kw)
    return img


# ---------------------------------------------------------------- scenes

def fonts_of(brand, base):
    pick = lambda k, d: str((base / brand[k]).resolve()) if brand.get(k) else str(FONTS / d)
    return pick("font_bold", "Tajawal-ExtraBold.ttf"), pick("font_regular", "Tajawal-Bold.ttf")


def card(inner, fill, w, pad=34, align="center", badge=None, brand=None, bold=None, right=False):
    from PIL import Image, ImageDraw
    h = inner.height + 2 * pad
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([0, 0, w - 1, h - 1], 34, fill=fill)
    if badge is None:
        img.alpha_composite(inner, ((w - inner.width) // 2, pad))
        return img
    r, m = 38, 34
    cx = w - m - r if right else m + r
    d.ellipse([cx - r, h // 2 - r, cx + r, h // 2 + r], fill=brand["accent"])
    if badge:
        d.text((cx, h // 2 + 2), badge, font=font(bold, 42), fill=brand["on_accent"], anchor="mm")
    img.alpha_composite(inner, (w - m - 2 * r - 14 - inner.width if right else m + 2 * r + 14, pad))
    return img


def picture(path, box):
    from PIL import Image, ImageOps, ImageDraw
    im = ImageOps.exif_transpose(Image.open(path)).convert("RGBA")
    im.thumbnail(box, Image.LANCZOS)
    if im.getextrema()[3][0] == 255:
        mask = Image.new("L", im.size, 0)
        ImageDraw.Draw(mask).rounded_rectangle([0, 0, im.width - 1, im.height - 1], 36, fill=255)
        im.putalpha(mask)
    return im


def scene_blocks(s, brand, bold, reg, base, k=1.0):
    """Sprites from top to bottom, each (image, delay in seconds)."""
    from PIL import ImageDraw
    cw, t, out = W - 2 * SAFE_X - (60 if s.get("mode") == "panel" else 0), s["type"], []
    sz = lambda v: max(28, int(v * k))
    txt = lambda v, size, color=brand["text"], f=bold, ww=cw, **kw: text_image(str(v), f, sz(size), color, ww - 40, brand=brand, **kw)
    if s.get("image") and t in ("price", "cta", "title"):
        out.append((picture(base / s["image"], (int(cw * .92), int((620 if t == "price" else 300) * k))), 0))
    if t == "title":
        if s.get("kicker"):
            out.append((txt(s["kicker"], 48, brand["accent"]), 0))
        out.append((txt(s["text"], 104), .1))
        if s.get("sub"):
            out.append((txt(s["sub"], 52, brand["muted"], reg), .3))
    elif t == "bullets":
        if s.get("title"):
            out.append((txt(s["title"], 76), 0))
        n = len(s["items"])
        gap = min(.6, max(.15, (s["end"] - s["start"]) * .5 / n))
        for i, it in enumerate(s["items"]):
            r = rtl(" ".join([s.get("title") or ""] + s["items"]))
            inner = txt(it, 52, f=reg, ww=cw - 150, align="start")
            out.append((card(inner, brand["surface"], cw, 14, badge=str(i + 1) if s.get("numbered") else "", brand=brand, bold=bold, right=r), .25 + gap * i))
    elif t == "price":
        if s.get("name"):
            out.append((txt(s["name"], 64), .1))
        if s.get("old_price"):
            im = txt(s["old_price"], 56, brand["muted"], reg)
            ImageDraw.Draw(im).line([14, im.height * .52, im.width - 14, im.height * .52], fill=brand["accent"], width=6)
            out.append((im, .25))
        im = txt(s["price"], 116, brand["on_accent"])
        out.append((card(im, brand["accent"], min(cw, im.width + 90), 4), .4))
        if s.get("note"):
            out.append((txt(s["note"], 46, brand["muted"], reg), .7))
    elif t == "compare":
        if s.get("title"):
            out.append((txt(s["title"], 70), 0))
        half = (s["end"] - s["start"]) * .4
        out.append((card(txt(s["before"], 58, brand["muted"], reg, cw - 60), brand["surface"], cw), .15))
        out.append((card(txt(s["after"], 64, brand["on_accent"], bold, cw - 60), brand["accent"], cw), max(.4, half)))
    elif t == "cta":
        out.append((txt(s["text"], 92), .05))
        if s.get("sub"):
            out.append((txt(s["sub"], 52, brand["muted"], reg), .25))
        if s.get("button"):
            im = txt(s["button"], 62, brand["on_accent"])
            out.append((card(im, brand["accent"], min(cw, im.width + 110), 14), .45))
    return out


class Scene:
    def __init__(self, s, a, b, fps, brand, base, captions_on):
        import cv2, numpy as np
        from PIL import Image
        self.s, self.a, self.b, self.fps = s, a, b, fps
        self.mode, self.layers, self.clip, self.photo = s.get("mode", "full"), [], None, None
        self.shows_captions = s.get("captions", True)
        self.bg = np.array(rgb(brand["background"]), np.uint8)
        bold, reg = fonts_of(brand, base)
        t = s["type"]
        bottom = CONTENT_BOTTOM if captions_on and self.shows_captions else 1500
        if t == "overlay":
            self.mode, self.path, self.next = "panel", str(base / s["file"]), None
            return
        if t in ("image", "clip"):
            self.mode = "full"
            if t == "image":
                from PIL import ImageOps
                im = ImageOps.exif_transpose(Image.open(base / s["file"])).convert("RGB")
                self.photo = np.asarray(im)
            else:
                self.path, self.next = str(base / s["file"]), None
            if s.get("caption"):
                im = text_image(s["caption"], bold, 60, brand["text"], W - 2 * SAFE_X - 80, brand=brand)
                im = card(im, brand["background"], im.width + 50, 6)
                self.layers = [(np.asarray(im), (W - im.width) // 2, SAFE_TOP, .1)]
            return
        room = (bottom - SAFE_TOP) if self.mode == "full" else 720
        for k in [1 - .06 * i for i in range(12)]:
            blocks = scene_blocks(s, brand, bold, reg, base, k)
            gap = int(34 * k)
            total = sum(i.height for i, _ in blocks) + gap * (len(blocks) - 1)
            if total <= room:
                break
        else:
            die(f"scene '{t}' at {s['start']}s has too much text to fit; shorten it")
        y = SAFE_TOP + ((room - total) // 2 if self.mode == "full" else 40)
        if self.mode == "panel":
            from PIL import ImageDraw
            p = Image.new("RGBA", (W - 2 * SAFE_X + 40, total + 80), (0, 0, 0, 0))
            ImageDraw.Draw(p).rounded_rectangle([0, 0, p.width - 1, p.height - 1], 44, fill=rgb(brand["background"]) + (235,))
            self.layers.append((np.asarray(p), (W - p.width) // 2, SAFE_TOP, 0))
        for im, delay in blocks:
            self.layers.append((np.asarray(im), (W - im.width) // 2, y, delay))
            y += im.height + gap

    def draw(self, frame, i):
        import cv2, numpy as np
        t, left = (i - self.a) / self.fps, (self.b - i) / self.fps
        if self.photo is not None:
            ph, pw = self.photo.shape[:2]
            z = 1 + .06 * (i - self.a) / max(1, self.b - self.a) * (1 if self.s.get("zoom", True) else 0)
            sc = max(W / pw, H / ph)
            if self.s.get("fit") == "contain":
                bg = cv2.resize(self.photo, (max(1, int(pw * sc / 8)), max(1, int(ph * sc / 8))), interpolation=cv2.INTER_AREA)
                bg = cv2.GaussianBlur(bg, (0, 0), 6)
                y0, x0 = max(0, (bg.shape[0] - H // 8) // 2), max(0, (bg.shape[1] - W // 8) // 2)
                bg = cv2.resize(bg[y0:y0 + H // 8, x0:x0 + W // 8], (W, H))
                bg = cv2.convertScaleAbs(bg, alpha=.55)
                sc = min(W / pw, H / ph)
                M = np.float32([[sc * z, 0, (W - pw * sc * z) / 2], [0, sc * z, (H - ph * sc * z) / 2]])
                cv2.warpAffine(self.source(sc * z), self.fix(M, sc * z), (W, H), dst=bg, flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_TRANSPARENT)
                frame = bg
            else:
                fx, fy = self.s.get("focus", [.5, .5])
                M = np.float32([[sc * z, 0, (W - pw * sc * z) * fx], [0, sc * z, (H - ph * sc * z) * fy]])
                frame = cv2.warpAffine(self.source(sc * z), self.fix(M, sc * z), (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
        elif self.s["type"] == "overlay":
            if self.next != i:
                self.close()
                self.clip = Frames(self.path, self.s.get("from", 0) + (i - self.a) / self.fps, self.b - i, self.fps, alpha=True)
            im, self.next = self.clip.read(), i + 1
            rows = np.flatnonzero(im[..., 3].any(1))
            if len(rows):
                blend(frame, im[rows[0]:rows[-1] + 1], 0, int(rows[0]))
        elif self.s["type"] == "clip":
            if self.next != i:                                 # first frame, or a jump made by `still`
                self.close()
                self.clip = Frames(self.path, self.s.get("from", 0) + (i - self.a) / self.fps, self.b - i, self.fps,
                                   self.s.get("framing", "fill"), self.s.get("focus", [.5, .5]))
            frame, self.next = self.clip.read(), i + 1
        elif self.mode == "full":
            frame = np.empty((H, W, 3), np.uint8)
            frame[:] = self.bg
        fade = min(1, left / .15) if self.mode == "panel" else 1
        for im, x, y, delay in self.layers:
            p = min(1, max(0, (t - delay) / .35)) if self.a else 1     # the very first frame is the cover: no empty start
            if p > 0:
                e = 1 - (1 - p) ** 3
                blend(frame, im, x, y + int(46 * (1 - e)), e * fade)
        return frame

    def source(self, scale):
        """The photo, reduced once with area averaging when it is far larger than needed (no shimmer)."""
        import cv2
        if not hasattr(self, "_small"):
            self._r = min(1.0, scale * 1.15)
            h, w = self.photo.shape[:2]
            self._small = self.photo if self._r > .9 else cv2.resize(self.photo, (round(w * self._r), round(h * self._r)), interpolation=cv2.INTER_AREA)
        return self._small

    def fix(self, M, _):
        M = M.copy()
        M[0, 0] *= self.photo.shape[1] / self._small.shape[1]
        M[1, 1] *= self.photo.shape[0] / self._small.shape[0]
        return M

    def close(self):
        if self.clip:
            self.clip.close()
            self.clip = None


def rgb(c):
    from PIL import ImageColor
    return ImageColor.getrgb(c)[:3]


def blend(frame, im, x, y, alpha=1.0):
    import numpy as np
    h, w = im.shape[:2]
    x0, y0, x1, y1 = max(0, x), max(0, y), min(W, x + w), min(H, y + h)
    if x1 <= x0 or y1 <= y0:
        return
    src = im[y0 - y:y1 - y, x0 - x:x1 - x]
    a = (src[..., 3:].astype(np.uint16) * int(alpha * 256)) >> 8
    dst = frame[y0:y1, x0:x1]
    dst[:] = ((src[..., :3] * a + dst * (255 - a) + 127) // 255).astype(np.uint8)


# ---------------------------------------------------------------- the edit

TYPES = {"title": ["text"], "bullets": ["items"], "price": ["price"], "compare": ["before", "after"],
         "image": ["file"], "clip": ["file"], "overlay": ["file"], "cta": ["text"]}
KEYS = {"source", "words", "fps", "framing", "focus", "segments", "brand", "captions", "scenes", "intro", "outro", "music", "voice_volume"}


class Edit:
    def __init__(self, path):
        self.base = Path(path).resolve().parent
        e = self.e = load_json(path)
        self.errors, self.warnings = [], []
        for k in set(e) - KEYS:
            self.errors.append(f"unknown field '{k}'")
        self.fps = e.get("fps", 30)
        if self.fps not in (24, 25, 30, 50, 60):
            self.errors.append("fps must be 24, 25, 30, 50 or 60")
        self.brand = {**BRAND, **(e.get("brand") or {})}
        for k in ("background", "surface", "text", "muted", "accent", "on_accent"):
            try:
                rgb(self.brand[k])
            except ValueError:
                self.errors.append(f"brand.{k} is not a colour")
        self.src = str(self.base / e["source"]) if e.get("source") else None
        if self.src and not Path(self.src).is_file():
            self.errors.append(f"source not found: {self.src}")
        self.stop()
        self.info = probe(self.src) if self.src else None
        F = lambda t: int(round(t * self.fps))
        scenes = e.get("scenes") or []
        # segments: [source start frame, source end frame, output start frame]
        self.segs, pos = [], 0
        self.intro, self.outro = e.get("intro"), e.get("outro")
        if self.intro:
            pos = F(self.intro.get("duration", 2))
        self.body0 = pos
        if self.src:
            last = 0
            for s, t in e.get("segments") or [[0, self.info["duration"]]]:
                if not 0 <= s < t:
                    self.errors.append(f"segment {[s, t]} is not a valid range"); continue
                if s < last - .001:
                    self.errors.append(f"segment {[s, t]} overlaps or goes backwards")
                if t > self.info["duration"] + .1:
                    self.errors.append(f"segment {[s, t]} ends after the source ({self.info['duration']:.2f}s)")
                last = t
                if F(t) > F(s):
                    self.segs.append((F(s), F(t), pos)); pos += F(t) - F(s)
        else:
            pos += F(max([s.get("end", 0) for s in scenes] or [0]))
        self.body1 = pos
        self.total = pos + (F(self.outro.get("duration", 3)) if self.outro else 0)
        if self.total <= 0:
            self.errors.append("nothing to render")
        self.words = []
        if e.get("words"):
            d = load_json(self.base / e["words"])
            if d.get("status") != "reviewed":
                self.warnings.append("words are still a draft: correct the text, then set \"status\": \"reviewed\"")
            for w in d["words"]:
                m = self.span(w["start"], w["end"])
                if m:
                    self.words.append((w["text"], *m))
        self.cap = {"style": "box", "size": 78, "y": .72, "max_words": 4, **(e.get("captions") or {})}
        if self.cap["style"] not in ("box", "color", "plain", "none"):
            self.errors.append("captions.style must be box, color, plain or none")
        if not .15 <= self.cap["y"] <= .80:
            self.errors.append("captions.y must be 0.15 to 0.80, or the app's buttons cover it")
        self.groups = self.group() if self.cap["style"] != "none" else []
        self.plan = []
        if self.intro:
            self.plan.append(({"start": 0, "end": self.body0 / self.fps, "captions": False, **self.intro}, 0, self.body0))
        for s in scenes:
            if not isinstance(s.get("start"), (int, float)) or not isinstance(s.get("end"), (int, float)) or s["end"] <= s["start"]:
                self.errors.append(f"scene needs start < end: {json.dumps(s, ensure_ascii=False)[:90]}"); continue
            m = self.span(s["start"], s["end"]) if self.src else (F(s["start"]) + self.body0, F(s["end"]) + self.body0)
            if not m:
                self.errors.append(f"scene at {s['start']}s falls entirely in a removed part"); continue
            self.plan.append((s, *m))
        if self.outro:
            self.plan.append(({"start": 0, "end": (self.total - self.body1) / self.fps, "captions": False, **self.outro}, self.body1, self.total))
        self.plan.sort(key=lambda p: p[1])
        for i, (s, a, b) in enumerate(self.plan):
            self.check_scene(s, a, b)
            if i and a < self.plan[i - 1][2]:
                self.errors.append(f"scenes overlap at {a / self.fps:.2f}s of the output")
        self.music = e.get("music")
        if self.music and not (self.base / self.music.get("file", "?")).is_file():
            self.errors.append("music file not found")
        if self.info and self.info.get("hdr") and not has_filter("zscale"):
            self.warnings.append("HDR source, and this ffmpeg cannot convert it: see references/setup.md")
        if self.src and not self.info["audio"]:
            self.warnings.append("the source has no sound")
        self.stop()

    def stop(self):
        if self.errors:
            die("\n  - ".join(["the edit has problems:"] + self.errors))

    def check_scene(self, s, a, b):
        t, sec = s.get("type"), (b - a) / self.fps
        where = f"scene '{t}' at {a / self.fps:.2f}s"
        if t not in TYPES:
            self.errors.append(f"{where}: type must be one of {', '.join(TYPES)}"); return
        for k in TYPES[t]:
            if not s.get(k):
                self.errors.append(f"{where}: missing '{k}'")
        for k in ("file", "image"):
            if s.get(k) and not (self.base / s[k]).is_file():
                self.errors.append(f"{where}: file not found: {s[k]}")
        if t in ("clip", "overlay") and s.get("file") and (self.base / s["file"]).is_file():
            left = probe(str(self.base / s["file"]))["duration"] - s.get("from", 0)
            if left < sec - .05:
                self.warnings.append(f"{where}: the clip has only {max(0, left):.1f}s for a {sec:.1f}s scene; its last frame will freeze")
        words = sum(len(str(x).split()) for k in ("text", "title", "kicker", "sub", "name", "price", "note", "before", "after", "button", "caption")
                    for x in [s.get(k) or ""]) + sum(len(x.split()) for x in s.get("items", []))
        if words and sec < .6 + words / 3.5:
            self.warnings.append(f"{where}: {words} words in {sec:.1f}s is too fast to read (needs about {.6 + words / 3.5:.1f}s)")

    def span(self, s, e):
        """Source seconds -> output frames, across cuts. None when the whole range was removed."""
        fs, fe = s * self.fps, e * self.fps
        hit = [(max(fs, a), min(fe, b), a, o) for a, b, o in self.segs if min(fe, b) - max(fs, a) > .5]
        if not hit:
            return None
        a, b = round(hit[0][3] + hit[0][0] - hit[0][2]), round(hit[-1][3] + hit[-1][1] - hit[-1][2])
        return (a, max(b, a + 1))

    def group(self):
        out, cur = [], []
        for w in self.words:
            if cur and (len(cur) >= self.cap["max_words"] or w[1] - cur[-1][2] > .6 * self.fps
                        or cur[-1][0][-1] in ".!?؟،,:؛…" or sum(len(x[0]) + 1 for x in cur) + len(w[0]) > 28):
                out.append(cur); cur = []
            cur.append(w)
        if cur:
            out.append(cur)
        res = []
        for i, g in enumerate(out):
            nxt = out[i + 1][0][1] if i + 1 < len(out) else self.body1
            res.append((g[0][1], min(nxt, g[-1][2] + int(.35 * self.fps)), g))
        return res

    # -- picture

    def frames(self, only=None):
        """Yield finished output frames, all of them or just the listed indices."""
        import numpy as np
        bold, _ = fonts_of(self.brand, self.base)
        scenes = [Scene(s, a, b, self.fps, self.brand, self.base, bool(self.groups)) for s, a, b in self.plan]
        bg = np.empty((H, W, 3), np.uint8); bg[:] = rgb(self.brand["background"])
        sprites, reader, rseg, rnext = {}, None, None, None
        for i in (range(self.total) if only is None else only):
            sc = next((s for s in scenes if s.a <= i < s.b), None)
            seg = next((s for s in self.segs if s[2] <= i < s[2] + s[1] - s[0]), None)
            frame = None
            if seg and self.info["video"] and (only is None or not sc or sc.mode == "panel"):
                if seg != rseg or rnext != i:
                    if reader:
                        reader.close()
                    off = i - seg[2]
                    reader = Frames(self.src, (seg[0] + off) / self.fps, seg[1] - seg[0] - off, self.fps,
                                    self.e.get("framing", "fill"), self.e.get("focus", [.5, .5]))
                frame = reader.read(); rseg, rnext = seg, i + 1
            if frame is None:
                frame = bg.copy()
            if sc:
                frame = sc.draw(frame, i)
                if i == sc.b - 1:
                    sc.close()
            if not sc or sc.shows_captions:
                g = next((g for g in self.groups if g[0] <= i < g[1]), None)
                if g:
                    act = max([k for k, w in enumerate(g[2]) if w[1] <= i], default=0)
                    key = (g[0], act)
                    if key not in sprites:
                        sprites = {key: np.asarray(text_image([w[0] for w in g[2]], bold, self.cap["size"], self.cap.get("color", "#FFFFFF"),
                                                              W - 2 * SAFE_X, stroke=7, active=act, style=self.cap["style"], brand=self.brand, max_lines=2))}
                    im = sprites[key]
                    blend(frame, im, (W - im.shape[1]) // 2, int(H * self.cap["y"]) - im.shape[0] // 2)
            yield frame
        if reader:
            reader.close()
        for s in scenes:
            s.close()

    # -- sound

    def audio(self, out):
        import numpy as np
        per = SR // self.fps
        n = self.total * per
        voice = np.zeros((n, 2), np.float32)
        has = self.src and self.info["audio"]
        if has:
            x, fade = read_audio(self.src), int(SR * .008)
            for a, b, o in self.segs:
                c = x[a * per:b * per].copy()
                if len(c) > 2 * fade:
                    r = np.linspace(0, 1, fade, dtype=np.float32)[:, None]
                    c[:fade] *= r; c[-fade:] *= r[::-1]
                voice[o * per:o * per + len(c)] = c
        for s, a, b in self.plan:                              # a clip's own sound, only when asked
            if s["type"] in ("clip", "overlay") and s.get("sound") and probe(str(self.base / s["file"]))["audio"]:
                c = read_audio(str(self.base / s["file"]))[int(s.get("from", 0) * SR):][:(b - a) * per]
                voice[a * per:a * per + len(c)] += c * float(s["sound"])
        voice *= float(self.e.get("voice_volume", 1))
        mix = voice
        if self.music:
            m = read_audio(str(self.base / self.music["file"]))[int(self.music.get("from", 0) * SR):]
            if not len(m):
                die("the music file is empty after 'from'")
            m = np.tile(m, (n // len(m) + 1, 1))[:n]
            m *= .1 / (np.sqrt((m ** 2).mean()) + 1e-6)         # same level whatever the file
            m *= 10 ** (float(self.music.get("db", -6)) / 20)
            k = SR // 20                                        # duck under speech, 50 ms steps, smoothed
            env = np.abs(voice).max(1)
            env = env[:n // k * k].reshape(-1, k).max(1)
            on, lvl, g = env > max(.02, .12 * np.percentile(env, 95)), [], 1.0
            hold = 0
            for q in on:
                hold = 8 if q else hold - 1
                target = .32 if hold > 0 else 1.0
                g += (target - g) * (.5 if target < g else .12)
                lvl.append(g)
            m *= np.interp(np.arange(n), np.arange(len(lvl)) * k, lvl)[:, None].astype(np.float32)
            f = min(n, int(SR * 1.2)); m[-f:] *= np.linspace(1, 0, f, dtype=np.float32)[:, None]
            mix = voice + m
        peak = np.abs(mix).max()
        if peak < 1e-4:
            return False
        if peak > .99:
            mix = mix / peak * .99
        raw = str(out) + ".raw.wav"
        with wave.open(raw, "wb") as w:
            w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
            w.writeframes((mix * 32767).astype(np.int16).tobytes())
        L = "loudnorm=I=-14:TP=-1.5:LRA=11"
        log = run(["ffmpeg", "-hide_banner", "-i", raw, "-af", L + ":print_format=json", "-f", "null", "-"]).stderr.decode()
        d = json.loads(log[log.rindex("{"):log.rindex("}") + 1])
        if "inf" not in d["input_i"]:
            L += (f":measured_I={d['input_i']}:measured_TP={d['input_tp']}:measured_LRA={d['input_lra']}"
                  f":measured_thresh={d['input_thresh']}:offset={d['target_offset']}:linear=true")
        run(["ffmpeg", "-y", "-v", "error", "-i", raw, "-af", L, "-ar", SR, out])
        return True


def cmd_check(a):
    e = Edit(a.edit)
    print(f"OK  {e.total / e.fps:.2f}s, {len(e.segs)} segments, {len(e.plan)} scenes, {len(e.groups)} caption groups")
    for s, x, y in e.plan:
        print(f"  {x / e.fps:6.2f}-{y / e.fps:6.2f}  {s['type']}")
    for w in e.warnings:
        print("WARNING:", w)


def cmd_still(a):
    from PIL import Image
    e = Edit(a.edit)
    for t in a.at:
        i = min(e.total - 1, max(0, int(t * e.fps)))
        f = list(e.frames([i]))[0]
        p = Path(a.output)
        p = p if len(a.at) == 1 else p.with_name(f"{p.stem}_{t:g}{p.suffix}")
        Image.fromarray(f).save(p); print(p)


def cmd_render(a):
    e = Edit(a.edit)
    out = Path(a.output)
    if e.src and out.resolve() == Path(e.src).resolve():
        die("the output would overwrite the source")
    out.parent.mkdir(parents=True, exist_ok=True)
    for w in e.warnings:
        print("WARNING:", w)
    with tempfile.TemporaryDirectory() as tmp:
        wav, part = Path(tmp) / "a.wav", out.with_name(out.stem + ".part.mp4")
        snd = e.audio(wav)
        vf = ("scale=540:960," if a.draft else "") + "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p"
        cmd = ["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", e.fps, "-i", "-"]
        cmd += ["-i", wav, "-c:a", "aac", "-b:a", "192k"] if snd else []
        cmd += ["-vf", vf, "-c:v", "libx264", "-preset", "veryfast" if a.draft else "medium", "-crf", 26 if a.draft else 18,
                "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-movflags", "+faststart", part]
        p = subprocess.Popen([str(c) for c in cmd], stdin=subprocess.PIPE)
        try:
            for i, f in enumerate(e.frames()):
                p.stdin.write(f.tobytes())
                if i and i % (e.fps * 10) == 0:
                    print(f"  {i / e.fps:.0f}/{e.total / e.fps:.0f}s", flush=True)
            p.stdin.close()
        except BrokenPipeError:
            pass
        if p.wait():
            die("encoding failed")
        os.replace(part, out)
    print(f"{out}  {e.total / e.fps:.2f}s" + ("" if snd else "  (no sound)"))


def cmd_probe(a):
    print(json.dumps(probe(a.source), indent=1))


def cmd_qa(a):
    import numpy as np
    from PIL import Image, ImageDraw
    i = probe(a.video)
    print(f"{i['width']}x{i['height']}  {i['fps']} fps  {i['duration']:.2f}s  {Path(a.video).stat().st_size / 1e6:.1f} MB")
    bad = [] if i["width"] * 16 == i["height"] * 9 else ["not 9:16"]
    if i["audio"]:
        log = run(["ffmpeg", "-hide_banner", "-nostats", "-i", a.video, "-af", "ebur128=peak=true", "-vn", "-f", "null", "-"]).stderr.decode()
        s = log[log.rindex("Summary:"):]
        lufs, tp = (float(re.search(rf"{k}:\s+(-?(?:inf|[\d.]+))", s)[1]) for k in ("I", "Peak"))
        print(f"loudness {lufs} LUFS, true peak {tp} dBTP")
        if lufs <= -69: bad.append("the sound track is silent")
        else:
            if abs(lufs + 14) > 1.5: bad.append("loudness is far from -14 LUFS")
            if tp > -.5: bad.append("peak too high")
    else:
        bad.append("no sound")
    log = run(["ffmpeg", "-hide_banner", "-nostats", "-i", a.video, "-vf", "blackdetect=d=0.2:pix_th=0.05", "-an", "-f", "null", "-"]).stderr.decode()
    bad += [f"black picture {s}s-{e}s" for s, e in re.findall(r"black_start:([\d.]+) black_end:([\d.]+)", log)]
    n, cols, tw, th = 15, 5, 270, 480
    sheet = Image.new("RGB", (cols * tw, n // cols * th))
    for k in range(n):
        t = i["duration"] * (k + .5) / n
        raw = run(["ffmpeg", "-v", "error", "-ss", f"{t:.3f}", "-i", a.video, "-frames:v", 1, "-vf", f"scale={tw}:{th}", "-pix_fmt", "rgb24", "-f", "rawvideo", "-"]).stdout
        if len(raw) != tw * th * 3:                            # the sound can outlast the picture
            continue
        im = Image.frombytes("RGB", (tw, th), raw)
        ImageDraw.Draw(im).text((8, 6), f"{t:.1f}s", fill="white", stroke_width=2, stroke_fill="black", font_size=22)
        sheet.paste(im, (k % cols * tw, k // cols * th))
    out = a.output or str(Path(a.video).with_suffix("")) + "_sheet.jpg"
    sheet.save(out, quality=88)
    print("contact sheet:", out)
    print("\n".join("PROBLEM: " + b for b in bad) or "no measured problems")


def cmd_doctor(_):
    ok = True
    def line(name, good, fix, needed=True):
        nonlocal ok
        ok &= good or not needed
        print(f"{'ok     ' if good else 'MISSING' if needed else 'optional'} {name}" + ("" if good else f"  ->  {fix}"))
    def mod(m):
        try:
            __import__(m); return True
        except Exception:
            return False
    mac, win = platform.system() == "Darwin", os.name == "nt"
    fix = lambda b, w, l: b if mac else w if win else l
    pip = "run: reel.py setup"
    print(platform.system(), platform.machine(), "Python", platform.python_version())
    ff = bool(shutil.which("ffmpeg") and shutil.which("ffprobe"))
    line("ffmpeg", ff, fix("brew install ffmpeg", "winget install Gyan.FFmpeg", "install ffmpeg"))
    for m, p in (("PIL", "pillow"), ("numpy", "numpy"), ("cv2", "opencv-python-headless")):
        line(p, mod(m), pip)
    if mod("PIL"):
        line("Arabic shaping", raqm() or (mod("arabic_reshaper") and mod("bidi")), pip)
    line("speech to text", mod("mlx_whisper") or mod("faster_whisper"),
         pip, False)
    line("yt-dlp", mod("yt_dlp"), pip, False)
    line("Node.js 22.19 or newer (animations)", node_ok(), fix("brew install node", "winget install OpenJS.NodeJS.LTS", "install Node.js 22+"), False)
    if ff:
        line("HDR conversion (iPhone HDR video)", has_filter("zscale"), "see references/setup.md", False)
    print("READY" if ok else "NOT READY")
    sys.exit(0 if ok else 1)


def node_ok():
    try:
        v = subprocess.run(["node", "--version"], capture_output=True, text=True).stdout.strip().lstrip("v").split(".")
        return (int(v[0]), int(v[1])) >= (22, 19)
    except (OSError, ValueError, IndexError):
        return False


# ---------------------------------------------------------------- setup, animation, download

def cmd_setup(_):
    import venv
    if sys.version_info < (3, 10):
        die("Python 3.10 or newer is needed")
    if not VENV_PY.exists():
        venv.create(VENV, with_pip=True)
    arm_mac = platform.system() == "Darwin" and platform.machine() == "arm64"
    pk = ["pillow", "numpy", "opencv-python-headless", "arabic-reshaper", "python-bidi", "yt-dlp",
          "mlx-whisper" if arm_mac else "faster-whisper"]
    if subprocess.run([str(VENV_PY), "-m", "pip", "install", "--upgrade", *pk]).returncode:
        die("a package could not be installed; see the lines above and references/setup.md")
    print(f"installed in {VENV}. reel.py uses it by itself from now on.")
    sys.exit(subprocess.run([str(VENV_PY), str(Path(__file__).resolve()), "doctor"]).returncode)


def cmd_motion_new(a):
    d = Path(a.dir)
    if d.exists() and any(d.iterdir()):
        die(f"{d} is not empty")
    shutil.copytree(MOTION / a.engine, d, dirs_exist_ok=True)
    shutil.copy(MOTION / "data.json", d / "data.json")
    fonts = d / ("public" if a.engine == "remotion" else "assets") / "fonts"
    fonts.mkdir(parents=True, exist_ok=True)
    for f in FONTS.iterdir():
        shutil.copy(f, fonts / f.name)
    print(f"{d}: edit data.json, then: reel.py motion render {d} -o clip.mov")


def cmd_motion_render(a):
    d, out = Path(a.dir).resolve(), Path(a.output).resolve()
    deps = load_json(d / "package.json").get("dependencies", {})
    engine = "hyperframes" if "hyperframes" in deps else "remotion" if "remotion" in deps else die("this is not an animation project")
    if not node_ok():
        die("animations need Node.js 22.19 or newer; see references/setup.md")
    if out.suffix not in (".mov", ".mp4"):
        die("the output must be .mov (keeps transparency) or .mp4")
    data = load_json(a.data or d / "data.json")
    dur = data.get("duration")
    if not isinstance(dur, (int, float)) or not 0 < dur <= 120:
        die("data.duration must be a number of seconds up to 120")
    if out.suffix == ".mp4":
        data["transparent"] = False
    env = {**os.environ, "HYPERFRAMES_NO_TELEMETRY": "1", "DO_NOT_TRACK": "1", "HYPERFRAMES_NO_UPDATE_CHECK": "1", "HYPERFRAMES_SKIP_SKILLS": "1"}
    if not (d / "node_modules").is_dir():
        print("installing the animation engine (first time only)...", flush=True)
        if subprocess.run([shutil.which("npm") or die("npm not found"), "install", "--no-audit", "--no-fund"], cwd=d, env=env).returncode:
            die("npm install failed")
    out.parent.mkdir(parents=True, exist_ok=True)
    fps, chrome = data.get("fps", 30), os.environ.get("REEL_CHROME")
    if engine == "hyperframes":
        (d / "data.js").write_text("window.DATA = " + json.dumps(data, ensure_ascii=False).replace("</", "<\\/") + ";\n", "utf8")
        page = (d / "index.html").read_text("utf8")
        page, n = re.subn(r'(data-composition-id="[^"]*"[^>]*?data-duration=")[^"]*', lambda m: m[1] + f"{dur:g}", page, count=1)
        if not n:
            die("index.html has no root with data-composition-id followed by data-duration")
        (d / "index.html").write_text(page, "utf8")
        if chrome:
            env["HYPERFRAMES_BROWSER_PATH"] = chrome
        cmd = ["node", d / "node_modules/hyperframes/bin/hyperframes.mjs", "render", d, "-o", out, "--format", out.suffix[1:], "--fps", fps, "--quiet"]
    else:
        props = d / ".props.json"
        save_json(props, data)
        cmd = ["node", d / "node_modules/@remotion/cli/remotion-cli.js", "render", "src/index.jsx", "Motion", out, f"--props={props}", "--log=error"]
        cmd += (["--codec=prores", "--prores-profile=4444", "--pixel-format=yuva444p10le", "--image-format=png"] if out.suffix == ".mov"
                else ["--codec=h264", "--crf=16"])
        if chrome:
            cmd += [f"--browser-executable={chrome}", "--chrome-mode=chrome-for-testing"]
    if subprocess.run([str(c) for c in cmd], cwd=d, env=env).returncode or not out.is_file():
        die(f"{engine} could not render; see the lines above")
    i = probe(str(out))
    print(f"{out}  {i['width']}x{i['height']}  {i['duration']:.2f}s")


def cmd_fetch(a):
    if len(a.rights.split()) < 2:
        die('--rights must say why this video may be used, for example "my own video" or "supplier gave written permission"')
    try:
        import yt_dlp
    except ImportError:
        die("yt-dlp is not installed; run: reel.py setup")
    out = Path(a.output)
    if out.suffix != ".mp4":
        die("the output must end in .mp4")
    if out.exists():
        die(f"{out} already exists")
    out.parent.mkdir(parents=True, exist_ok=True)
    opts = {"outtmpl": str(out.with_suffix("")).replace("%", "%%") + ".%(ext)s", "noplaylist": True, "merge_output_format": "mp4",
            "format": "bv*[ext=mp4]+ba[ext=m4a]/b[ext=mp4]/bv*+ba/b", "quiet": True, "noprogress": True,
            "postprocessors": [{"key": "FFmpegVideoRemuxer", "preferedformat": "mp4"}]}
    try:
        with yt_dlp.YoutubeDL(opts) as y:
            info = y.extract_info(a.url)
    except yt_dlp.utils.DownloadError as e:
        die(f"download failed: {e}")
    if not out.is_file():
        die("the download did not produce an MP4")
    log = out.parent / "sources.json"
    items = load_json(log) if log.is_file() else []
    items.append({"file": out.name, "url": a.url, "title": info.get("title"), "by": info.get("uploader"), "rights": a.rights})
    save_json(log, items)
    print(f"{out}  (source and rights noted in {log.name})")


def main():
    for f in (sys.stdout, sys.stderr):                         # Windows consoles are not UTF-8 by default
        f.reconfigure(encoding="utf-8", errors="replace")
    if VENV_PY.is_file() and Path(sys.prefix).resolve() != VENV.resolve() and sys.argv[1:2] != ["setup"]:
        sys.exit(subprocess.run([str(VENV_PY), str(Path(__file__).resolve()), *sys.argv[1:]]).returncode)
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    def add(name, fn, *args):
        c = sub.add_parser(name); c.set_defaults(fn=fn)
        for flags, kw in args:
            c.add_argument(*flags, **kw)
    o = lambda *f, **kw: (f, kw)
    out = o("-o", "--output", required=True)
    add("doctor", cmd_doctor)
    add("probe", cmd_probe, o("source"))
    add("words", cmd_words, o("source"), out, o("--lang", default="dz", help="dz (Algerian darija), ar, fr, en, auto"), o("--prompt"), o("--model"), o("--device", default="cpu", help="cuda with an NVIDIA card"), o("--srt"), o("--script"))
    add("draft", cmd_draft, o("source"), out, o("--words"), o("--pause", type=float, default=.45), o("--keep", type=float, default=.18),
        o("--no-cut", action="store_true"))
    add("darija", cmd_darija, o("files", nargs="+"))
    add("check", cmd_check, o("edit"))
    add("still", cmd_still, o("edit"), out, o("--at", type=float, action="append", required=True))
    add("render", cmd_render, o("edit"), out, o("--draft", action="store_true"))
    add("qa", cmd_qa, o("video"), o("-o", "--output"))
    add("setup", cmd_setup)
    add("fetch", cmd_fetch, o("url"), out, o("--rights", required=True))
    m = sub.add_parser("motion").add_subparsers(dest="what", required=True)
    c = m.add_parser("new"); c.set_defaults(fn=cmd_motion_new)
    c.add_argument("dir"); c.add_argument("--engine", choices=["hyperframes", "remotion"], default="hyperframes")
    c = m.add_parser("render"); c.set_defaults(fn=cmd_motion_render)
    c.add_argument("dir"); c.add_argument("--data"); c.add_argument("-o", "--output", required=True)
    a = p.parse_args()
    a.fn(a)


if __name__ == "__main__":
    main()
