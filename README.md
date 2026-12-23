# Loglens

Group repeated log messages across a whole run, keeping their first-seen order and stack frames. Written in [Blood](https://blood-lang.org/). Reads UTF-8 from stdin and writes a summary when the stream closes.

```sh
blood build --release -o loglens
npm test 2>&1 | ./loglens
./loglens --strip-time --jsonl < server.log
```

For example, piping this input through `./loglens`

```text
Error: timeout
    at request (app.ts:42)
ready
Error: timeout
    at request (app.ts:42)
Error: timeout
    at request (worker.ts:99)
```

produces

```text
2x Error: timeout
    at request (app.ts:42)
ready
Error: timeout
    at request (worker.ts:99)
```

## GitHub Actions

```sh
./loglens --ci --jsonl < job.log
```

Inspired by [Logsieve v4](https://github.com/iarmankhan/logsieve/tree/d8e1cae5ebdb39423173e9ce1232fbced42ecca1), `--ci` removes supported timestamps, leading byte order marks, complete ANSI SGR color/style sequences, trailing spaces and tabs, and common GitHub checkout prefixes before grouping. It recognizes `/home/runner/work/NAME/NAME/`, `/Users/runner/work/NAME/NAME/` and `/github/workspace/` at token boundaries.

A diagnostic like `/Users/runner/work/site/site/src/header.ts:14:2` becomes `src/header.ts:14:2`. This can merge messages from different repositories. Use one job per invocation and keep the raw log. The cleaner does not remove every terminal control sequence. Logsieve can select context within a budget. Loglens retains every distinct normalized group and has no output budget.

On [one failed macOS build](https://github.com/iarmankhan/sweep/actions/runs/51299618931/job/158471041120), the raw job log used 7,191 o200k_base tokens. Loglens used 3,132 with `--strip-time` and 2,831 with `--ci`. Both retained the compiler location `directory.c:17:60` and missing symbol `O_NOFOLLOW`. These counts use tiktoken 0.14.0 on the unmodified GitHub job log and text output. This single example does not measure debugging accuracy.

## Grouping rules

- A record is one line and any following space- or tab-indented lines. A standard Python `Traceback (most recent call last):` also includes its first unindented exception line. Use `--lines` for one event per line, especially if every message is indented.
- Matching is exact after CRLF normalization. Numbers, IDs, paths, ANSI escapes and line numbers remain significant. Use `--strip-time` to remove timestamp-shaped prefixes followed by a space on each line. Supported shapes are `2026-01-02T03:04:05Z`, optionally with fractional seconds, and `[Sun Dec 04 04:47:44 2005]`. These are shape checks without calendar validation.
- `--jsonl` emits one JSON object per group with `message`, `count` and the one-based `first_line`. Use this for tools that need unambiguous counts or escaped control characters.
- Memory scales with distinct record content plus the current record. The summary drops interleaving and occurrence times. Keep the original logs for diagnosis. Loglens does no redaction.

Use Bash's `set -o pipefail` to propagate failures from the command before Loglens. Invalid UTF-8 and I/O errors return status 1. Unknown options return 2.

## How much context does it save?

Compared with sending the original log as plain text, the [2,000-line Loghub Apache sample](https://github.com/logpai/loghub/blob/374038faa4ca122dd7ca0730372c0b78f76f8597/Apache/Apache_2k.log) used 25.6% fewer o200k tokens with default grouping. Removing timestamps as well saved 75.0%. The second result includes the savings from discarding timestamps.

| Input | Records → groups | cl100k tokens saved | o200k tokens saved | Median time |
|---|---:|---:|---:|---:|
| Apache | 2,000 → 1,461 | 25.3% | 25.6% | 1.404 ms |
| Apache with `--strip-time` | 2,000 → 886 | 74.0% | 75.0% | 1.354 ms |
| Synthetic test retries | 5,500 → 550 | 94.7% | 94.7% | 1.976 ms |
| Synthetic CI exact | 600 → 600 | 0% | 0% | 0.782 ms |
| Synthetic CI with `--ci` | 600 → 60 | 96.2% | 96.4% | 0.781 ms |
| Synthetic unique messages | 10,000 → 10,000 | 0% | 0% | 3.866 ms |

[Raw timings](benchmarks/linux.csv) and [token counts](benchmarks/linux.txt) were measured on Linux x86-64, Intel Core i9-9900K, Blood 0.0.19. Each row includes 31 fresh processes after one warm-up, with piped input and captured output. Tokenization runs outside the timing loop. Counts are for log text alone. They do not measure whether an agent can resolve an error.

The retry workload has 50 distinct stack traces and 500 unique failures. The benchmark checks each group's message, count, first line and order against the original records before timing, then compares every timed output byte for byte. The synthetic CI workload repeats 60 diagnostics ten times each with different timestamps and checkout roots. Its savings include removed metadata and deduplication. All six workloads run in CI.

## Reproduce

```sh
blood check && blood lint && blood test
blood build --release -o loglens
python3 verify.py
python3 -m venv .venv
.venv/bin/pip install tiktoken==0.14.0
.venv/bin/python benchmark.py --tokens
```

For timings alone, run `python3 benchmark.py` without any Python packages. Benchmarking downloads the pinned Apache sample and checks its SHA-256. Token counting also fetches the two tokenizer vocabularies on first use. The CLI itself runs locally without network access.

MIT licensed.
