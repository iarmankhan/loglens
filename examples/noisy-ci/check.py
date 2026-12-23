import os
import sqlite3
import sys
from datetime import datetime, timedelta, timezone

def report(message):
    stamp = start + timedelta(seconds=report.index)
    print(stamp.strftime("%Y-%m-%dT%H:%M:%SZ"), message)
    report.index += 1

report.index = 0
start = datetime(2026, 1, 1, 9, tzinfo=timezone.utc)
report("INFO   worker online")
url = os.getenv("DATABASE_URL")
if not url:
    for _ in range(800):
        report("WARN   retrying database connection")
    report("ERROR  missing DATABASE_URL")
    for _ in range(199):
        report("INFO   health check failed")
    sys.exit(1)
assert url == "sqlite:///:memory:"
db = sqlite3.connect(":memory:")
assert db.execute("SELECT 1").fetchone() == (1,)
print("PASS   database health check")
