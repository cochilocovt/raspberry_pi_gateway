"""Database transactions, event receipt and command state reconciliation."""
import json
import logging
from contextlib import closing
from pathlib import Path

import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from eto_gateway.pi import canonical, digest, mqtt_client
from eto_gateway import wire as w

log = logging.getLogger("eto.store")
LEAVES = ("state", "presence", "event")


def connect(cfg):
    return psycopg.connect(Path(cfg["dsn_file"]).read_text().strip(), row_factory=dict_row,
                           connect_timeout=3, autocommit=True)


def transition(db, command_id, status, reason=None, evidence=None):
    changed = db.execute("""
        UPDATE eto.commands SET status=%s,reason=%s,updated_at=now()
        WHERE id=%s AND status IS DISTINCT FROM %s RETURNING id
    """, (status, reason, command_id, status)).fetchone()
    if changed:
        db.execute("INSERT INTO eto.audit (command_id,status,reason,evidence) VALUES (%s,%s,%s,%s)",
                   (command_id, status, reason, evidence))


def reconcile(db):
    rows = db.execute("""SELECT id,body,status FROM eto.commands
                        WHERE status IN ('sent','accepted','unknown')
                        AND issued_at > now()-interval '7 days' FOR UPDATE""").fetchall()
    state = live(db)
    for row in rows:
        cmd = row["body"]
        linked = db.execute("""SELECT id,body FROM eto.events WHERE body->>'cmd_id'=%s
                              ORDER BY coalesce((body->>'seq')::bigint,0)""", (cmd["cmd_id"],)).fetchall()
        evidence = {item["body"]["kind"]: item for item in linked}
        receipt = evidence.get("receipt") or evidence.get("relay_rejected")
        started = evidence.get("run_started")
        ended = evidence.get("run_ended")
        if receipt and not receipt["body"].get("applied"):
            reason = receipt["body"]["reason"]
            status = {"expired": "expired", "already complete": "already_complete"}.get(reason, "rejected")
            transition(db, row["id"], status, reason, receipt["id"])
            continue
        if receipt:
            if row["status"] != "accepted":
                transition(db, row["id"], "accepted", None, receipt["id"])
            if cmd["action"] == "select_recipe" and state["fresh"] and w.utc(
                    state["sampled_ms"]) >= receipt["body"]["ts"] and (
                    state.get("recipe"), state.get("revision")) == (cmd["recipe"], cmd["revision"]):
                transition(db, row["id"], "confirmed", "active recipe verified", receipt["id"])
            elif cmd["action"] == "start_test" and started:
                transition(db, row["id"], "confirmed", f"run {started['body']['run_id']} started", started["id"])
            elif cmd["action"] == "stop_after_stroke" and ended:
                reason = ended["body"]["reason"]
                transition(db, row["id"], "confirmed" if reason == "operator stop" else "rejected", reason, ended["id"])
        elif w.ms() > cmd["expires_ms"] + 3000:
            transition(db, row["id"], "unknown", "awaiting durable simulator evidence")


def live(db):
    values = {row["name"]: row["body"] for row in db.execute("SELECT name,body FROM eto.live")}
    state = values.get("state", {}).copy()
    online = bool(values.get("presence", {}).get("online"))
    age = w.ms() - state.get("sampled_ms", 0)
    state.update(online=online, age_ms=age if state else None,
                 fresh=online and bool(state.get("plc")) and not state.get("clock_bad") and 0 <= age <= 5000)
    return state


def store_event(db, body):
    serialized = canonical(body)
    checksum = digest(serialized)
    try:
        with db.transaction():
            db.execute("INSERT INTO eto.events(id,sha256,body) VALUES (%s,%s,%s) ON CONFLICT(id) DO NOTHING",
                       (body["id"], checksum, Jsonb(body)))
            stored = db.execute("SELECT sha256 FROM eto.events WHERE id=%s", (body["id"],)).fetchone()
            accepted = stored["sha256"] == checksum
    except psycopg.errors.UniqueViolation:
        accepted = False
    if not accepted:
        db.execute("INSERT INTO eto.integrity(id,sha256) VALUES (%s,%s) ON CONFLICT DO NOTHING",
                   (body["id"], checksum))
        log.error("conflicting ETO event %s", body["id"])
        return None
    return dict(id=body["id"], sha256=checksum)


class Ingest:
    def __init__(self, cfg):
        self.cfg = cfg
        self.client = mqtt_client(cfg["ingest_mqtt"], "eto-desktop-ingest")
        self.client.on_connect = self.connected
        self.client.on_message = self.receive

    def start(self):
        settings = self.cfg["ingest_mqtt"]
        self.client.connect_async(settings["host"], settings["port"], keepalive=10)
        self.client.loop_start()

    def close(self):
        self.client.disconnect()
        self.client.loop_stop()

    def connected(self, client, userdata, flags, reason, properties):
        if not reason.is_failure:
            client.subscribe([(f"{w.ROOT}/{leaf}", 1) for leaf in LEAVES])

    def receive(self, client, userdata, message):
        leaf = message.topic.rsplit("/", 1)[-1]
        try:
            body = json.loads(message.payload)
            if not isinstance(body, dict):
                return
            with closing(connect(self.cfg)) as db:
                if leaf == "event":
                    receipt = store_event(db, body)
                    if receipt:
                        client.publish(w.ROOT + "/delivery/ack", canonical(receipt), qos=1)
                elif leaf in ("state", "presence"):
                    db.execute("""INSERT INTO eto.live (name,body) VALUES (%s,%s)
                                  ON CONFLICT (name) DO UPDATE SET body=excluded.body,received_at=now()""",
                               (leaf, Jsonb(body)))
                with db.transaction():
                    reconcile(db)
        except (ValueError, TypeError, KeyError, psycopg.Error) as exc:
            log.warning("ETO ingest could not process %s (%s)", leaf, type(exc).__name__)
