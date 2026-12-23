"""Verify every record before timing the released CLI. Run from the repo root."""
import csv
import hashlib
import json
import re
import statistics
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

try:
    import tiktoken
except ImportError:
    tiktoken = None

REV = "374038faa4ca122dd7ca0730372c0b78f76f8597"
URL = f"https://raw.githubusercontent.com/logpai/loghub/{REV}/Apache/Apache_2k.log"
SHA = "c7efa3eb686e3a96bd2f8f4457b2a7887e9cf2f3649327f1b4e87af841363ce8"


def workloads():
    with urllib.request.urlopen(URL, timeout=30) as response:
        raw = response.read()
    assert hashlib.sha256(raw).hexdigest() == SHA
    lines = raw.decode().splitlines()
    yield "Apache exact", raw, [], lines
    messages = [re.sub(r"^\[\w+ \w+ \d+ \d+:\d+:\d+ \d+\] ", "", line) for line in lines]
    yield "Apache stripped", raw, ["--strip-time"], messages

    # Synthetic test failures with identical headings but different traces.
    records = []
    for i in range(5000):
        records.append(f"Error: timeout\n    at request (app.ts:42)\n    at test (suite.ts:{i % 50 + 1})")
        if i % 10 == 0:
            records.append(f"FAIL integration/case-{i}.spec.ts")
    yield "Test retries", "\n".join(records).encode(), [], records

    # Repeated GitHub Actions diagnostics across two hosted runner paths.
    raw_ci, clean_ci = [], []
    for i in range(600):
        runner = ("home", "Users")[i % 2]
        stamp = f"2026-03-01T22:{i // 60:02}:{i % 60:02}Z"
        line = f"src/mod-{i % 15}.ts:{i % 4 + 1}: error TS2322"
        raw_ci.append(f"{stamp} \x1b[31m/{runner}/runner/work/site/site/{line}\x1b[0m")
        clean_ci.append(line)
    actions = ("\n".join(raw_ci) + "\n").encode()
    yield "CI raw", actions, [], raw_ci
    yield "CI normalized", actions, ["--ci"], clean_ci

    unique = [f"PASS src/module-{i}.test.ts" for i in range(10000)]
    yield "All unique", ("\n".join(unique) + "\n").encode(), [], unique


    # A single diagnostic buried among unique lines has a known 96-byte selection.
    records = ["preparing " + "x" * 100]
    records.append("Error: timeout\n    at suite.ts:7")
    records.extend(f"compile module #{i} " + "x" * 100 for i in range(1000))
    records.append("exit 1")
    yield "Bounded CI", ("\n".join(records) + "\n").encode(), ["--ci", "--max-bytes", "96"], records


def verify(data, opts, records):
    if "--max-bytes" in opts:
        expected = b"[L2] Error: timeout\n    at suite.ts:7\n[L1004] exit 1\n[omitted groups: 1001]\n"
        assert len(expected) <= 96
        return expected, 2
    expected = {}
    line = 1
    for message in records:
        group = expected.setdefault(message, dict(message=message, first_line=line, count=0))
        group["count"] += 1
        line += message.count("\n") + 1
    raw = subprocess.check_output(["./loglens", *opts, "--jsonl"], input=data)
    assert [json.loads(item) for item in raw.splitlines()] == list(expected.values())
    lines = []
    for message, entry in expected.items():
        count = entry["count"]
        lines.append(f"{count}x {message}" if count > 1 else message)
    return ("\n".join(lines) + "\n").encode(), len(expected)


def main():
    encoders = {}
    if "--tokens" in sys.argv:
        if not tiktoken:
            raise SystemExit("Install tiktoken to measure token counts")
        encoders = {key: tiktoken.get_encoding(key) for key in ["cl100k_base", "o200k_base"]}
    with Path("samples.csv").open("w") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(["workload", "run", "elapsed_ns"])
        for name, data, opts, records in workloads():
            expected, groups = verify(data, opts, records)
            samples = []
            for run in range(32):
                start = time.perf_counter_ns()
                out = subprocess.check_output(["./loglens", *opts], input=data)
                elapsed = time.perf_counter_ns() - start
                assert out == expected
                if run:
                    samples.append(elapsed)
                    writer.writerow([name, run, elapsed])
            print(f"{name}: {len(records)} -> {groups} groups, "
                  f"{len(data)} -> {len(expected)} bytes, median {statistics.median(samples)/1e6:.3f} ms")
            for key, encoder in encoders.items():
                before = len(encoder.encode_ordinary(data.decode()))
                after = len(encoder.encode_ordinary(out.decode()))
                print(f"  {key}: {before} -> {after} tokens ({(after/before-1)*100:+.1f}%)")


if __name__ == "__main__":
    main()
