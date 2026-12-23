"""Builds skills/ (one folder per system) and dist/*.skill from src/ and platforms/."""
import shutil, zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SYSTEMS = {"mac": ("soukbot-reels-mac", "Mac", "python3"), "windows": ("soukbot-reels-windows", "Windows", "py")}
(ROOT / "dist").mkdir(exist_ok=True)
for key, (name, system, py) in SYSTEMS.items():
    out = ROOT / "skills" / name
    shutil.rmtree(out, ignore_errors=True)
    shutil.copytree(ROOT / "src", out, ignore=shutil.ignore_patterns("__pycache__", "node_modules", ".DS_Store"))
    shutil.copy(ROOT / "platforms" / key / "setup.md", out / "references" / "setup.md")
    guide = (out / "SKILL.md").read_text("utf8")
    for a, b in (("{{NAME}}", name), ("{{OS}}", system), ("{{PY}}", py)):
        guide = guide.replace(a, b)
    (out / "SKILL.md").write_bytes(guide.encode("utf8"))
    with zipfile.ZipFile(ROOT / "dist" / f"{name}.skill", "w", zipfile.ZIP_DEFLATED) as z:
        for f in sorted(out.rglob("*")):
            if f.is_file():
                z.write(f, f.relative_to(out.parent).as_posix())
    print("built", name)
