"""Builds skills/ (one folder per system) and dist/*.skill from src/ and platforms/.

  python build.py                   the Mac and Windows skills
  python build.py --mcp COMMIT      also dist/mcp/soukbot-reels, the version an MCP server serves:
                                    text only, it fetches the program from this repository at COMMIT
"""
import re, shutil, sys, zipfile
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

if "--mcp" in sys.argv:
    commit = sys.argv[sys.argv.index("--mcp") + 1]
    if not re.fullmatch(r"[0-9a-f]{40}", commit):
        sys.exit("--mcp needs the full 40-character commit")
    out = ROOT / "dist" / "mcp" / "soukbot-reels"
    shutil.rmtree(out, ignore_errors=True)
    shutil.copytree(ROOT / "src" / "references", out / "references", ignore=shutil.ignore_patterns("__pycache__", "scripts", ".DS_Store"))
    for key in SYSTEMS:
        shutil.copy(ROOT / "platforms" / key / "setup.md", out / "references" / f"setup-{key}.md")
    head = (ROOT / "platforms" / "mcp" / "head.md").read_text("utf8").replace("{{COMMIT}}", commit)
    body = (ROOT / "src" / "SKILL.md").read_text("utf8")
    body = body[body.index("## Choose the route"):]
    (out / "SKILL.md").write_bytes((head + body).encode("utf8"))
    for f in ("LICENSE", "NOTICE.md"):
        shutil.copy(ROOT / "src" / f, out / f)
    print("built", out.relative_to(ROOT))
