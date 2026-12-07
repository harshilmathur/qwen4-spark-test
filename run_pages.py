#!/usr/bin/env python3
"""Single-prompt page builds: one request per page, first answer is final.
Saves <outdir>/<engine>/<page>.html and a CSV with timing and token counts."""
import argparse, csv, json, queue, re, sys, threading
from datetime import datetime, timezone
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from providers import PROVIDERS, strip_think
from page_prompts import PAGES, RULE

def extract_html(text):
    """Outermost <!doctype|<html ... </html>. Not fence-based: a page's own JS may contain ``` marks."""
    text = strip_think(text)
    m = re.search(r"(<!doctype html.*</html>)", text, re.S | re.I) or re.search(r"(<html.*</html>)", text, re.S | re.I)
    if m: return m.group(1)
    m = re.search(r"(<!doctype html.*)", text, re.S | re.I)      # truncated answer: keep what exists
    if m: return re.sub(r"\n```\s*$", "", m.group(1))
    return None

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--provider", choices=PROVIDERS, required=True); ap.add_argument("--base-url", action="append", default=[])
    ap.add_argument("--model", required=True); ap.add_argument("--engine", required=True)
    ap.add_argument("--max-tokens", type=int, default=32000); ap.add_argument("--extra", default="{}")
    ap.add_argument("--only", default=""); ap.add_argument("--timeout", type=int, default=2400)
    ap.add_argument("--outdir", default=str(HERE / "pages")); ap.add_argument("--workers", type=int, default=1)
    a = ap.parse_args(); extra = json.loads(a.extra); sel = set(filter(None, a.only.split(",")))
    out = Path(a.outdir) / a.engine; out.mkdir(parents=True, exist_ok=True)
    jobs = queue.Queue(); [jobs.put(p) for p in PAGES if not sel or p[0] in sel]
    total = jobs.qsize(); lock = threading.Lock(); rows = []
    cols = ["ts", "engine", "model", "token_source", "page", "ok", "ttft_s", "wall_s", "in_tokens", "out_tokens", "reasoning_tokens", "decode_tok_s", "html_bytes", "detail"]
    def worker(base):
        while True:
            try: pid, prompt = jobs.get_nowait()
            except queue.Empty: return
            row = dict(ts=datetime.now(timezone.utc).isoformat(timespec="seconds"), engine=a.engine, model=a.model, token_source="usage", page=pid)
            try:
                r = PROVIDERS[a.provider](base, a.model, prompt + RULE, a.max_tokens, extra, a.timeout)
                html = extract_html(r["text"]); (out / f"{pid}.raw.txt").write_text(r["text"])
                if html: (out / f"{pid}.html").write_text(html)
                gen = (r["wall"] - (r["ttft"] or 0)) or 1e-9
                row.update(ok=int(bool(html)), ttft_s=round(r["ttft"] or 0, 3), wall_s=round(r["wall"], 2), in_tokens=r["in_tokens"], out_tokens=r["out_tokens"],
                           reasoning_tokens=r["reasoning_tokens"], decode_tok_s=round((r["out_tokens"] or 0) / gen, 1), html_bytes=len(html or ""), detail="" if html else "no html found")
            except Exception as e:
                row.update(ok=0, detail=f"ERROR {type(e).__name__}: {e}"[:300])
            with lock:
                rows.append(row); print(f"[{len(rows)}/{total}] {pid:<20} ok={row['ok']} wall={row.get('wall_s', '-')}s out={row.get('out_tokens', '-')} bytes={row.get('html_bytes', '-')} {row.get('detail', '')}", flush=True)
    bases = a.base_url or [""]
    if a.provider == "claude-cli": bases = [""] * a.workers
    th = [threading.Thread(target=worker, args=(b,)) for b in bases]; [t.start() for t in th]; [t.join() for t in th]
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S"); csvp = HERE / "results" / f"{stamp}-{a.engine}-pages.csv"
    with open(csvp, "w", newline="") as f:
        w = csv.DictWriter(f, cols); w.writeheader(); [w.writerow({k: r.get(k, "") for k in cols}) for r in sorted(rows, key=lambda r: r["page"])]
    print("csv", csvp)

if __name__ == "__main__":
    main()
