"""Versioned, emulator-only Modbus protocol. Addresses are zero based."""
import struct
import time
from datetime import datetime, timezone
from uuid import UUID

SLOTS = 1000
SLOT_WORDS = 60
HISTORY = 256
MAILBOX = 128
STATE = struct.Struct(">4s16s16sQQQBBBBHH16sB")
EVENT = struct.Struct(">QB16sHQBBBBhh16s12H")
COMMAND = struct.Struct(">4s16s16sQQBBB16s")
MAGIC = b"ETO1"
TTL_MS = 10_000
CLOCK_SKEW_MS = 2000
ZERO = bytes(16)
CALIBRATION = "SIM-CAL-1"
ROOT = "factory/pi-lab/eto-sim-01/eto/v1"
RECIPES = {
    1: dict(id=1, revision=1, name="Standard pump", strokes=24, force=[26, 34], dose=[0.85, 1.15]),
    2: dict(id=2, revision=1, name="High dose pump", strokes=30, force=[37, 44], dose=[1.65, 2.15]),
}
KINDS = {1: "run_started", 2: "stroke", 3: "run_ended", 4: "receipt"}
COMMANDS = {"select_recipe": 1, "start_test": 2, "stop_after_stroke": 3}
PHASES = ("ready", "priming", "press", "return", "settling", "result", "complete", "fault")
REASONS = (
    "", "applied", "LOCAL mode", "machine busy", "recipe mismatch", "machine not ready",
    "run mismatch", "already complete", "expired", "session changed", "operator stop",
    "complete", "interrupted", "dose unsettled", "force invalid", "fault",
)
POSITIONS_MM = (0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11)


def ms():
    return time.time_ns() // 1_000_000


def utc(value):
    return datetime.fromtimestamp(value / 1000, timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def uuid_text(data):
    return str(UUID(bytes=data)) if data != ZERO else None


def uuid_bytes(value):
    return UUID(value).bytes if value else ZERO


def words(data, count=None):
    count = count or (len(data) + 1) // 2
    return list(struct.unpack(f">{count}H", data.ljust(count * 2, b"\0")))


def raw(values):
    return struct.pack(f">{len(values)}H", *values)


def address(sequence, capacity=SLOTS):
    return HISTORY + ((sequence - 1) % capacity) * SLOT_WORDS


def decode_event(values, source):
    seq, kind, run, stroke, stamp, recipe, rev, flags, reason, force, dose, cmd, *trace = EVENT.unpack_from(raw(values))
    event = dict(id=f"{source}:{seq}", source=source, seq=seq, kind=KINDS[kind], run_id=uuid_text(run),
                 stroke=stroke, ts=utc(stamp), recipe=recipe, revision=rev, calibration=CALIBRATION,
                 reason=REASONS[reason], cmd_id=uuid_text(cmd))
    if kind == 2:
        event.update(priming=bool(flags & 1), force_valid=bool(flags & 2), dose_valid=bool(flags & 4),
                     force_n=force / 100 if flags & 2 else None, dose_g=dose / 100 if flags & 4 else None,
                     trace=[[x, y / 100] for x, y in zip(POSITIONS_MM, trace)] if flags & 2 else [])
    if kind == 4:
        event["applied"] = reason == 1
    return event


def decode_state(values):
    magic, source, epoch, newest, oldest, sampled, mode, phase, recipe, revision, stroke, total, run, flags = STATE.unpack_from(raw(values))
    if magic != MAGIC or source == ZERO or epoch == ZERO:
        raise ValueError("ETO simulator identity missing")
    return dict(source=uuid_text(source), epoch=uuid_text(epoch), latest=newest, oldest=oldest,
                plc_clock_ms=sampled, mode="REMOTE" if mode else "LOCAL", phase=PHASES[phase],
                recipe=recipe, revision=revision, stroke=stroke, total=total, run_id=uuid_text(run),
                ready=bool(flags & 1), stopping=bool(flags & 2), fault=bool(flags & 4))


def encode_command(msg):
    return COMMAND.pack(MAGIC, uuid_bytes(msg["cmd_id"]), uuid_bytes(msg["epoch"]), msg["issued_ms"], msg["expires_ms"],
                        COMMANDS[msg["action"]], msg.get("recipe", 0), msg.get("revision", 0),
                        uuid_bytes(msg.get("run_id")))
