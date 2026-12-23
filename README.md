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

## Grouping rules

- A record is one line and any following space- or tab-indented lines. A standard Python `Traceback (most recent call last):` also includes its first unindented exception line. Use `--lines` for one event per line, especially if every message is indented.
- Matching is exact after CRLF normalization. Numbers, IDs, paths, ANSI escapes and line numbers remain significant. Use `--strip-time` to remove timestamp-shaped prefixes followed by a space on each line. Supported shapes are `2026-01-02T03:04:05Z`, optionally with fractional seconds, and `[Sun Dec 04 04:47:44 2005]`. These are shape checks without calendar validation.
- `--jsonl` emits one JSON object per group with `message`, `count` and the one-based `first_line`. Use this for tools that need unambiguous counts or escaped control characters.
- Memory scales with distinct record content plus the current record. The summary drops interleaving and occurrence times. Keep the original logs for diagnosis. Loglens does no redaction.

Use Bash's `set -o pipefail` to propagate failures from the command before Loglens. Invalid UTF-8 and I/O errors return status 1. Unknown options return 2.
