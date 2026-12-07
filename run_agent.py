#!/usr/bin/env python3
"""Day-to-day agent tasks: one model, in Claude Code headless, with file and shell tools, inside a workspace.

Every arm uses the SAME harness (Claude Code `claude -p`, default system prompt, Read/Edit/Write/Glob/Grep/Bash,
Bash in the macOS sandbox: writes only inside the workspace, no network). The Anthropic arm uses the subscription
login. A local arm points the same CLI at an Anthropic-compatible /v1/messages endpoint (SGLang, vLLM).

  python3 run_agent.py --arm opus48 --model claude-opus-4-8
  python3 run_agent.py --arm qwen4 --model qwen4-35b-a3b-nvfp4 --base-url http://my-server:8888

Output: results/<stamp>-<arm>-agent.csv, and per run a folder in <runs>/<arm>/<task>-r<k>/
(workspace/, transcript.jsonl, check.json).
"""
import argparse, concurrent.futures as cf, csv, json, os, shutil, subprocess, sys, time
from datetime import datetime, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
TASKS_DIR = os.path.join(HERE, "tasks")
# --tools limits the tool SET to these six. Without it the headless CLI also offers EnterPlanMode, AskUserQuestion,
# Agent and Task*; a model that enters plan mode then waits for an approval that a headless run cannot give.
SETTINGS = {"sandbox": {"enabled": True, "autoAllowBashIfSandboxed": True, "allowUnsandboxedCommands": False,
                        "failIfUnavailable": True}}
TOOLS = ["Read", "Edit", "Write", "Glob", "Grep", "Bash"]


def env_for(base_url, model, no_think=False):
    env = {k: v for k, v in os.environ.items()
           if not (k.startswith("CLAUDE") or k.startswith("ANTHROPIC") or k.startswith("MCP_"))}
    env["CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC"] = "1"
    if base_url:
        env.update(ANTHROPIC_BASE_URL=base_url, ANTHROPIC_AUTH_TOKEN="local-no-auth",
                   ANTHROPIC_DEFAULT_HAIKU_MODEL=model, ANTHROPIC_DEFAULT_SONNET_MODEL=model,
                   ANTHROPIC_DEFAULT_OPUS_MODEL=model, CLAUDE_CODE_SUBAGENT_MODEL=model,
                   CLAUDE_CODE_DISABLE_EXPERIMENTAL_BETAS="1", CLAUDE_CODE_MAX_OUTPUT_TOKENS="32000",
                   API_TIMEOUT_MS="1800000")
    if no_think:
        env["MAX_THINKING_TOKENS"] = "0"
    return env


def run_one(a, task, rep, base_url):
    tdir = os.path.join(TASKS_DIR, task)
    rdir = os.path.join(a.runs, a.arm, f"{task}-r{rep}")
    ws = os.path.join(rdir, "workspace")
    shutil.rmtree(rdir, ignore_errors=True)
    shutil.copytree(os.path.join(tdir, "seed"), ws)
    prompt = open(os.path.join(tdir, "prompt.txt")).read().strip()
    cmd = ["claude", "-p", prompt, "--model", a.model, "--setting-sources", "", "--strict-mcp-config",
           "--disable-slash-commands", "--no-session-persistence", "--permission-mode", "dontAsk",
           "--tools", ",".join(TOOLS), "--allowedTools", *TOOLS,
           "--max-turns", str(a.max_turns), "--settings", json.dumps(SETTINGS),
           "--output-format", "stream-json", "--verbose"]
    t0 = time.time()
    status = "ok"
    tpath = os.path.join(rdir, "transcript.jsonl")
    with open(tpath, "w") as out, open(os.path.join(rdir, "stderr.txt"), "w") as err:
        try:
            subprocess.run(cmd, cwd=ws, env=env_for(base_url, a.model, a.no_think), stdout=out, stderr=err,
                           stdin=subprocess.DEVNULL, timeout=a.timeout)
        except subprocess.TimeoutExpired:
            status = "timeout"
    wall = time.time() - t0
    res, tools, served = {}, 0, set()
    for line in open(tpath):
        try:
            ev = json.loads(line)
        except Exception:
            continue
        if ev.get("type") == "assistant":
            m = ev.get("message", {})
            if m.get("model"):
                served.add(m["model"])
            tools += sum(1 for c in m.get("content", []) if c.get("type") == "tool_use")
        if ev.get("type") == "result":
            res = ev
    try:
        cp = subprocess.run([sys.executable, os.path.join(tdir, "check.py"), ws], capture_output=True, text=True,
                            timeout=300)
        last = [l for l in cp.stdout.strip().splitlines() if l.startswith("{")]
        chk = json.loads(last[-1]) if last else {"pass": False, "notes": "no json: " + cp.stderr[-300:]}
        chk["exit"] = cp.returncode
    except Exception as e:  # noqa
        chk = {"pass": False, "notes": f"check error: {e}", "exit": -1}
    json.dump(chk, open(os.path.join(rdir, "check.json"), "w"), indent=1)
    u = res.get("usage", {}) or {}
    checks = chk.get("checks", {}) or {}
    return dict(ts=datetime.now(timezone.utc).isoformat(timespec="seconds"), arm=a.arm, model=a.model,
                served=",".join(sorted(served)), endpoint=base_url or "anthropic", token_source="usage",
                task=task, repeat=rep, passed=int(bool(chk.get("pass")) and chk.get("exit") == 0),
                checks_ok=sum(1 for v in checks.values() if v), checks_n=len(checks),
                failed_checks=";".join(k for k, v in checks.items() if not v),
                status=status if res else (status if status != "ok" else "no_result"),
                subtype=res.get("subtype", ""), wall_s=round(wall, 1), turns=res.get("num_turns", ""),
                tool_calls=tools,
                in_tokens=(u.get("input_tokens", 0) or 0) + (u.get("cache_read_input_tokens", 0) or 0)
                + (u.get("cache_creation_input_tokens", 0) or 0),
                out_tokens=u.get("output_tokens", ""), cost_usd=res.get("total_cost_usd", ""),
                denials=len(res.get("permission_denials", []) or []), notes=(chk.get("notes") or "")[:200])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--arm", required=True); ap.add_argument("--model", required=True)
    ap.add_argument("--base-url", action="append", default=[], help="repeat for one worker per endpoint")
    ap.add_argument("--workers", type=int, default=0, help="Anthropic arm: parallel runs (default 3)")
    ap.add_argument("--repeats", type=int, default=2); ap.add_argument("--only", default="")
    ap.add_argument("--max-turns", type=int, default=60); ap.add_argument("--timeout", type=int, default=1500)
    # Workspaces MUST live outside this repository: inside it, Claude Code loads the project CLAUDE.md and memory.
    ap.add_argument("--runs", default=os.path.expanduser("~/.cache/everyday-agent-runs"))
    ap.add_argument("--only-rep", type=int, default=None, help="run only this repeat index (rerun of a lost attempt)")
    ap.add_argument("--no-think", action="store_true", help="MAX_THINKING_TOKENS=0 (thinking off)")
    a = ap.parse_args()
    tasks = sorted(t for t in os.listdir(TASKS_DIR) if os.path.isfile(os.path.join(TASKS_DIR, t, "check.py")))
    if a.only:
        tasks = [t for t in tasks if t in a.only.split(",")]
    jobs = [(t, r) for r in range(a.repeats) for t in tasks if a.only_rep is None or r == a.only_rep]
    slots = a.base_url or [None] * (a.workers or 3)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    out = os.path.join(HERE, "results", f"{stamp}-{a.arm}-agent.csv")
    rows, w = [], None
    import queue
    q = queue.Queue()
    for s in slots:
        q.put(s)

    def work(job):
        s = q.get()
        try:
            return run_one(a, job[0], job[1], s)
        finally:
            q.put(s)

    with cf.ThreadPoolExecutor(len(slots)) as ex, open(out, "w", newline="") as f:
        for fut in cf.as_completed([ex.submit(work, j) for j in jobs]):
            row = fut.result()
            if w is None:
                w = csv.DictWriter(f, fieldnames=list(row.keys())); w.writeheader()
            w.writerow(row); f.flush(); rows.append(row)
            print(f"{row['task']:18s} r{row['repeat']} pass={row['passed']} {row['checks_ok']}/{row['checks_n']} "
                  f"{row['wall_s']:.0f}s turns={row['turns']} tools={row['tool_calls']} {row['status']} "
                  f"{row['failed_checks']}", flush=True)
    print(f"{a.arm}: {sum(r['passed'] for r in rows)}/{len(rows)} -> {out}")


if __name__ == "__main__":
    main()
