"""Synthetic example. Requires only Python 3."""
import sqlite3

db = sqlite3.connect(":memory:")
db.execute("CREATE TABLE drafts (id TEXT PRIMARY KEY, state TEXT)")
db.execute("CREATE TABLE snapshots (decision TEXT PRIMARY KEY, channels TEXT)")
db.execute("CREATE TABLE bus (msg_id TEXT PRIMARY KEY, channels TEXT)")
db.execute("INSERT INTO drafts VALUES ('d1', 'approved')")

def publish(draft, decision, channels, crash=False):
    # Claim: only an approved draft moves to 'publishing', and the same
    # transaction records the publisher's choice once.
    with db:
        claimed = db.execute(
            "UPDATE drafts SET state = 'publishing' WHERE id = ? AND state = 'approved'",
            (draft,)).rowcount
        if claimed:
            db.execute("INSERT INTO snapshots VALUES (?, ?)", (decision, channels))
    state = db.execute("SELECT state FROM drafts WHERE id = ?", (draft,)).fetchone()[0]
    if not claimed and state != "publishing":
        return "skipped: " + state
    if crash:
        return "crashed in " + state
    # Send what was decided, not what this request asks for.
    snap = db.execute("SELECT channels FROM snapshots WHERE decision = ?",
                      (decision,)).fetchone()[0]
    # A stable id: the bus drops a repeat of the same decision.
    db.execute("INSERT OR IGNORE INTO bus VALUES (?, ?)", ("decision.made:" + decision, snap))
    db.execute("UPDATE drafts SET state = 'published' WHERE id = ?", (draft,))
    return "published to " + snap

print(publish("d1", "x1", "site", crash=True))
print(publish("d1", "x1", "site,telegram"))  # a late request with another choice
print(publish("d1", "x1", "site"))
count, sent = db.execute("SELECT count(*), max(channels) FROM bus").fetchone()
print(f"{count} message on the bus, channels: {sent}")
