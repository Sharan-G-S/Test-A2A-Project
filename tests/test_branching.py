"""End-to-end branch test: boots all 4 agents, posts both sample leads, and
asserts the qualified lead books a demo and the nurture lead enrolls -- and that
the un-taken branch's store stays empty for each run.

Requires GROQ_API_KEY (loaded from .env). Skips if it is not set.
"""
import json
import os
import signal
import sqlite3
import subprocess
import sys
import time
import urllib.request

import httpx
import pytest
from dotenv import load_dotenv

load_dotenv()

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SAMPLES = json.load(open(os.path.join(ROOT, "tests", "sample_leads.json")))

AGENTS = [
    ("agents.enrichment.main:app", 8001),
    ("agents.scoring.main:app", 8002),
    ("agents.action.main:app", 8003),
    ("agents.orchestrator.main:app", 8000),
]

pytestmark = pytest.mark.skipif(
    not os.environ.get("GROQ_API_KEY"),
    reason="GROQ_API_KEY not set",
)


def _wait(port, timeout=30):
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(f"http://localhost:{port}/health", timeout=2) as r:
                if r.status == 200:
                    return True
        except Exception:
            time.sleep(0.4)
    return False


@pytest.fixture(scope="module")
def system():
    procs = []
    for module, port in AGENTS:
        procs.append(subprocess.Popen(
            [sys.executable, "-m", "uvicorn", module, "--port", str(port),
             "--log-level", "warning"],
            cwd=ROOT, env={**os.environ, "PYTHONUNBUFFERED": "1"},
        ))
    try:
        for _, port in AGENTS:
            assert _wait(port), f"agent on :{port} failed to start"
        yield
    finally:
        for p in procs:
            p.send_signal(signal.SIGTERM)
        for p in procs:
            try:
                p.wait(timeout=5)
            except Exception:
                p.kill()


def _run(lead):
    r = httpx.post("http://localhost:8000/run", json=lead, timeout=90)
    r.raise_for_status()
    return r.json()


def _count(db, table):
    path = os.path.join(ROOT, db)
    if not os.path.exists(path):
        return 0
    con = sqlite3.connect(path)
    try:
        return con.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
    finally:
        con.close()


def test_qualified_lead_books_demo(system):
    demos_before = _count("demo.db", "demos")
    nurture_before = _count("nurture.db", "nurture")

    out = _run(SAMPLES["qualified"])
    result = out["result"]

    assert result["branch_taken"] == "qualified"
    assert result["action_result"].get("demo_id")
    assert _count("demo.db", "demos") == demos_before + 1
    # un-taken branch untouched
    assert _count("nurture.db", "nurture") == nurture_before


def test_nurture_lead_enrolls(system):
    demos_before = _count("demo.db", "demos")
    nurture_before = _count("nurture.db", "nurture")

    out = _run(SAMPLES["nurture"])
    result = out["result"]

    assert result["branch_taken"] == "nurture"
    assert result["action_result"].get("nurture_id")
    assert _count("nurture.db", "nurture") == nurture_before + 1
    # un-taken branch untouched
    assert _count("demo.db", "demos") == demos_before


def test_trace_has_mcp_and_three_a2a_hops(system):
    out = _run(SAMPLES["qualified"])
    ctx = out["context_id"]
    trace = httpx.get(f"http://localhost:8000/trace/{ctx}", timeout=30).json()

    hops = trace["hops"]
    a2a = [h for h in hops if h["type"] == "a2a"]
    mcp = [h for h in hops if h["type"] == "mcp"]
    assert len(a2a) >= 3, "expected >=3 cross-process A2A hops"
    assert len(mcp) >= 1, "expected the CRM MCP write"
    assert hops[-1]["dst"].startswith("action[")
