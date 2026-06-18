#!/usr/bin/env python3
"""Launcher: spawns the 4 A2A agents (each its own uvicorn process) and the
dashboard, waits for every /health to go green, prints the dashboard URL, streams
child logs, and traps Ctrl-C to kill everything cleanly.
"""
import os
import signal
import subprocess
import sys
import time
import urllib.request

from dotenv import load_dotenv

load_dotenv()

if not os.environ.get("GROQ_API_KEY"):
    sys.exit("GROQ_API_KEY is not set. Copy .env.example to .env and add your key.")

ROOT = os.path.dirname(os.path.abspath(__file__))

AGENTS = [
    ("enrichment",   "agents.enrichment.main:app",   8001),
    ("scoring",      "agents.scoring.main:app",      8002),
    ("action",       "agents.action.main:app",       8003),
    ("orchestrator", "agents.orchestrator.main:app", 8000),
]

procs = []


def spawn(module: str, port: int) -> subprocess.Popen:
    return subprocess.Popen(
        [sys.executable, "-m", "uvicorn", module, "--port", str(port),
         "--log-level", "warning"],
        cwd=ROOT,
        env={**os.environ, "PYTHONUNBUFFERED": "1"},
    )


def wait_health(port: int, name: str, timeout: float = 30.0) -> bool:
    url = f"http://localhost:{port}/health"
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(url, timeout=2) as r:
                if r.status == 200:
                    return True
        except Exception:
            time.sleep(0.4)
    return False


def shutdown(*_):
    print("\nShutting down agents…")
    for p in procs:
        if p.poll() is None:
            p.terminate()
    for p in procs:
        try:
            p.wait(timeout=5)
        except Exception:
            p.kill()
    sys.exit(0)


def main():
    signal.signal(signal.SIGINT, shutdown)
    signal.signal(signal.SIGTERM, shutdown)

    print("Booting A2A Lead → Demo system…\n")
    for name, module, port in AGENTS:
        print(f"  • starting {name:<13} :{port}")
        procs.append(spawn(module, port))

    print()
    all_up = True
    for name, _, port in AGENTS:
        ok = wait_health(port, name)
        print(f"  {'✓' if ok else '✗'} {name:<13} :{port} {'healthy' if ok else 'FAILED'}")
        all_up = all_up and ok

    if not all_up:
        print("\nOne or more agents failed to start.")
        shutdown()

    print("\n" + "=" * 52)
    print("  Dashboard ready →  http://localhost:8000")
    print("  Ctrl-C to stop all agents")
    print("=" * 52 + "\n")

    # Keep alive; surface if any child dies.
    while True:
        time.sleep(1)
        for i, p in enumerate(procs):
            if p.poll() is not None:
                print(f"\nAgent '{AGENTS[i][0]}' exited (code {p.returncode}).")
                shutdown()


if __name__ == "__main__":
    main()
