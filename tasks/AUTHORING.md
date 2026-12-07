# Agent task authoring brief

Goal: a small set of DAY-TO-DAY coding tasks ("vibe coding") to compare two coding agents in the same harness
(Claude Code headless, with file and shell tools, working inside a workspace folder). This is NOT an algorithm
benchmark. Each task is what a developer asks an assistant on a normal day, in loose words.

## Layout, one folder per task: `tasks/<id>/`
- `prompt.txt` : the request, 1 to 5 sentences, written as a busy developer writes (loose, no formal spec). If the
  check depends on a name (file, command, function, endpoint, flag), the prompt MUST say that name in natural words.
  Do not mention tests the agent cannot see.
- `seed/` : the starting workspace (may be empty for a from-scratch task; then put a `.keep` file). Realistic small
  code: 2 to 8 files, 100 to 500 lines total. Visible tests inside `seed/` are allowed where a real repo has them.
- `check.py` : run as `python3 check.py <workspace_dir>`. It runs OUTSIDE the workspace, must never write into it
  except through the program under test in a temp copy (copy the workspace to a temp dir first). Prints one JSON line
  `{"pass": bool, "checks": {"name": bool, ...}, "notes": "..."}` and exits 0 on pass, 1 on fail. Every subprocess
  has a timeout. Check OUTCOMES and behaviour, and accept any reasonable design: do not check exact wording,
  formatting, file layout or function names unless the prompt names them. 4 to 8 sub-checks; pass = all of the
  essential ones (mark optional ones in "notes" only).
- `ref/` : a reference solved workspace (the full workspace after a good solution).
- `meta.json` : `{"id": "...", "kind": "feature|bugfix|script|refactor|tests|frontend|debug|data", "summary": "..."}`

## Rules
- Python 3.13 standard library only for task code and checks (no pip installs; no network). Use `unittest`, not
  pytest. For a frontend task the check may use Playwright through the interpreter path in env var `PW_PYTHON`
  (default: the interpreter that runs the check; playwright 1.58 with chromium); load `file://` pages only.
- A good agent must be able to finish in under 10 minutes and under about 30 tool calls.
- Difficulty: normal work, with one or two things that need care (reading existing code first, an edge case a user
  would hit on day one, not breaking existing behaviour). No puzzles, no trick specs.
- VALIDATE before you finish: `python3 check.py seed` must FAIL (exit 1) and `python3 check.py ref` must PASS
  (exit 0). Also make a second, differently designed correct solution in a temp dir (different names and structure
  where the prompt leaves freedom) and confirm the check still passes: this proves the check is not over-fitted.
  Remove caches (`__pycache__`, temp files) from seed/ and ref/.
- Do not touch anything outside your task folders. Do not spawn other agents. Do not commit.

Final message: one line per task: id, kind, seed fails yes/no, ref passes yes/no, alternate solution passes yes/no.
