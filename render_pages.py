#!/usr/bin/env python3
"""Render every generated page in headless Chrome: desktop + phone screenshots,
console errors, and static facts (size, external URLs). Writes pages/<engine>/render.json."""
import json, re, subprocess, sys, tempfile
from pathlib import Path
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
HERE = Path(__file__).resolve().parent

def shot(html, png, w, h):
    with tempfile.TemporaryDirectory() as prof:
        p = subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--hide-scrollbars", f"--user-data-dir={prof}", f"--window-size={w},{h}",
                            "--virtual-time-budget=6000", "--enable-logging=stderr", "--v=0", "--no-first-run", "--disable-extensions",
                            "--host-resolver-rules=MAP * ~NOTFOUND", f"--screenshot={png}", html.resolve().as_uri()],
                           capture_output=True, text=True, timeout=120)
    errs = []
    for line in p.stderr.splitlines():
        m = re.search(r'CONSOLE:\d+\] "(.*)", source:', line)
        if m and ("Uncaught" in m.group(1) or "Error" in m.group(1) or "ERR_" in m.group(1)): errs.append(m.group(1)[:200])
    return errs

def main():
    root = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / "pages"
    for eng in sorted(d for d in root.iterdir() if d.is_dir()):
        res = {}
        for html in sorted(eng.glob("*.html")):
            src = html.read_text(errors="replace")
            errs = shot(html, eng / f"{html.stem}.desktop.png", 1440, 900)
            shot(html, eng / f"{html.stem}.phone.png", 390, 844)
            ext = sorted(set(re.findall(r'(?:src|href)\s*=\s*["\'](https?://[^"\']+)', src)))
            res[html.stem] = dict(bytes=len(src), lines=src.count("\n") + 1, console_errors=sorted(set(errs)), external_urls=ext,
                                  closed=bool(re.search(r"</html>\s*$", src.strip(), re.I)), script_bytes=sum(len(s) for s in re.findall(r"<script[^>]*>(.*?)</script>", src, re.S)))
            print(eng.name, html.stem, res[html.stem]["bytes"], "errors:", len(res[html.stem]["console_errors"]), "ext:", len(ext), flush=True)
        (eng / "render.json").write_text(json.dumps(res, indent=1))

if __name__ == "__main__":
    main()
