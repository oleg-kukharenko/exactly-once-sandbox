"""Exactly-once publishing, the sandbox version of example.py.

Two switches turn the safeguards off, so you can watch each bug happen:

  dedupe=False         the bus keeps a repeated decision: a double post
  from_snapshot=False  the send uses the channels of the current request,
                       not the ones the publisher decided

Synthetic data, SQLite from the standard library, no network.
"""
import sqlite3


def new_db():
    db = sqlite3.connect(":memory:")
    db.execute("CREATE TABLE drafts (id TEXT PRIMARY KEY, state TEXT)")
    db.execute("CREATE TABLE snapshots (decision TEXT PRIMARY KEY, channels TEXT)")
    db.execute("CREATE TABLE bus (seq INTEGER PRIMARY KEY, msg_id TEXT, channels TEXT)")
    return db


def add_draft(db, draft):
    with db:
        db.execute("INSERT INTO drafts VALUES (?, 'approved')", (draft,))


def publish(db, draft, decision, channels, crash=None, dedupe=True, from_snapshot=True):
    """crash: None, "after_claim" or "after_send" — where the process dies."""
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
    if crash == "after_claim":
        return "crashed in " + state
    if from_snapshot:
        # Send what was decided, not what this request asks for.
        channels = db.execute("SELECT channels FROM snapshots WHERE decision = ?",
                              (decision,)).fetchone()[0]
    msg_id = "decision.made:" + decision
    with db:
        # A stable id: the bus drops a repeat of the same decision.
        seen = db.execute("SELECT 1 FROM bus WHERE msg_id = ?", (msg_id,)).fetchone()
        dropped = dedupe and seen
        if not dropped:
            db.execute("INSERT INTO bus (msg_id, channels) VALUES (?, ?)", (msg_id, channels))
    if crash == "after_send":
        return "sent to " + channels + ", crashed before marking"
    with db:
        db.execute("UPDATE drafts SET state = 'published' WHERE id = ?", (draft,))
    if dropped:
        return "published; the bus dropped the repeat"
    return "published to " + channels


def bus(db):
    """Messages on the bus, in order: [(msg_id, channels), ...]."""
    return db.execute("SELECT msg_id, channels FROM bus ORDER BY seq").fetchall()


SCENARIOS = {
    # The process dies after the claim. A late retry arrives with another
    # choice of channels: only the snapshot keeps the publisher's choice.
    "late-retry": [
        dict(channels="site", crash="after_claim"),
        dict(channels="site,telegram"),
        dict(channels="site"),
    ],
    # The process dies after sending, before marking the draft. The retry
    # sends the same decision again: only the stable message id stops it.
    "redelivery": [
        dict(channels="site", crash="after_send"),
        dict(channels="site"),
    ],
}


def scenario(name, dedupe=True, from_snapshot=True):
    """Runs one scenario; returns (printed lines, messages on the bus)."""
    db = new_db()
    add_draft(db, "d1")
    out = [publish(db, "d1", "x1", dedupe=dedupe, from_snapshot=from_snapshot, **step)
           for step in SCENARIOS[name]]
    return out, bus(db)


if __name__ == "__main__":
    import sys
    flags = set(sys.argv[1:])
    if flags - {"--no-dedupe", "--no-snapshot"}:
        sys.exit("usage: python3 publish.py [--no-dedupe] [--no-snapshot]")
    for name in SCENARIOS:
        lines, messages = scenario(name, dedupe="--no-dedupe" not in flags,
                                   from_snapshot="--no-snapshot" not in flags)
        print(f"== {name}")
        for line in lines:
            print(line)
        for msg_id, channels in messages:
            print(f"bus: {msg_id} -> {channels}")
