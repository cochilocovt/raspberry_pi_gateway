# Raspberry Pi PLC-to-cloud gateway

A Raspberry Pi 5 reads simulated PLCs on the spare laptop over Modbus TCP.
The Windows desktop stores results in TimescaleDB and serves the custom ETO
dashboard. The two simulator profiles use separate services and identities.

- **ETO bench.** Combined force and dose results, synthetic force traces,
  analytics, CSV export, and audited Select Recipe, Start Test, and Stop After
  This Stroke requests. The relay only writes during an armed simulator
  session. See the [ETO bench runbook](docs/eto-bench.md).
- **Original bench.** The installed `pi-sim-01` gateway reads only. Its
  three-device path and fault-recovery record remain available for regression.
  Grafana is retired from the active stack and its existing volume is retained.

The [machine handoff](docs/eto-dose-tester-handoff.md) covers the first
read-only milestone after the actual PLC and measurement chain are confirmed.
See [open items and owners](docs/log/open-items.md) and the
[session timeline](docs/log/timeline.md) for acceptance status.

## Project checks

- From the root, run `python -m unittest discover -s tools/tests -v`.
- In `gateway/`, run `python -m pytest`.
- From the root with `gateway` and `cloud/eto` on Python's module path, run
  `python -m unittest discover -s cloud/eto/tests -v`.
- In `cloud/eto/web/`, run `npm ci` and `npm run build`.
- In `cloud/`, run `docker compose --profile eto config --quiet`.

[Original Pi setup](docs/pi-setup.md) · [Original MQTT contract](docs/data-contract.md) · [Sol and Terra workflow](docs/agent-workflow.md)
