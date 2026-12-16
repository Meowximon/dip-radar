"""Manual actions on the ledger (run from the 'Manage signal' GitHub workflow).
Usage: python manage.py SIGNAL_ID ACTION VALUE REASON
ACTION: close (VALUE = exit price) | stop | t1 | t2 (VALUE = new level; creates an amendment)
The original levels are never changed: every change is a separate, timestamped ledger event."""
import os, sys
from datetime import datetime, timezone
import ledger as L

def main(argv):
    sid, action, value, reason = argv[1], argv[2], float(argv[3]), " ".join(argv[4:]) or "manual"
    lg = L.Ledger(os.path.join(os.path.dirname(os.path.abspath(__file__)), "docs", "ledger.jsonl"))
    ok, bad = lg.verify()
    if not ok:
        sys.exit("Ledger failed verification at event %s; nothing written." % bad)
    sig = L.replay(lg.events)[0].get(sid)
    if not sig:
        sys.exit("No such signal: " + sid)
    if sig["status"] == "CLOSED":
        sys.exit("Signal already closed.")
    now = datetime.now(timezone.utc)
    ts, date = now.isoformat(timespec="seconds"), now.date().isoformat()
    if action == "close":
        evs = []
        if sig["status"] == "OPEN" and sig["remaining"] > 1e-9:
            evs.append({"type": "EXIT_LEG", "signal_id": sid, "data": {"price": value, "fraction": sig["remaining"], "reason": "MANUAL", "date": date}})
        evs.append({"type": "NOTE", "signal_id": sid, "data": {"text": "Manual close: " + reason}})
        evs.append({"type": "CLOSED", "signal_id": sid, "data": {"reason": "MANUAL_CLOSE", "date": date, "ambiguous": False}})
    elif action in ("stop", "t1", "t2"):
        evs = [{"type": "AMENDMENT", "signal_id": sid, "data": {"field": action, "old": sig[action], "new": value, "reason": reason}}]
    else:
        sys.exit("Unknown action")
    lg.append(evs, ts)
    lg.save()
    print("Recorded", action, "for", sid)

if __name__ == "__main__":
    main(sys.argv)
