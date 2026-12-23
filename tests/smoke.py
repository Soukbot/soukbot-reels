"""End-to-end test: python tests/smoke.py SKILL_FOLDER [--motion]. Needs ffmpeg and `reel.py setup`."""
import json, subprocess, sys, tempfile
from pathlib import Path

REEL = Path(sys.argv[1]).resolve() / "scripts" / "reel.py"


def reel(*a, ok=True):
    r = subprocess.run([sys.executable, str(REEL), *map(str, a)], capture_output=True, text=True, encoding="utf8")
    print("$ reel.py", *a, "\n" + r.stdout + r.stderr)
    assert (r.returncode == 0) == ok, f"unexpected exit code {r.returncode}"
    return r.stdout


def info(p):
    return json.loads(reel("probe", p))


with tempfile.TemporaryDirectory(prefix="reel test é ") as tmp:           # a space and an accent, on purpose
    d = Path(tmp)
    src = d / "src.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc2=s=1280x720:r=30:d=8", "-f", "lavfi", "-i",
                    "aevalsrc='if(between(t,0.5,3)+between(t,5,7.5),0.3*sin(1100*t),0.0005*random(0))':s=48000:d=8",
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", str(src)], check=True)
    (d / "s.txt").write_text("شوف العصّارة TAHAT بسعر 4200 دج، اطلبها دروك مع Soukbot MCP؟", "utf8")
    reel("words", src, "--script", d / "s.txt", "-o", d / "words.json")
    reel("draft", src, "--words", d / "words.json", "-o", d / "edit.json")
    e = json.loads((d / "edit.json").read_text("utf8"))
    assert len(e["segments"]) == 2, e["segments"]
    kept = sum(b - a for a, b in e["segments"])
    e["scenes"] = [{"type": "price", "mode": "panel", "price": "4200 دج", "start": 5.2, "end": 7.2}]
    e["outro"] = {"type": "cta", "text": "اطلبها دروك", "duration": 2}
    if "--motion" in sys.argv:
        for engine in ("hyperframes", "remotion"):
            reel("motion", "new", d / engine, "--engine", engine)
            reel("motion", "render", d / engine, "-o", d / f"{engine}.mov")
            i = info(d / f"{engine}.mov")
            assert (i["width"], i["height"]) == (1080, 1920) and abs(i["duration"] - 3) < .1, i
        e["scenes"].insert(0, {"type": "overlay", "file": "hyperframes.mov", "start": 0.5, "end": 3})
    (d / "edit.json").write_text(json.dumps(e, ensure_ascii=False), "utf8")
    assert "no foreign" in reel("darija", d / "edit.json")
    (d / "ma.txt").write_text("هاد المنتوج ديالك زوين، دابا تقدر تشريه", "utf8")
    assert "Moroccan" in reel("darija", d / "ma.txt")
    reel("check", d / "edit.json")
    reel("still", d / "edit.json", "--at", 1, "-o", d / "s.png")
    reel("render", d / "edit.json", "-o", d / "out.mp4")
    i = info(d / "out.mp4")
    assert (i["width"], i["height"], i["fps"]) == (1080, 1920, 30) and abs(i["duration"] - kept - 2) < .15, i
    assert "no measured problems" in reel("qa", d / "out.mp4")
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc2=s=1080x1920:d=1", "-f", "lavfi", "-i", "anullsrc", "-shortest", str(d / "quiet.mp4")], check=True)
    assert "silent" in reel("qa", d / "quiet.mp4")
    (d / "bad.json").write_text('{"source": "nope.mp4", "zzz": 1}', "utf8")
    reel("check", d / "bad.json", ok=False)
print("ALL PASSED")
