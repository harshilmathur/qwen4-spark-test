#!/usr/bin/env python3
"""Model providers for single-prompt runs (page builds). Stdlib only.

  openai      any OpenAI-compatible endpoint (streamed; tokens from usage)
  claude-cli  `claude -p` (Claude Code CLI with tools off, stream-json; tokens from usage)
"""
import json, os, re, subprocess, threading, time, urllib.request


def strip_think(text):
    return re.sub(r"<think>.*?</think>", "", text or "", flags=re.S)


SYSTEM = "You are a senior software engineer and analyst. Follow the output format in the task exactly."

def call_openai(base, model, prompt, max_tokens, extra, timeout):
    body = dict(model=model, stream=True, stream_options={"include_usage": True}, max_tokens=max_tokens,
                messages=[{"role": "system", "content": SYSTEM}, {"role": "user", "content": prompt}])
    body.update(extra)
    req = urllib.request.Request(base.rstrip("/") + "/chat/completions", json.dumps(body).encode(), {"Content-Type": "application/json"})
    t0 = time.time(); ttft = None; text = []; think = []; usage = {}
    with urllib.request.urlopen(req, timeout=timeout) as r:
        for raw in r:
            line = raw.decode("utf-8", "replace").strip()
            if not line.startswith("data:"): continue
            data = line[5:].strip()
            if data == "[DONE]": break
            ev = json.loads(data)
            if ev.get("usage"): usage = ev["usage"]
            for ch in ev.get("choices", []):
                d = ch.get("delta", {})
                c = d.get("content"); rc = d.get("reasoning_content") or d.get("reasoning")
                if (c or rc) and ttft is None: ttft = time.time() - t0
                if c: text.append(c)
                if rc: think.append(rc)
    wall = time.time() - t0
    det = usage.get("completion_tokens_details") or {}
    return dict(text="".join(text), reasoning="".join(think), ttft=ttft, wall=wall, out_tokens=usage.get("completion_tokens"),
                in_tokens=usage.get("prompt_tokens"), reasoning_tokens=det.get("reasoning_tokens"))

def call_claude_cli(base, model, prompt, max_tokens, extra, timeout):
    cmd = [os.environ.get("CLAUDE_BIN", "claude"), "-p", "--model", model, "--output-format", "stream-json", "--verbose", "--include-partial-messages",
           "--system-prompt", SYSTEM, "--tools", "", "--strict-mcp-config", "--setting-sources", ""]
    if extra.get("effort"): cmd += ["--effort", extra["effort"]]
    env = {k: v for k, v in os.environ.items() if not k.startswith(("CLAUDE", "ANTHROPIC"))}
    t0 = time.time(); ttft = None; res = {}
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=env, cwd="/tmp")
    p.stdin.write(prompt); p.stdin.close()
    timer = threading.Timer(timeout, p.kill); timer.start()
    try:
        for line in p.stdout:
            try: ev = json.loads(line)
            except ValueError: continue
            if ev.get("type") == "stream_event" and ev.get("event", {}).get("type") == "content_block_delta" and ttft is None: ttft = time.time() - t0
            if ev.get("type") == "result": res = ev
    finally:
        timer.cancel(); p.wait()
    wall = time.time() - t0
    if not res or res.get("is_error"): raise RuntimeError(f"claude-cli: {str(res.get('result') or p.stderr.read())[:300]}")
    u = res.get("usage", {})
    return dict(text=res.get("result", ""), reasoning="", ttft=ttft, wall=wall, out_tokens=u.get("output_tokens"),
                in_tokens=(u.get("input_tokens") or 0) + (u.get("cache_read_input_tokens") or 0) + (u.get("cache_creation_input_tokens") or 0),
                reasoning_tokens=None, api_ms=res.get("duration_api_ms"), cost_usd=res.get("total_cost_usd"), served_model=",".join(res.get("modelUsage", {}).keys()))

PROVIDERS = {"openai": call_openai, "claude-cli": call_claude_cli}
