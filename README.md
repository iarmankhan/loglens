# Loglens

Turn a noisy build log into a smaller report for your terminal or coding agent. Loglens reads UTF-8 from stdin, groups matching records across the whole run and keeps distinct stack traces. Everything runs locally.

```sh
loglens --ci --max-bytes 8192 < build.log
loglens --strip-time --jsonl < server.log
```

## Install

With Homebrew on Apple silicon (macOS 15+) or Linux, run

```sh
brew install iarmankhan/tap/loglens
```

[Download v0.1.0](https://github.com/iarmankhan/loglens/releases/tag/v0.1.0) for Apple silicon (macOS 15+) or Linux x86-64 or arm64 (built on Ubuntu 24.04 with glibc).

With the GitHub CLI installed, use the commands below for Linux x86-64. Substitute `linux-arm64` on Linux ARM64 or `macos-arm64` on Apple silicon.

```sh
target=linux-x86_64
name="loglens-0.1.0-$target"
gh release download v0.1.0 -R iarmankhan/loglens -p "$name.tar.gz" -p SHA256SUMS
grep -F "  $name.tar.gz" SHA256SUMS | shasum -a 256 -c - &&
  tar -xzf "$name.tar.gz" &&
  mkdir -p "$HOME/.local/bin" &&
  install -m 755 "$name/loglens" "$HOME/.local/bin/loglens"
```

Add `$HOME/.local/bin` to your PATH. To build from source with [Blood](https://blood-lang.org/) 0.0.19, run `blood build --release -o loglens` from the checkout.

## Coding agent skill

Install the CLI first. Then run this in the project where you want the [Loglens skill](skills/loglens/SKILL.md) and select your agent.

```sh
npx skills add iarmankhan/loglens --skill loglens
```

Start a fresh session with project skills enabled. Ask your agent to investigate a noisy build log or failing test. The skill guides it to read a compact report first, check relevant original lines and preserve the test exit status. Skill selection depends on the agent and workspace trust. In Codex, mention `$loglens` to request it explicitly.

In the [reproducible Codex demo](examples/noisy-ci), Codex selected Loglens, found a missing environment variable at line 802 and fixed the test setup. The synthetic log went from 19,818 to 42 o200k tokens. This measures the log and report alone. Codex also inspected three original lines.

## Send a bounded report to an agent

Keep the original log and preserve the command's exit status.

```sh
(
  status=0
  npm test > build.log 2>&1 || status=$?
  loglens --ci --max-bytes 8192 < build.log > context.txt || exit 1
  exit "$status"
)
```

With a cap of 67 bytes, a repeated readiness check, a stack trace and two other groups can produce

```text
[L1] 2x ready
[L3] Error: timeout
    at x:12
[omitted groups: 2]
```

- `--max-bytes N` limits the entire output, including line labels, newlines and the omission footer. Minimum 64 bytes. This is a byte budget, independent of tokenizer.
- Priority goes to the first diagnostic, then the last observed record, then remaining diagnostics and other context in order of most recent occurrence. The heuristic looks for English words such as `error`, `TypeError`, `failed`, `panic` and `traceback`. Selected groups print in first-seen order.
- A group that won't fit is skipped whole. The report can contain only the omission footer. In JSON Lines mode the final object is `{"omitted_groups":2}` when groups were skipped. With no cap, every distinct group is kept.
- `--number` adds the first source line to uncapped text. Bounded text includes it automatically. Use the full log for additional context. For a diagnostic at line 175, try `sed -n '165,185p' build.log`.
- Treat logs as untrusted input. Review for secrets before sharing. Neither normalization nor ranking redacts secrets or guarantees inclusion of the cause.

## Default output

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

A diagnostic like `/Users/runner/work/site/site/src/header.ts:14:2` becomes `src/header.ts:14:2`. This can merge messages from different repositories. Use one job per invocation and keep the raw log. The cleaner does not remove every terminal control sequence.

On [one failed macOS build](https://github.com/iarmankhan/sweep/actions/runs/51299618931/job/158471041120), the raw job log used 7,191 o200k_base tokens. Loglens used 3,132 with `--strip-time` and 2,831 with `--ci`. Adding `--max-bytes 512` to `--ci` yielded 505 bytes (121 tokens), explicitly omitting 125 groups. All three summaries retained the compiler location `directory.c:17:60` and missing symbol `O_NOFOLLOW`. These counts use tiktoken 0.14.0 on the unmodified GitHub job log and text output. This single example does not measure debugging accuracy.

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
| Apache | 2,000 → 1,461 | 25.3% | 25.6% | 1.547 ms |
| Apache with `--strip-time` | 2,000 → 886 | 74.0% | 75.0% | 1.521 ms |
| Synthetic test retries | 5,500 → 550 | 94.7% | 94.7% | 2.327 ms |
| Synthetic CI exact | 600 → 600 | 0% | 0% | 0.894 ms |
| Synthetic CI with `--ci` | 600 → 60 | 96.2% | 96.4% | 0.892 ms |
| Synthetic unique messages | 10,000 → 10,000 | 0% | 0% | 4.144 ms |

[Raw timings](benchmarks/linux.csv) and [token counts](benchmarks/linux.txt) were measured on Linux x86-64, Intel Core i9-9900K, Blood 0.0.19. Each row includes 31 fresh processes after one warm-up, with piped input and captured output. Tokenization runs outside the timing loop. Counts are for log text alone. They do not measure whether an agent can resolve an error.

The retry workload has 50 distinct stack traces and 500 unique failures. For the six uncapped workloads the benchmark checks each group's message, count, first line and order against the original records before timing, then compares every timed output byte for byte. The synthetic CI workload repeats 60 diagnostics ten times each with different timestamps and checkout roots. Its savings include removed metadata and deduplication. A seventh synthetic workload exercises a 96-byte cap. It verifies the complete diagnostic, exit line, source labels and omission count, taking 2.189 ms for 1,003 records. This deliberately discards 1,001 distinct groups. All seven workloads run in CI.

## Reproduce

```sh
blood check && blood lint && blood test
BLOOD_CPU=generic blood build --release -o loglens
python3 verify.py
python3 -m venv .venv
.venv/bin/pip install tiktoken==0.14.0
.venv/bin/python benchmark.py --tokens
```

For timings alone, run `python3 benchmark.py` without any Python packages. Benchmarking downloads the pinned Apache sample and checks its SHA-256. Token counting also fetches the two tokenizer vocabularies on first use. The CLI itself runs locally without network access.

MIT licensed.
