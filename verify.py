"""Exercise the compiled filter over pipes, including chunk boundaries."""
import json
import subprocess


def run(data, *flags):
    return subprocess.check_output(["./loglens", *flags], input=data)


trace = b'Traceback (most recent call last):\r\n  File "main.py", line 7\r\n'
first = trace + b'KeyError: "alpha"'
second = trace + b'KeyError: "beta"'
data = b"\r\n".join([first, second, first])
rows = [json.loads(row) for row in run(data, "--jsonl").splitlines()]
assert rows == [
    {"message": first.decode().replace("\r\n", "\n"), "count": 2, "first_line": 1},
    {"message": second.decode().replace("\r\n", "\n"), "count": 1, "first_line": 4},
]
assert run(b"  a\n  b\n  a", "--lines") == b"2x   a\n  b\n"
assert run(b"") == b""
assert run(b"\nabc\n\n") == b"2x \nabc\n"
long = ("x" * 65535 + "🌕" * 20000).encode()
assert run(long + b"\r\nnext\n" + long) == b"2x " + long + b"\nnext\n"

a = b"2026-03-01T22:32:45.123Z timeout 503\n"
b = b"2026-03-01T22:32:46Z timeout 503\n"
c = b"2026-03-01T22:32:46Z timeout 504\n"
assert run(a + b + c) == a + b + c
assert run(a + b + c, "--strip-time") == b"2x timeout 503\ntimeout 504\n"

for flags, data, status in [([], b"ok\n\xff", 1), (["--unknown"], b"", 2)]:
    result = subprocess.run(["./loglens", *flags], input=data, capture_output=True)
    assert result.returncode == status and not result.stdout and result.stderr

# Distinct checkouts with the same failure collapse. Coordinates stay significant.
mac = b"\xef\xbb\xbf2026-03-01T22:32:45Z \x1b[31m/Users/runner/work/a/a/src/x.ts:7\x1b[0m  \n"
linux = b"2026-03-01T22:32:46Z /home/runner/work/a/a/src/x.ts:7\n"
container = b"2026-03-01T22:32:47Z /github/workspace/src/x.ts:8\n"
batch = mac + linux + container
assert run(batch) == batch
assert run(batch, "--ci") == b"2x src/x.ts:7\nsrc/x.ts:8\n"
for line in [b"/home/runner/work/a/ab/file", b"https://server/github/workspace/data",
             b"unclosed \x1b[31 error", b"before \x1b[2J after", "src/é/错误.ts:1".encode()]:
    assert run(line, "--ci") == line + b"\n"

# A late repeat must be considered recent even when its first occurrence was early.
data = b"ready\nnoise\nError: timeout\n    at x:12\n" + b"x" * 100 + b"\nready\n"
assert run(data, "--max-bytes", "67") == (
    b"[L1] 2x ready\n[L3] Error: timeout\n    at x:12\n[omitted groups: 2]\n"
)
assert run(b"FAIL\n  detail\nFAIL\n  detail\n", "--number") == b"[L1] 2x FAIL\n  detail\n"
assert run(long, "--max-bytes", "64") == b"[omitted groups: 1]\n"
assert run(b"x" * 58, "--max-bytes", "64") == b"[L1] " + b"x" * 58 + b"\n"

# UTF-8 byte budgets include JSON escaping, newline and the omission record.
log = ("startup\n" + 'ValueError: "🌕"\n  file.py:47\n' + "alpha\nbeta\n" * 20 + "done\n").encode()
full = [json.loads(row) for row in run(log, "--jsonl").splitlines()]
for limit in [64, 110, 150, 200, 4096]:
    output = run(log, "--jsonl", "--max-bytes", str(limit))
    assert len(output) <= limit
    kept = [json.loads(row) for row in output.splitlines()]
    omitted = kept.pop()["omitted_groups"] if "omitted_groups" in kept[-1] else 0
    assert len(kept) + omitted == len(full)
    assert kept == [row for row in full if row in kept]
    if limit >= 110:
        assert full[1] in kept
    if limit >= 200:
        assert full[-1] in kept
for arg in [[], ["63"], ["-1"], ["bytes"], ["18446744073709551616"]]:
    result = subprocess.run(["./loglens", "--max-bytes", *arg], input=log, capture_output=True)
    assert result.returncode == 2 and not result.stdout and result.stderr
print("CLI behavior verified")
