#!/usr/bin/env python3
"""Check for frontend_feature. Usage: python3 check.py <workspace_dir>

Loads a temp copy of the workspace index.html over file:// in headless Chromium (Playwright through
the interpreter in env var PW_PYTHON) and checks behaviour only: which product names are visible, in
which order, the page background colour, and console errors.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

DEFAULT_PW = sys.executable  # set PW_PYTHON to an interpreter that has Playwright if this one does not

CHECK_NAMES = ["page_loads_all_items", "search_filters", "category_filters", "filters_combine",
               "sort_price", "dark_toggle_changes_bg", "dark_persists_reload", "no_console_errors"]

DRIVER = r'''
import json, sys
from playwright.sync_api import sync_playwright

URL = sys.argv[1]
PRODUCTS = [
    ("Standing Desk", "Furniture", 349.0), ("Desk Lamp", "Electronics", 39.9),
    ("Ergonomic Chair", "Furniture", 219.5), ("Mechanical Keyboard", "Electronics", 89.0),
    ("Wireless Mouse", "Electronics", 24.99), ("Notebook A5", "Stationery", 4.5),
    ("Gel Pen Set", "Stationery", 7.25), ("Desk Organizer", "Stationery", 15.75),
    ("French Press", "Kitchen", 27.0), ("Coffee Grinder", "Kitchen", 45.5),
    ("Ceramic Mug", "Kitchen", 9.9), ("Electric Kettle", "Kitchen", 32.0),
    ("Monitor Arm", "Furniture", 64.0), ("Bookshelf", "Furniture", 129.0),
    ("USB-C Hub", "Electronics", 34.5), ("Webcam HD", "Electronics", 59.0),
    ("Sticky Notes", "Stationery", 3.2), ("Whiteboard", "Stationery", 42.0),
    ("Water Bottle", "Kitchen", 12.5), ("Footrest", "Furniture", 29.5),
]
NAMES = [p[0] for p in PRODUCTS]

# Visible product names in page order. innerText leaves out text that is not rendered.
VISIBLE_JS = """(names) => {
  const text = document.body.innerText.toLowerCase();
  const found = [];
  for (const n of names) {
    const i = text.indexOf(n.toLowerCase());
    if (i !== -1) found.push([i, n]);
  }
  found.sort((a, b) => a[0] - b[0]);
  return found.map(f => f[1]);
}"""

# Effective page background: first non-transparent background from the top-left corner upward.
BG_JS = """() => {
  let el = document.elementFromPoint(2, 2) || document.body;
  while (el) {
    const c = getComputedStyle(el).backgroundColor;
    const m = c.match(/rgba?\\(([^)]+)\\)/);
    if (m) {
      const p = m[1].split(/[ ,\\/]+/).filter(Boolean).map(Number);
      const a = p.length > 3 ? p[3] : 1;
      if (a > 0.5) return [p[0], p[1], p[2]];
    }
    el = el.parentElement;
  }
  return [255, 255, 255];
}"""

checks = {}
notes = []
errors = []


def lum(c):
    return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]


def visible(page):
    return page.evaluate(VISIBLE_JS, NAMES)


def wait_visible(page, expected, ordered=False, timeout=4000):
    """Poll until the visible names match (set or exact order). Returns (ok, last_seen)."""
    waited = 0
    seen = visible(page)
    while waited <= timeout:
        seen = visible(page)
        if (seen == expected) if ordered else (sorted(seen) == sorted(expected)):
            return True, seen
        page.wait_for_timeout(100)
        waited += 100
    return False, seen


def settled_bg(page):
    """Background colour after transitions end (two equal samples 250 ms apart)."""
    last = page.evaluate(BG_JS)
    for _ in range(12):
        page.wait_for_timeout(250)
        cur = page.evaluate(BG_JS)
        if cur == last:
            return cur
        last = cur
    return last


def pick_option(page, selector, wanted):
    """Select the option whose value or label equals `wanted` (case-insensitive)."""
    value = page.evaluate(
        """([sel, wanted]) => {
          const s = document.querySelector(sel);
          if (!s) return null;
          for (const o of s.options) {
            if (o.value.trim().toLowerCase() === wanted || o.textContent.trim().toLowerCase() === wanted) return o.value;
          }
          return null;
        }""", [selector, wanted.lower()])
    if value is None:
        raise RuntimeError("no option %r in %s" % (wanted, selector))
    page.select_option(selector, value=value)


def new_page(browser):
    ctx = browser.new_context(viewport={"width": 1100, "height": 900})
    page = ctx.new_page()
    page.set_default_timeout(5000)
    page.on("console", lambda m: errors.append("console: " + m.text[:200]) if m.type == "error" else None)
    page.on("pageerror", lambda e: errors.append("pageerror: " + str(e)[:200]))
    page.goto(URL)
    page.wait_for_load_state("load")
    return ctx, page


def run(name, fn, browser):
    ctx = None
    try:
        ctx, page = new_page(browser)
        checks[name] = bool(fn(page))
    except Exception as exc:  # a missing element, a timeout, ...
        checks[name] = False
        notes.append("%s: %s" % (name, str(exc).splitlines()[0][:160]))
    finally:
        if ctx is not None:
            ctx.close()


def c_loads(page):
    ok, seen = wait_visible(page, NAMES)
    if not ok:
        notes.append("load: %d of 20 products visible" % len(seen))
    return ok


def c_search(page):
    wait_visible(page, NAMES)
    page.click("#search")
    page.keyboard.type("desk", delay=40)   # no Enter, no blur: must filter as you type
    expected = [n for n in NAMES if "desk" in n.lower()]
    ok, seen = wait_visible(page, expected)
    if not ok:
        notes.append("search 'desk': saw %s" % seen)
        return False
    page.fill("#search", "")
    ok2, seen2 = wait_visible(page, NAMES)
    if not ok2:
        notes.append("clearing the search did not bring all products back (%d visible)" % len(seen2))
    return ok2


def c_category(page):
    wait_visible(page, NAMES)
    pick_option(page, "#category", "Kitchen")
    expected = [p[0] for p in PRODUCTS if p[1] == "Kitchen"]
    ok, seen = wait_visible(page, expected)
    if not ok:
        notes.append("category Kitchen: saw %s" % seen)
    return ok


def c_combine(page):
    wait_visible(page, NAMES)
    pick_option(page, "#category", "Furniture")
    page.click("#search")
    page.keyboard.type("desk", delay=40)
    ok, seen = wait_visible(page, ["Standing Desk"])
    if not ok:
        notes.append("Furniture + 'desk': saw %s" % seen)
    return ok


def c_sort(page):
    wait_visible(page, NAMES)
    asc = [p[0] for p in sorted(PRODUCTS, key=lambda p: p[2])]
    page.select_option("#sort", value="asc")
    ok, seen = wait_visible(page, asc, ordered=True)
    if not ok:
        notes.append("sort asc: first items %s" % seen[:4])
        return False
    page.select_option("#sort", value="desc")
    ok, seen = wait_visible(page, asc[::-1], ordered=True)
    if not ok:
        notes.append("sort desc: first items %s" % seen[:4])
        return False
    pick_option(page, "#category", "Kitchen")
    kitchen = [p[0] for p in sorted(PRODUCTS, key=lambda p: -p[2]) if p[1] == "Kitchen"]
    ok, seen = wait_visible(page, kitchen, ordered=True)
    if not ok:
        notes.append("sort desc + Kitchen: saw %s" % seen)
    return ok


def c_dark(page):
    wait_visible(page, NAMES)
    light = settled_bg(page)
    page.click("#theme-toggle")
    dark = settled_bg(page)
    changed = dark != light and lum(dark) < lum(light) - 40
    checks["dark_toggle_changes_bg"] = changed
    if not changed:
        notes.append("theme toggle: background %s -> %s" % (light, dark))
        return False
    page.reload()
    page.wait_for_load_state("load")
    after = settled_bg(page)
    still_dark = lum(after) < lum(light) - 40
    all_ok, _ = wait_visible(page, NAMES)
    page.click("#theme-toggle")
    back = settled_bg(page)
    page.reload()
    page.wait_for_load_state("load")
    back2 = settled_bg(page)
    light_again = abs(lum(back) - lum(light)) < 20 and abs(lum(back2) - lum(light)) < 20
    if not (still_dark and light_again and all_ok):
        notes.append("theme after reload: light %s, dark %s, reloaded %s, toggled back %s, reloaded %s"
                     % (light, dark, after, back, back2))
    return still_dark and light_again and all_ok


with sync_playwright() as p:
    browser = p.chromium.launch()
    run("page_loads_all_items", c_loads, browser)
    run("search_filters", c_search, browser)
    run("category_filters", c_category, browser)
    run("filters_combine", c_combine, browser)
    run("sort_price", c_sort, browser)
    checks["dark_toggle_changes_bg"] = False
    run("dark_persists_reload", c_dark, browser)
    browser.close()

checks["no_console_errors"] = not errors
if errors:
    notes.append("; ".join(sorted(set(errors))[:3]))
print(json.dumps({"checks": checks, "notes": "; ".join(notes)}))
'''


def finish(checks, notes):
    for name in CHECK_NAMES:
        checks.setdefault(name, False)
    ok = all(checks[name] for name in CHECK_NAMES)
    print(json.dumps({"pass": ok, "checks": checks, "notes": notes}))
    sys.exit(0 if ok else 1)


def main():
    if len(sys.argv) != 2:
        print(json.dumps({"pass": False, "checks": {}, "notes": "usage: check.py <workspace_dir>"}))
        sys.exit(1)
    workspace = Path(sys.argv[1]).resolve()
    if not (workspace / "index.html").is_file():
        finish({}, "index.html not found in workspace")
    pw_python = os.environ.get("PW_PYTHON", DEFAULT_PW)
    if not Path(pw_python).exists():
        finish({}, "Playwright interpreter not found: %s (set PW_PYTHON)" % pw_python)

    tmp = Path(tempfile.mkdtemp(prefix="check_frontend_"))
    try:
        site = tmp / "site"
        shutil.copytree(workspace, site, ignore=shutil.ignore_patterns(".git", "node_modules"))
        driver = tmp / "driver.py"
        driver.write_text(DRIVER)
        try:
            proc = subprocess.run([pw_python, str(driver), (site / "index.html").as_uri()],
                                  capture_output=True, text=True, timeout=240, cwd=str(tmp))
        except subprocess.TimeoutExpired:
            finish({}, "browser driver timed out")
        lines = [ln for ln in proc.stdout.splitlines() if ln.startswith("{")]
        if not lines:
            finish({}, "browser driver failed: " + (proc.stderr.strip().splitlines() or ["no output"])[-1][:300])
        result = json.loads(lines[-1])
        finish(result["checks"], result["notes"])
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
