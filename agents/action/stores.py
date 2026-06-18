import json
import sqlite3
import time
from datetime import date, timedelta

from shared.a2a_types import new_id


class DemoStore:
    """MCP-like tool: books demos into demo.db (the 'qualified' branch sink)."""

    def __init__(self, path="demo.db"):
        self.db = sqlite3.connect(path, check_same_thread=False)
        self.db.execute("""CREATE TABLE IF NOT EXISTS demos(
            id TEXT PRIMARY KEY, company TEXT, ae TEXT,
            slots JSON, context_id TEXT, created REAL)""")
        self.db.commit()

    def book(self, company: str, context_id: str) -> dict:
        did = new_id("demo")
        slots = [str(date.today() + timedelta(days=d)) for d in (2, 3, 4)]
        ae = "ae_round_robin"  # in prod: pick by territory/availability
        self.db.execute("INSERT INTO demos VALUES (?,?,?,?,?,?)",
                        (did, company, ae, json.dumps(slots), context_id, time.time()))
        self.db.commit()
        return {"demo_id": did, "company": company, "assigned_ae": ae,
                "proposed_slots": slots}


class NurtureStore:
    """MCP-like tool: enrolls leads into nurture.db (the 'nurture' branch sink)."""

    def __init__(self, path="nurture.db"):
        self.db = sqlite3.connect(path, check_same_thread=False)
        self.db.execute("""CREATE TABLE IF NOT EXISTS nurture(
            id TEXT PRIMARY KEY, company TEXT, sequence TEXT,
            rescore_on TEXT, context_id TEXT, created REAL)""")
        self.db.commit()

    def enroll(self, company: str, maturity: str, context_id: str) -> dict:
        nid = new_id("nur")
        seq = "education-drip" if maturity == "low" else "value-drip"
        rescore = str(date.today() + timedelta(days=14))
        self.db.execute("INSERT INTO nurture VALUES (?,?,?,?,?,?)",
                        (nid, company, seq, rescore, context_id, time.time()))
        self.db.commit()
        return {"nurture_id": nid, "company": company, "sequence": seq,
                "rescore_on": rescore}
