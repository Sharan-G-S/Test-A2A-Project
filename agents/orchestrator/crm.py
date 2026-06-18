"""CRM store (MCP-like tool). Every lead lands here first, before any agent hop."""
import sqlite3
import time

from shared.a2a_types import new_id


class CRM:
    def __init__(self, path="crm.db"):
        self.db = sqlite3.connect(path, check_same_thread=False)
        self.db.execute("""CREATE TABLE IF NOT EXISTS contacts(
            id TEXT PRIMARY KEY, name TEXT, email TEXT, company TEXT,
            use_case TEXT, context_id TEXT, created REAL)""")
        self.db.commit()

    def upsert(self, lead: dict, context_id: str) -> str:
        email = lead.get("email", "")
        cur = self.db.execute("SELECT id FROM contacts WHERE email=?", (email,))
        row = cur.fetchone()
        if row:
            contact_id = row[0]
            self.db.execute(
                "UPDATE contacts SET name=?, company=?, use_case=?, context_id=? "
                "WHERE id=?",
                (lead.get("name"), lead.get("company"), lead.get("use_case"),
                 context_id, contact_id),
            )
        else:
            contact_id = new_id("ct")
            self.db.execute(
                "INSERT INTO contacts VALUES (?,?,?,?,?,?,?)",
                (contact_id, lead.get("name"), email, lead.get("company"),
                 lead.get("use_case"), context_id, time.time()),
            )
        self.db.commit()
        return contact_id
