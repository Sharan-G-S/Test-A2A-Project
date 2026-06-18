"""SQLite-backed contextId persistence + trace assembly.

Keyed on context_id. Because everything is on disk (context.db), any past run --
including which branch it took -- is queryable after a process restart. That is the
"context persistence across agent conversations" requirement, made real.
"""
from __future__ import annotations
import json
import sqlite3
import threading
import time
from typing import Any, Optional

from .a2a_types import Message, Task, new_id


class ContextStore:
    def __init__(self, path: str = "context.db"):
        # check_same_thread=False because uvicorn handlers run in a threadpool.
        self.db = sqlite3.connect(path, check_same_thread=False)
        self._lock = threading.Lock()
        self.db.executescript(
            """
            CREATE TABLE IF NOT EXISTS contexts(
                context_id TEXT PRIMARY KEY, goal TEXT, state TEXT,
                result JSON, metrics JSON, started REAL, ended REAL);
            CREATE TABLE IF NOT EXISTS hops(
                context_id TEXT, seq INT, type TEXT, src TEXT, dst TEXT,
                op TEXT, summary TEXT, latency_ms REAL, ts REAL);
            CREATE TABLE IF NOT EXISTS tasks(
                task_id TEXT PRIMARY KEY, context_id TEXT, agent TEXT,
                task JSON, ts REAL);
            CREATE TABLE IF NOT EXISTS messages(
                context_id TEXT, agent TEXT, message JSON, ts REAL);
            """
        )
        self.db.commit()

    # ---- context lifecycle ------------------------------------------------
    def new_context(self, goal: str) -> str:
        context_id = new_id("ctx")
        with self._lock:
            self.db.execute(
                "INSERT OR IGNORE INTO contexts(context_id, goal, state, started) "
                "VALUES (?,?,?,?)",
                (context_id, goal, "working", time.time()),
            )
            self.db.commit()
        return context_id

    def complete_context(self, context_id: str, result: dict, metrics: dict) -> None:
        with self._lock:
            self.db.execute(
                "UPDATE contexts SET state=?, result=?, metrics=?, ended=? "
                "WHERE context_id=?",
                ("completed", json.dumps(result), json.dumps(metrics),
                 time.time(), context_id),
            )
            self.db.commit()

    # ---- recording --------------------------------------------------------
    def record_message(self, context_id: str, agent: str, message: Message) -> None:
        with self._lock:
            self.db.execute(
                "INSERT INTO messages(context_id, agent, message, ts) VALUES (?,?,?,?)",
                (context_id, agent, message.model_dump_json(), time.time()),
            )
            self.db.commit()

    def record_task(self, context_id: str, agent: str, task: Task) -> None:
        with self._lock:
            self.db.execute(
                "INSERT OR REPLACE INTO tasks(task_id, context_id, agent, task, ts) "
                "VALUES (?,?,?,?,?)",
                (task.id, context_id, agent, task.model_dump_json(), time.time()),
            )
            self.db.commit()

    def record_hop(self, context_id: str, hop: dict) -> None:
        with self._lock:
            cur = self.db.execute(
                "SELECT COUNT(*) FROM hops WHERE context_id=?", (context_id,)
            )
            seq = cur.fetchone()[0] + 1
            self.db.execute(
                "INSERT INTO hops(context_id, seq, type, src, dst, op, summary, "
                "latency_ms, ts) VALUES (?,?,?,?,?,?,?,?,?)",
                (context_id, seq, hop.get("type"), hop.get("src"), hop.get("dst"),
                 hop.get("op"), hop.get("summary"), hop.get("latency_ms"), time.time()),
            )
            self.db.commit()

    # ---- reads ------------------------------------------------------------
    def get_task(self, task_id: str) -> Optional[Task]:
        cur = self.db.execute("SELECT task FROM tasks WHERE task_id=?", (task_id,))
        row = cur.fetchone()
        if row is None:
            return None
        return Task.model_validate_json(row[0])

    def trace(self, context_id: str) -> Optional[dict[str, Any]]:
        cur = self.db.execute(
            "SELECT goal, state, result, metrics FROM contexts WHERE context_id=?",
            (context_id,),
        )
        row = cur.fetchone()
        if row is None:
            return None
        goal, state, result, metrics = row

        hops_cur = self.db.execute(
            "SELECT seq, type, src, dst, op, summary, latency_ms FROM hops "
            "WHERE context_id=? ORDER BY seq",
            (context_id,),
        )
        hops = [
            {"seq": s, "type": t, "src": src, "dst": dst, "op": op,
             "summary": summary, "latency_ms": lat}
            for (s, t, src, dst, op, summary, lat) in hops_cur.fetchall()
        ]

        return {
            "context_id": context_id,
            "goal": goal,
            "state": state,
            "hops": hops,
            "result": json.loads(result) if result else None,
            "metrics": json.loads(metrics) if metrics else None,
        }
