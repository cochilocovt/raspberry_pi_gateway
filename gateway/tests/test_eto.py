"""Exercise the simulator's command boundaries and the relay's durable replay."""
from uuid import uuid4

from eto_gateway import wire as w
from eto_gateway.emulator import Machine
from eto_gateway.pi import Bridge, Spool, canonical, digest, eligibility


def get_state(machine):
    return w.decode_state(machine.state())


def envelope(machine, action, **overrides):
    cmd = dict(cmd_id=str(uuid4()), action=action, epoch=get_state(machine)["epoch"],
               issued_ms=w.ms(), expires_ms=w.ms() + 5000)
    cmd.update(overrides)
    return cmd


def invoke(machine, cmd):
    machine.command(w.encode_command(cmd))


def events(machine):
    return [w.decode_event(w.words(row[0]), w.uuid_text(machine.source))
            for row in machine.db.execute("SELECT body FROM events ORDER BY seq")]


def tick(machine, count=1):
    for _ in range(count):
        machine.deadline = 0
        machine.tick()


def test_select_start_stop_and_duplicate_after_restart(tmp_path):
    path = tmp_path / "laptop.sqlite3"
    source = str(uuid4())
    sim = Machine(path, source)
    select = envelope(sim, "select_recipe", recipe=2, revision=1)
    invoke(sim, select)
    assert get_state(sim)["recipe"] == 2
    start = envelope(sim, "start_test", recipe=2, revision=1)
    invoke(sim, start)
    invoke(sim, start)
    tick(sim, 5)
    assert get_state(sim)["phase"] == "press"
    stop = envelope(sim, "stop_after_stroke", run_id=get_state(sim)["run_id"])
    invoke(sim, stop)
    tick(sim, 4)
    result = events(sim)
    assert [r["kind"] for r in result].count("run_started") == 1
    assert [(r["stroke"], r["priming"]) for r in result if r["kind"] == "stroke"] == [(0, True), (1, False)]
    assert result[-1]["kind"] == "run_ended" and result[-1]["reason"] == "operator stop"
    assert result[-1]["cmd_id"] == stop["cmd_id"]
    sim.db.close()
    sim = Machine(path, source)
    invoke(sim, dict(start, epoch=get_state(sim)["epoch"]))
    assert events(sim) == result
    assert get_state(sim)["run_id"] is None


def test_expiry_local_and_wrong_run(tmp_path):
    sim = Machine(tmp_path / "sim.sqlite3", str(uuid4()), mode="local")
    invoke(sim, envelope(sim, "start_test", recipe=1, revision=1))
    assert events(sim)[-1]["reason"] == "LOCAL mode"
    sim.remote = True
    invoke(sim, envelope(sim, "start_test", expires_ms=w.ms()-100, recipe=1, revision=1))
    assert events(sim)[-1]["reason"] == "expired"
    invoke(sim, envelope(sim, "start_test", epoch=str(uuid4()), recipe=1, revision=1))
    assert events(sim)[-1]["reason"] == "session changed"
    invoke(sim, envelope(sim, "start_test", recipe=2, revision=1))
    assert events(sim)[-1]["reason"] == "recipe mismatch"
    invoke(sim, envelope(sim, "start_test", recipe=1, revision=1))
    invoke(sim, envelope(sim, "stop_after_stroke", run_id=str(uuid4())))
    assert events(sim)[-1]["reason"] == "run mismatch"
    assert get_state(sim)["run_id"] is not None


def test_paired_quality_fixture_and_history_rollover(tmp_path):
    sim = Machine(tmp_path / "sim.sqlite3", str(uuid4()), capacity=18)
    invoke(sim, envelope(sim, "start_test", recipe=1, revision=1))
    tick(sim, 5 * 25)
    state = get_state(sim)
    assert state["latest"] - state["oldest"] == 17
    retained = events(sim)
    assert retained[0]["seq"] == state["oldest"]
    by_stroke = {r["stroke"]: r for r in retained if r["kind"] == "stroke"}
    assert by_stroke[9]["dose_g"] == 0 and by_stroke[9]["dose_valid"]
    assert by_stroke[11]["dose_g"] is None and not by_stroke[11]["dose_valid"]
    assert by_stroke[16]["force_n"] is None and by_stroke[16]["trace"] == []
    assert by_stroke[24]["force_n"] == max(p[1] for p in by_stroke[24]["trace"])


def test_stroke_interrupted_without_duplicate(tmp_path):
    path = tmp_path / "sim.sqlite3"
    source = str(uuid4())
    sim = Machine(path, source)
    invoke(sim, envelope(sim, "start_test", recipe=1, revision=1))
    tick(sim, 5)
    assert get_state(sim)["phase"] == "press"
    sim.db.close()
    sim = Machine(path, source)
    result = events(sim)
    assert result[-2]["kind"] == "stroke" and result[-2]["reason"] == "interrupted"
    assert result[-2]["stroke"] == 1 and result[-2]["force_n"] is None
    assert result[-1]["kind"] == "run_ended" and result[-1]["reason"] == "interrupted"


def test_relay_persisted_cursor_and_commit_ack(tmp_path):
    path = tmp_path / "pi.sqlite3"
    spool = Spool(path)
    event = dict(id="demo:1", source="demo", seq=1)
    spool.add(event, 1)
    spool.db.close()
    spool = Spool(path)
    assert spool.after("demo") == 1
    spool.confirm(event["id"], "incorrect")
    assert spool.db.execute("SELECT count(*) FROM outbox").fetchone()[0] == 1
    spool.confirm(event["id"], digest(canonical(event)))
    assert spool.db.execute("SELECT count(*) FROM outbox").fetchone()[0] == 0
    assert spool.after("demo") == 1


def test_relay_state_gate(tmp_path):
    sim = Machine(tmp_path / "sim.sqlite3", str(uuid4()))
    cmd = envelope(sim, "start_test", recipe=1, revision=1)
    state = dict(get_state(sim), plc=True, online=True, armed=True, sampled_ms=w.ms())
    assert eligibility(cmd, state) is None
    assert eligibility(cmd, dict(state, sampled_ms=w.ms()-10_000)) == "state stale or clock mismatch"
    assert eligibility(cmd, dict(state, armed=False)) == "simulator writes disarmed"
    assert eligibility(cmd, dict(state, mode="LOCAL")) == "LOCAL mode"
    assert eligibility(cmd, dict(state, epoch=str(uuid4()))) == "session changed"


def test_clock_skew_preserves_the_ten_second_ttl(tmp_path):
    sim = Machine(tmp_path / "sim.sqlite3", str(uuid4()))
    future = w.ms() + 150
    invoke(sim, envelope(sim, "select_recipe", recipe=2, revision=1,
                         issued_ms=future, expires_ms=future + w.TTL_MS))
    assert events(sim)[-1]["applied"]
    invoke(sim, envelope(sim, "select_recipe", recipe=1, revision=1,
                         issued_ms=future, expires_ms=future + w.TTL_MS + 1))
    assert events(sim)[-1]["reason"] == "expired"


def test_relay_records_overrun_and_recovers_retained_slots(tmp_path):
    source = str(uuid4())
    sim = Machine(tmp_path / "sim.sqlite3", source)
    with sim.db:
        sim.db.execute("INSERT INTO sqlite_sequence (name,seq) VALUES ('events',1000)")
    invoke(sim, envelope(sim, "start_test", recipe=1, revision=1))
    bridge = Bridge.__new__(Bridge)
    bridge.source = source
    bridge.spool = Spool(tmp_path / "spool.sqlite3")
    bridge.regs = lambda address, count: sim.slot((address - w.HISTORY) // w.SLOT_WORDS)
    bridge.read_events(get_state(sim))
    assert bridge.spool.after(source) == 1002
    ids = [row[0] for row in bridge.spool.db.execute("SELECT id FROM outbox ORDER BY rowid")]
    assert ids == [f"gap:{source}:1:1000", f"{source}:1001", f"{source}:1002"]
