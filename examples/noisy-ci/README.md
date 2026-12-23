# Reproduce the Codex demo

This deliberately broken test uses a local SQLite database. The retries and health checks are simulated. Work in a disposable copy so the agent can edit the Makefile.

From the Loglens checkout, with Loglens on PATH and Node.js, Python 3, Git, Make and Codex available, run

```sh
demo=$(mktemp -d)
cp examples/noisy-ci/Makefile examples/noisy-ci/check.py "$demo/"
cd "$demo"
git init -q
npx skills add iarmankhan/loglens --skill loglens -a codex
env -u DATABASE_URL python3 check.py > build.log
```

The last command intentionally exits 1. Start a new Codex session in that directory with project skills enabled. Review the project before granting trust. Ask the following question.

> Why did CI fail? Check the noisy build.log, fix the test setup and rerun make test.

Watch for a Loglens command, inspection of the original near line 802 and a passing test with a test-only in-memory database. Agent decisions can vary. To check the report separately, run `loglens --ci --max-bytes 8192 < build.log`.

The demo compares 1,001 input lines with four output lines. To reproduce the token counts with tiktoken installed, run

```sh
python3 - <<'PY'
from pathlib import Path
import subprocess
import tiktoken

raw = Path("build.log").read_bytes()
report = subprocess.check_output(["loglens", "--ci", "--max-bytes", "8192"], input=raw)
encoder = tiktoken.get_encoding("o200k_base")
for data in (raw, report):
    print(len(encoder.encode(data.decode())))
PY
```

The counts exclude the skill, prompts, tool calls, follow-up excerpts and the rest of the session.
