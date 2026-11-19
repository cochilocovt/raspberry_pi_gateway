"""Run the ETO simulator acceptance over the desktop's local API proxy."""
import argparse
import json
import subprocess
import time
import urllib.error
import urllib.request
from pathlib import Path
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
RUNTIME = ROOT / "logs/eto-runtime"
BASE = "http://127.0.0.1:3080/api/"
OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))


class Client:
    def __init__(self, actor):
        self.origin = json.loads((RUNTIME / "app/app.json").read_text())["origin"]
        self.cookie = ""
        self.csrf = ""
        secret = (RUNTIME / "access" / actor).read_text().strip()
        body, headers = self.call("login", dict(username=actor, password=secret))
        self.cookie = headers["Set-Cookie"].split(";", 1)[0]
        self.csrf = body["csrf"]

    def call(self, route, payload=None, csrf=True):
        headers = {"Cookie": self.cookie, "Origin": self.origin, "Content-Type": "application/json"}
        if csrf:
            headers["X-ETO-CSRF"] = self.csrf
        body = json.dumps(payload).encode() if payload is not None else None
        with OPENER.open(urllib.request.Request(BASE + route, body, headers), timeout=6) as response:
            return json.load(response), response.headers

    def snapshot(self):
        return self.call("snapshot")[0]


def until(fn, timeout=18):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        value = fn()
        if value:
            return value
        time.sleep(0.25)
    raise RuntimeError("Acceptance condition timed out")


def request(state, action, **fields):
    return dict(cmd_id=str(uuid4()), epoch=state["epoch"], action=action, **fields)


def command(operator, cmd):
    start = time.monotonic()
    row, _ = operator.call("commands", cmd)
    def terminal():
        return next((r for r in operator.snapshot()["commands"] if r["id"] == cmd["cmd_id"]
                     and r["status"] not in {"sent", "accepted"}), None)
    result = until(terminal)
    print(f"{cmd['action']} {result['status']} in {time.monotonic()-start:.2f}s", flush=True)
    assert row["id"] == result["id"]
    assert result["status"] == "confirmed", result["reason"]
    return result


def expect_forbidden(client, payload, csrf=True):
    try:
        client.call("commands", payload, csrf)
    except urllib.error.HTTPError as exc:
        assert exc.code == 403
    else:
        raise AssertionError("Unauthorized request succeeded")


def docker(*args):
    subprocess.run(["docker", "compose", "--profile", "eto", *args], cwd=ROOT / "cloud",
                   check=True, capture_output=True, timeout=30)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--exercise-simulator", action="store_true", required=True)
    parser.add_argument("--recovery", action="store_true")
    parser.add_argument("--runs", type=int, default=4, choices=range(1, 6))
    args = parser.parse_args()
    viewer = Client("viewer")
    operator = Client("operator")
    state = until(lambda: (s := operator.snapshot()["state"])["fresh"] and s["armed"] and s)
    assert not state["run_id"], "Simulated machine already running"
    select = request(state, "select_recipe", recipe=2, revision=1)
    expect_forbidden(viewer, select)
    expect_forbidden(operator, select, csrf=False)
    command(operator, select)
    replay, _ = operator.call("commands", select)
    assert replay["status"] == "confirmed"

    state = operator.snapshot()["state"]
    command(operator, request(state, "start_test", recipe=2, revision=1))
    active = until(lambda: (s := operator.snapshot()["state"])["phase"] in {"press", "return", "settling"} and s)
    command(operator, request(active, "stop_after_stroke", run_id=active["run_id"]))
    until(lambda: not operator.snapshot()["state"]["run_id"])

    result_rows = []
    for index in range(args.runs):
        state = operator.snapshot()["state"]
        start = request(state, "start_test", recipe=2, revision=1)
        command(operator, start)
        active = until(lambda: (s := operator.snapshot()["state"])["run_id"] and s)
        if args.recovery and index == 0:
            docker("stop", "eto-app")
            try:
                time.sleep(7)
                docker("stop", "eto-mqtt")
                print("RESTART_PI_NOW: broker and ingest stopped; waiting 20 seconds", flush=True)
                time.sleep(20)
            finally:
                docker("start", "eto-mqtt")
                time.sleep(5)
                docker("start", "eto-app")
            until(lambda: operator.snapshot()["state"]["fresh"] if app_up() else False, timeout=30)
        run_id = active["run_id"]
        until(lambda: not operator.snapshot()["state"]["run_id"], timeout=100)
        def completed_results():
            result = operator.call("analytics?run_id=" + run_id)[0]
            return result if len(result["rows"]) == 31 else None
        details = until(completed_results)
        rows = details["rows"]
        assert sorted(r["stroke"] for r in rows) == list(range(31))
        assert all(r["force_n"] == max(point[1] for point in r["trace"]) for r in rows if r["trace"])
        assert [r["dose_g"] for r in rows if r["stroke"] in (9, 11)] == [0, None]
        group, = details["groups"]
        assert group["attempted"] == 30 and group["priming"] == 1 and group["invalid"] == 2
        print(f"run {run_id}: 31 unique ordered strokes, paired quality and trace verified", flush=True)
        result_rows.extend(rows)
    snapshot = operator.snapshot()
    assert not snapshot["gaps"] and not snapshot["integrity_conflicts"], "Unexpected report integrity flag"
    print(f"Verified {len(result_rows)} strokes over {args.runs} full runs.")


def app_up():
    try:
        with OPENER.open("http://127.0.0.1:3080/healthz", timeout=2) as response:
            return response.status == 200
    except OSError:
        return False


if __name__ == "__main__":
    main()
