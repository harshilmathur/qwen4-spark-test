# Qwen4 vs Opus 4.8 Spark test

Can an open model on your own hardware do everyday coding work in a real coding agent?

This repository holds ten ordinary coding jobs, a small harness that runs a model on them inside
Claude Code, and the results of our runs in December 2026: two open models on NVIDIA DGX Sparks
against Claude Opus 4.8.

It is a usability check, not a benchmark. Ten small jobs and two attempts each do not rank models.

![Scoreboard](report/share-card.png)

## Results

Ten jobs, two attempts each, 60 turns and 25 minutes per attempt.

| Model | Setup | Correct | Median time per job | Result file |
|---|---|---|---|---|
| Claude Opus 4.8 | Anthropic API | 20 / 20 | 78 s | `20261206-205727-opus48-agent.csv` |
| Qwen4-35B-A3B, thinking off | one DGX Spark | 20 / 20 | 320 s | `20261206-210241-qwen4-nvfp4-nothink-agent.csv` |
| Qwen4-35B-A3B, thinking on | one DGX Spark | 17 / 20 | 337 s | `20261206-205727-qwen4-nvfp4-agent.csv` |
| DeepSeek V4.1 Flash, thinking on | two DGX Sparks | 19 / 20 | 288 s | `20261207-063942-dsv41-agent.csv` |
| DeepSeek V4.1 Flash, thinking off | two DGX Sparks | 19 / 20 | 298 s | `20261207-dsv41-nothink-agent.csv` |

Reruns of the failed thinking-on jobs with a 60-minute limit (not in the scoreboard):

| Model | Job | Attempt | Checks | End |
|---|---|---|---|---|
| Qwen4, thinking on | Bash port | 1 | 8 / 8 | still active at 60 min |
| Qwen4, thinking on | Bash port | 2 | 8 / 8 | still active at 60 min |
| Qwen4, thinking on | Refactor | 1 | 8 / 8 | finished in 15 min |
| Qwen4, thinking on | Refactor | 2 | 8 / 8 | finished in 22 min |
| DeepSeek, thinking on | Bash port | 1 | 8 / 8 | finished in 23 min |
| DeepSeek, thinking on | Bash port | 2 | 8 / 8 | still active at 60 min |

`python3 summarize.py` prints these numbers from the files in `results/`.

### What we found

- **With thinking off, both open models do the work.** They are about four times slower per job than
  Opus 4.8, and they cost nothing per token.
- **The thinking-on failures are a time problem, not wrong code.** With 60 minutes, every attempt that
  failed before produced work that passes all checks.
- **With thinking on, the models do not know when they are done.** Three of four 60-minute bash port
  attempts had a correct file and continued to test edge cases until the limit. Qwen4 wrote its file
  about 40 minutes in, after about 330,000 characters of thinking per attempt.
- **Thinking off changes the working style.** Qwen4 made 592 tool calls over 20 attempts with thinking
  off, against 266 with thinking on and 195 for Opus 4.8: many small steps, run, read the error, fix.
- **Two attempts per job is a small sample.** Some jobs changed from fail to pass between runs with no
  change of settings.

### What this does not show

Large codebases, vague requirements, long sessions, or work where a stronger model needs its extra
depth. The jobs did not stretch Opus 4.8.

## Second test: one-shot page builds

Twelve web pages, one request per page, first answer is final (no agent, no second try). Qwen4 with
thinking on against Opus 4.8. DeepSeek was not in this test. Opus 4.8 ran through the Claude Code CLI
with tools off, a one-line system prompt and effort high; Qwen4 ran through its OpenAI-compatible API.
Both had a limit of 32,000 output tokens.

| | Opus 4.8 | Qwen4-35B-A3B |
|---|---|---|
| Pages won (blind judges) | 6 | 6 |
| Pages delivered | 12 / 12 | 12 / 12 |
| Pages with console errors | 0 | 2 |
| Total time for 12 pages | 27 min | 37 min |
| Mean score: visual | 7.2 | 7.1 |
| Mean score: responsive | 6.8 | 7.0 |
| Mean score: completeness | 9.0 | 8.4 |
| Mean score: correctness | 7.4 | 6.3 |
| Mean score: polish | 6.8 | 7.2 |

The judges were Claude models. They worked blind from screenshots and source, and they did not click
through the pages. A 6 to 6 split on 12 pages is not evidence that the two are equal at design.

Files:

- `page_prompts.py`: the twelve prompts and the one rule added to each.
- `run_pages.py`, `providers.py`: send the prompts and save the pages (`--provider openai` for any
  OpenAI-compatible server, `--provider claude-cli` for Claude Code with tools off).
- `render_pages.py`: screenshots and console errors in headless Chrome.
- `pages/<engine>/`: the pages as the models wrote them, and `render.json`. One edit: the Opus 4.8
  dashboard page showed the email address of the account that ran the test; it is replaced with a
  placeholder and its two screenshots were taken again.
- `pages/shots/`: desktop and phone screenshots.
- `pages/judging/`: the blind verdicts, the key that maps A and B to the models, and the summary.
- `results/*-pages.csv`: time and token counts for each page.

## The ten jobs

Each job is a short request written the way a person writes it, plus a small starting folder.

| Job | What the model must do |
|---|---|
| `api_feature` | Add pagination, an author filter and DELETE to a small books API; nothing else may change |
| `bash_to_python` | Port a backup script to Python with the same arguments and behaviour, plus a dry-run flag |
| `csv_report` | Totals, revenue per month and top 5 products from a messy CSV |
| `debug_crash` | Fix a log summary tool that crashes and under-counts errors |
| `fix_failing_tests` | Three real bugs in a billing package; the tests may not be edited |
| `frontend_feature` | Search, filter, sort and dark mode on a static product page, checked in a real browser |
| `notes_cli` | A new command-line notes tool from scratch |
| `refactor_split` | Split a 350-line script into a package with byte-identical output, plus a JSON flag |
| `sqlite_tags` | Many-to-many tags on a notes database; old databases must survive |
| `write_tests` | A test file that passes on the real module and catches planted bugs |

Each folder in `tasks/` has:

- `prompt.txt`: the request the model gets.
- `seed/`: the starting folder.
- `check.py`: the check, run after the model stops. It tests behaviour, not layout or wording.
- `ref/`: a reference solution.
- `meta.json`: a one-line description.

Every check was proved before use: the starting folder fails it, the reference solution passes it,
and a second, differently written solution passes it. `tasks/AUTHORING.md` has the rules for new jobs.

## How to run it

You need Python 3.13 or later, the Claude Code CLI (we used 2.1.170) and macOS (the harness uses the
macOS sandbox for shell commands). The `frontend_feature` check needs Playwright with Chromium; set
`PW_PYTHON` to an interpreter that has it.

    # a Claude model, through your Claude Code login
    python3 run_agent.py --arm opus48 --model claude-opus-4-8

    # a local model: any server that speaks the Anthropic /v1/messages API (SGLang and vLLM do)
    python3 run_agent.py --arm qwen4 --model qwen4-35b-a3b-nvfp4 --base-url http://my-server:8888

    # thinking off, one job only, a longer limit, one lost attempt again
    python3 run_agent.py --arm qwen4-nothink --model ... --base-url ... --no-think
    python3 run_agent.py --arm x --model ... --only bash_to_python --timeout 3600
    python3 run_agent.py --arm x --model ... --only write_tests --only-rep 1

Repeat `--base-url` to run that many attempts in parallel. Output: `results/<stamp>-<arm>-agent.csv`,
and for each attempt a folder with the workspace, the transcript and the check result in
`~/.cache/everyday-agent-runs/<arm>/<job>-r<k>/`.

### Harness conditions

- Claude Code in headless mode (`claude -p`) with its default system prompt.
- Tools limited to Read, Edit, Write, Glob, Grep and Bash.
- Shell commands in the macOS sandbox: writes only in the job folder, no network.
- 60 turns and 25 minutes per attempt (`--max-turns`, `--timeout`).
- Thinking off means `MAX_THINKING_TOKENS=0`.

Two rules that cost us a first pass:

1. **Keep the job folders outside any project that has Claude Code instructions.** Inside one, the
   CLI loads those project notes into the model under test.
2. **Limit the tool set with `--tools`.** If not, the headless CLI offers a plan mode that waits for
   an approval nobody can give; a model that enters it stalls.

## How we ran it

- **Qwen4-35B-A3B:** the NVFP4 build with the DFlash2 drafter on SGLang, one DGX Spark per arm, two
  attempts in parallel.
- **DeepSeek V4.1 Flash:** a 2.9-bit build split across two DGX Sparks, two attempts in parallel.
- **Opus 4.8:** the Anthropic API through a Claude Code login, three attempts in parallel.

## Notes on the result files

- `token_source` is `usage` in every row: token counts come from the API usage fields.
- `cost_usd` is the figure the CLI computes from Anthropic list prices. For a local model it is not
  a real cost.
- `status=timeout` with all checks passed means the file was correct but the agent was still active
  at the limit. The 25-minute DeepSeek row of this kind is counted as correct and listed by
  `summarize.py` as "not clean".
- The DeepSeek thinking-off file is assembled from three runs. A network fault between the test
  machine and the lab spoiled three attempts in the first run; they were run again. An attempt
  counts only if it had no connection errors.
- The 60-minute reruns and the three repeated DeepSeek attempts ran from a second machine with the
  same CLI version and Python 3.14 instead of 3.13.
- Server addresses in the `endpoint` column are replaced with placeholder names.
- `results/first-pass/` holds the first pass, which had the two harness faults above (Opus 4.8
  20 of 20, Qwen4 16 of 20 with thinking and 18 of 20 without). It also holds one run of a community
  loop add-on for Qwen4 (8 of 10, one attempt per job), which we did not adopt.
- Transcripts are not in this repository.

## License

MIT. See `LICENSE`.
