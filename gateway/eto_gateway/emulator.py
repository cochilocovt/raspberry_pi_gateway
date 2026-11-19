"""Laptop-only ETO simulator with persisted results and command receipts."""
import argparse
import asyncio
import logging
import sqlite3
import time
from pathlib import Path
from uuid import UUID, uuid4

from pymodbus.constants import ExcCodes
from pymodbus.datastore import ModbusDeviceContext, ModbusServerContext
from pymodbus.server import StartAsyncTcpServer

from . import wire as w

log = logging.getLogger("eto.emulator")
FACTORS = (0, 10, 26, 48, 77, 100, 93, 72, 50, 29, 12, 0)
DURATIONS = {1: 0.25, 2: 0.75, 3: 0.35, 4: 0.55, 5: 0.15}


class Machine:
    def __init__(self, path, identity, mode="remote", fixture="demo", speed=1, capacity=w.SLOTS,
                 ready=True):
        self.source = UUID(identity).bytes
        self.epoch = uuid4().bytes
        self.remote = mode == "remote"
        self.ready = ready
        self.fixture = fixture
        self.speed = speed
        self.capacity = capacity
        self.db = sqlite3.connect(path)
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.executescript("""
            CREATE TABLE IF NOT EXISTS events (seq INTEGER PRIMARY KEY AUTOINCREMENT, body BLOB);
            CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value BLOB NOT NULL);
            CREATE TABLE IF NOT EXISTS receipts (id BLOB PRIMARY KEY, reason INTEGER NOT NULL);
        """)
        with self.db:
            identity_row = self.db.execute("SELECT value FROM meta WHERE key='source'").fetchone()
            if identity_row and identity_row[0] != self.source:
                raise ValueError("simulator identity does not match existing history")
            self.save("source", self.source)
            self.recipe = int(self.load("recipe", b"1"))
            self.phase = 0
            self.run = self.load("active", w.ZERO)
            self.stroke = int(self.load("stroke", b"-1"))
            self.stop_id = self.load("active_stop", w.ZERO)
            self.deadline = 0.0
            if self.run != w.ZERO:
                if self.stroke >= 0:
                    self.record(2, reason=12, flags=int(self.stroke == 0))
                self.stroke = max(0, self.stroke)
                self.finish(12)
            else:
                self.stroke = 0

    def load(self, key, default):
        row = self.db.execute("SELECT value FROM meta WHERE key=?", (key,)).fetchone()
        return row[0] if row else default

    def save(self, key, value):
        self.db.execute("INSERT OR REPLACE INTO meta VALUES (?,?)", (key, value))

    def record(self, kind, reason=0, flags=0, peak=0, dose=0, cmd=w.ZERO, trace=(0,) * 12):
        seq = self.db.execute("INSERT INTO events (body) VALUES (NULL)").lastrowid
        body = w.EVENT.pack(seq, kind, self.run, self.stroke, w.ms(), self.recipe, 1, flags, reason,
                            peak, dose, cmd, *trace)
        self.db.execute("UPDATE events SET body=? WHERE seq=?", (body, seq))
        self.db.execute("DELETE FROM events WHERE seq<=?", (seq - self.capacity,))

    def transition(self, phase):
        self.phase = phase
        self.deadline = time.monotonic() + DURATIONS.get(phase, 0) / self.speed

    def reset_idle(self):
        self.phase = 0
        self.run = w.ZERO
        self.stroke = 0
        self.stop_id = w.ZERO
        self.save("active", w.ZERO)
        self.save("active_stop", w.ZERO)
        self.save("stroke", b"0")

    def finish(self, reason):
        self.record(3, reason=reason, cmd=self.stop_id)
        self.reset_idle()
        self.phase = 7 if reason == 15 else 6

    def command(self, data):
        magic, cmd, epoch, issued, deadline, action, recipe, revision, run = w.COMMAND.unpack_from(data)
        if magic != w.MAGIC or cmd == w.ZERO or action not in (1, 2, 3):
            raise ValueError("invalid ETO envelope")
        with self.db:
            if self.db.execute("SELECT 1 FROM receipts WHERE id=?", (cmd,)).fetchone():
                return
            now = w.ms()
            if deadline <= now or not 0 < deadline - issued <= w.TTL_MS or issued > now + w.CLOCK_SKEW_MS:
                reason = 8
            elif epoch != self.epoch:
                reason = 9
            elif not self.remote:
                reason = 2
            else:
                reason = self.apply(action, recipe, revision, run, cmd)
            self.db.execute("INSERT INTO receipts VALUES (?,?)", (cmd, reason))
            self.record(4, reason=reason, cmd=cmd)
        log.info("request %s decision %s", w.uuid_text(cmd), w.REASONS[reason])

    def apply(self, action, recipe, revision, run, cmd):
        if action == 3:
            if self.run == w.ZERO:
                return 7 if self.phase == 6 else 6
            if run != self.run:
                return 6
            if self.stop_id != w.ZERO:
                return 3
            self.stop_id = cmd
            self.save("active_stop", cmd)
            return 1
        if self.run != w.ZERO:
            return 3
        if recipe not in w.RECIPES or revision != w.RECIPES[recipe]["revision"]:
            return 4
        if action == 1:
            self.recipe = recipe
            self.save("recipe", str(recipe).encode())
            return 1
        if self.recipe != recipe:
            return 4
        if not self.ready or self.phase not in (0, 6):
            return 5
        self.run = uuid4().bytes
        self.stroke = 0
        self.save("active", self.run)
        self.save("stroke", b"0")
        self.record(1, cmd=cmd)
        self.transition(1)
        return 1

    def result(self):
        peak = (3000 if self.recipe == 1 else 4020) + ((self.stroke * 37) % 123 - 61)
        before = 2540 + self.stroke * 25
        after = before + (100 if self.recipe == 1 else 190) + ((self.stroke * 17) % 13 - 6)
        flags = 7 if self.stroke == 0 else 6
        reason = 0
        demo = self.fixture == "demo"
        if self.fixture == "drift" or demo and self.stroke >= 12:
            peak += (self.stroke - 11) * 36
        if self.fixture == "outlier" or demo and self.stroke == 7:
            after += 80
        if self.fixture == "zero" or demo and self.stroke == 9:
            after = before
        if self.fixture == "unsettled" or demo and self.stroke == 11:
            flags &= ~4
            reason = 13
        if self.fixture == "force-invalid" or demo and self.stroke == 16:
            flags &= ~2
            reason = 14
        trace = tuple(round(peak * factor / 100) for factor in FACTORS)
        self.record(2, flags=flags, reason=reason, peak=max(trace), dose=after - before, trace=trace)

    def tick(self):
        if self.phase not in DURATIONS or time.monotonic() < self.deadline:
            return
        with self.db:
            if self.phase == 4:
                self.result()
                self.save("stroke", b"-1")
            if self.phase < 5:
                self.transition(self.phase + 1)
            elif self.stop_id != w.ZERO:
                self.finish(10)
            elif self.fixture == "fault" and self.stroke == 2:
                self.finish(15)
            elif self.stroke == w.RECIPES[self.recipe]["strokes"]:
                self.finish(11)
            else:
                self.stroke += 1
                self.save("stroke", str(self.stroke).encode())
                self.transition(2)

    def state(self):
        low, high = self.db.execute("SELECT min(seq),max(seq) FROM events").fetchone()
        flags = int(self.ready and self.phase != 7) | (2 if self.stop_id != w.ZERO else 0)
        flags |= 4 if self.phase == 7 else 0
        return w.words(w.STATE.pack(w.MAGIC, self.source, self.epoch, high or 0, low or 1, w.ms(),
                                    self.remote, self.phase, self.recipe, 1, self.stroke,
                                    w.RECIPES[self.recipe]["strokes"], self.run, flags))

    def slot(self, index):
        latest = self.db.execute("SELECT max(seq) FROM events").fetchone()[0] or 0
        seq = latest - (latest - 1 - index) % self.capacity
        row = self.db.execute("SELECT body FROM events WHERE seq=?", (seq,)).fetchone()
        return w.words(row[0] if row else b"", w.SLOT_WORDS)


class Device(ModbusDeviceContext):
    def __init__(self, machine):
        self.machine = machine

    def getValues(self, func_code, address, count=1):
        if func_code != 4:
            return ExcCodes.ILLEGAL_FUNCTION
        if address == 0 and count == len(w.words(bytes(w.STATE.size))):
            return self.machine.state()
        index, offset = divmod(address - w.HISTORY, w.SLOT_WORDS)
        if offset == 0 and count == w.SLOT_WORDS and 0 <= index < self.machine.capacity:
            return self.machine.slot(index)
        return ExcCodes.ILLEGAL_ADDRESS

    def setValues(self, func_code, address, values):
        if func_code != 16 or address != w.MAILBOX or len(values) != len(w.words(bytes(w.COMMAND.size))):
            return ExcCodes.ILLEGAL_ADDRESS
        try:
            self.machine.command(w.raw(values))
        except ValueError:
            return ExcCodes.ILLEGAL_VALUE
        return None


async def serve(args):
    machine = Machine(args.db, args.identity, args.mode, args.fixture, args.speed, ready=not args.not_ready)

    async def tick():
        while True:
            machine.tick()
            await asyncio.sleep(0.04)

    await asyncio.gather(tick(), StartAsyncTcpServer(
        context=ModbusServerContext(devices=Device(machine), single=True),
        address=(args.host, args.port),
    ))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", default=15021, type=int)
    parser.add_argument("--db", type=Path, required=True)
    parser.add_argument("--identity", required=True)
    parser.add_argument("--mode", choices=["local", "remote"], default="remote")
    parser.add_argument("--fixture", choices=["demo", "good", "drift", "outlier", "zero", "unsettled",
                                             "force-invalid", "fault"], default="demo")
    parser.add_argument("--speed", type=float, default=1)
    parser.add_argument("--not-ready", action="store_true")
    args = parser.parse_args()
    if not 0 < args.speed <= 20:
        parser.error("speed must be greater than zero and at most 20")
    logging.basicConfig(level=logging.INFO)
    try:
        asyncio.run(serve(args))
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
