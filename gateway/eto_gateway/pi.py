"""Pi reader and durable relay for the pinned ETO laptop emulator."""
import argparse
import hashlib
import json
import logging
import queue
import signal
import sqlite3
import struct
import threading
import time
from pathlib import Path
from uuid import UUID

import paho.mqtt.client as mqtt
from pymodbus.client import ModbusTcpClient
from pymodbus.exceptions import ModbusException

from . import wire as w

log = logging.getLogger("eto.pi")


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def digest(body):
    return hashlib.sha256(body.encode()).hexdigest()


def mqtt_client(settings, client_id):
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=client_id)
    client.username_pw_set(settings["username"], Path(settings["password_file"]).read_text().strip())
    client.tls_set(ca_certs=settings["ca_file"])
    client.max_queued_messages_set(128)
    return client


def eligibility(command, state):
    action = command["action"]
    if not state or not state.get("online") or not state.get("plc"):
        return "simulator offline"
    if state.get("clock_bad") or not 0 <= w.ms() - state["sampled_ms"] <= 5000:
        return "state stale or clock mismatch"
    if not state["armed"]:
        return "simulator writes disarmed"
    if state["epoch"] != command["epoch"]:
        return "session changed"
    if state["mode"] != "REMOTE":
        return "LOCAL mode"
    if action == "stop_after_stroke":
        if not state["run_id"]:
            return "already complete"
        if state["run_id"] != command["run_id"]:
            return "run mismatch"
        return "already stopping" if state["stopping"] else None
    if state["run_id"]:
        return "machine busy"
    if action == "start_test":
        if (state["recipe"], state["revision"]) != (command["recipe"], command["revision"]):
            return "recipe mismatch"
        if not state["ready"] or state["fault"]:
            return "machine not ready"
    return None


class Spool:
    def __init__(self, path):
        self.db = sqlite3.connect(path)
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("PRAGMA synchronous=FULL")
        self.db.executescript("""
            CREATE TABLE IF NOT EXISTS cursor (source TEXT PRIMARY KEY, seq INTEGER NOT NULL);
            CREATE TABLE IF NOT EXISTS outbox (id TEXT PRIMARY KEY, body TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS attempted (id TEXT PRIMARY KEY, expires INTEGER NOT NULL);
        """)

    def after(self, source):
        row = self.db.execute("SELECT seq FROM cursor WHERE source=?", (source,)).fetchone()
        return row[0] if row else 0

    def add(self, event, cursor=None):
        body = canonical(event)
        with self.db:
            self.db.execute("INSERT INTO outbox VALUES (?,?)", (event["id"], body))
            if cursor is not None:
                self.db.execute("INSERT OR REPLACE INTO cursor VALUES (?,?)", (event["source"], cursor))

    def confirm(self, event_id, checksum):
        with self.db:
            row = self.db.execute("SELECT body FROM outbox WHERE id=?", (event_id,)).fetchone()
            if row and digest(row[0]) == checksum:
                self.db.execute("DELETE FROM outbox WHERE id=?", (event_id,))

    def attempt(self, command):
        with self.db:
            self.db.execute("DELETE FROM attempted WHERE expires<?", (w.ms() - 60_000,))
            return self.db.execute("INSERT OR IGNORE INTO attempted VALUES (?,?)",
                                   (command["cmd_id"], command["expires_ms"])).rowcount == 1


class Bridge:
    def __init__(self, cfg):
        self.cfg = cfg
        self.source = str(UUID(cfg["source"]))
        self.plc = ModbusTcpClient(cfg["plc_host"], port=15021, timeout=0.45, retries=0)
        self.spool = Spool(cfg["db"])
        self.inbox = queue.Queue(maxsize=256)
        self.sent = {}
        self.stop = threading.Event()
        self.up = threading.Event()
        self.client = mqtt_client(cfg["mqtt"], "eto-sim-01-pi")
        self.client.will_set(w.ROOT + "/presence", "{\"online\":false}", qos=1, retain=True)
        self.client.on_connect = self.connected
        self.client.on_disconnect = self.disconnected
        self.client.on_message = self.received

    def connected(self, client, userdata, flags, reason, properties):
        if not reason.is_failure:
            client.subscribe([(w.ROOT + "/cmd", 1), (w.ROOT + "/delivery/ack", 1)])
            client.publish(w.ROOT + "/presence", "{\"online\":true}", qos=1, retain=True)
            self.up.set()

    def disconnected(self, *args):
        self.up.clear()

    def received(self, client, userdata, message):
        if not message.retain:
            try:
                self.inbox.put_nowait((message.topic, message.payload))
            except queue.Full:
                log.warning("inbox full; event delivery will retry and commands can expire")

    def regs(self, address, count):
        reply = self.plc.read_input_registers(address, count=count, device_id=1)
        if reply.isError() or len(reply.registers) != count:
            raise ValueError("invalid ETO read response")
        return reply.registers

    def armed(self):
        try:
            expiry = int(Path(self.cfg["arm_file"]).read_text())
            return w.ms() < expiry <= w.ms() + 3_600_000
        except (OSError, ValueError):
            return False

    def state(self):
        state = w.decode_state(self.regs(0, (w.STATE.size + 1) // 2))
        if state["source"] != self.source:
            raise ValueError("ETO simulator pin mismatch")
        now = w.ms()
        state.update(online=True, plc=True, sampled_ms=now, armed=self.armed(),
                     clock_bad=abs(state["plc_clock_ms"] - now) > 2000)
        return state

    def read_events(self, state):
        cursor = self.spool.after(self.source)
        if state["latest"] < cursor:
            raise ValueError("simulator history regressed")
        if cursor + 1 < state["oldest"]:
            end = state["oldest"] - 1
            self.spool.add(dict(id=f"gap:{self.source}:{cursor+1}:{end}", kind="gap", source=self.source,
                                first=cursor+1, last=end, ts=w.utc(w.ms())), end)
            cursor = end
        for seq in range(cursor + 1, min(state["latest"], cursor + 32) + 1):
            event = w.decode_event(self.regs(w.address(seq), w.SLOT_WORDS), self.source)
            if event["seq"] != seq:
                return
            self.spool.add(event, seq)

    def reject(self, cmd, reason):
        self.spool.add(dict(id=f"pi:{cmd['cmd_id']}", kind="relay_rejected", source=self.source,
                            cmd_id=cmd["cmd_id"], ts=w.utc(w.ms()), reason=reason))

    def dispatch(self, cmd):
        w.encode_command(cmd)
        now = w.ms()
        if not now - 60_000 < cmd["expires_ms"] <= now + w.TTL_MS + w.CLOCK_SKEW_MS:
            return
        if not self.spool.attempt(cmd):
            return
        if (cmd["expires_ms"] <= w.ms() or not 0 < cmd["expires_ms"] - cmd["issued_ms"] <= w.TTL_MS
                or cmd["issued_ms"] > now + w.CLOCK_SKEW_MS):
            self.reject(cmd, "expired")
            return
        try:
            state = self.state()
        except (ModbusException, OSError, ValueError):
            self.reject(cmd, "simulator offline or identity mismatch")
            return
        reason = eligibility(cmd, state)
        if reason:
            self.reject(cmd, reason)
            return
        if not self.up.is_set() or not self.armed():
            self.reject(cmd, "relay disconnected or disarmed")
            return
        try:
            response = self.plc.write_registers(w.MAILBOX, w.words(w.encode_command(cmd)), device_id=1)
            if response.isError():
                log.warning("emulator write response uncertain for %s", cmd["cmd_id"])
        except (ModbusException, OSError):
            log.warning("emulator command outcome uncertain for %s", cmd["cmd_id"])

    def drain(self):
        for _ in range(96):
            try:
                topic, body = self.inbox.get_nowait()
            except queue.Empty:
                return
            try:
                msg = json.loads(body)
                if not isinstance(msg, dict):
                    raise ValueError("expected JSON object")
                if topic.endswith("/delivery/ack"):
                    self.spool.confirm(msg["id"], msg["sha256"])
                    self.sent.pop(msg["id"], None)
                elif topic.endswith("/cmd"):
                    self.dispatch(msg)
            except (KeyError, TypeError, ValueError, OverflowError, struct.error):
                log.warning("invalid ETO message")

    def replay(self):
        if not self.up.is_set():
            return
        now = time.monotonic()
        for event_id, body in self.spool.db.execute("SELECT id,body FROM outbox ORDER BY rowid LIMIT 96"):
            if now - self.sent.get(event_id, -100) < 3:
                continue
            info = self.client.publish(w.ROOT + "/event", body, qos=1)
            if info.rc != mqtt.MQTT_ERR_SUCCESS:
                break
            self.sent[event_id] = now

    def run(self):
        cfg = self.cfg["mqtt"]
        self.client.connect_async(cfg["host"], cfg["port"], keepalive=10)
        self.client.loop_start()
        next_poll = 0.0
        warned = False
        try:
            while not self.stop.is_set():
                self.drain()
                if time.monotonic() >= next_poll:
                    next_poll = time.monotonic() + 1
                    try:
                        state = self.state()
                        self.read_events(state)
                        warned = False
                    except (ModbusException, OSError, ValueError) as e:
                        self.plc.close()
                        state = dict(online=True, plc=False, armed=False, sampled_ms=w.ms())
                        if not warned:
                            log.warning("ETO read unavailable: %s", e)
                            warned = True
                    if self.up.is_set():
                        self.client.publish(w.ROOT + "/state", canonical(state), qos=1, retain=True)
                self.replay()
                self.stop.wait(0.12)
        finally:
            if self.up.is_set():
                self.client.publish(w.ROOT + "/presence", "{\"online\":false}", qos=1, retain=True).wait_for_publish(2)
            self.client.disconnect()
            self.client.loop_stop()
            self.plc.close()
            self.spool.db.close()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", type=Path, required=True)
    cfg = json.loads(parser.parse_args().config.read_text())
    logging.basicConfig(level=logging.INFO)
    bridge = Bridge(cfg)
    for signum in (signal.SIGTERM, signal.SIGINT):
        signal.signal(signum, lambda *_: bridge.stop.set())
    bridge.run()


if __name__ == "__main__":
    main()
