# Raspberry Pi PLC-to-cloud gateway

A Raspberry Pi 5 polls a simulated PLC over Modbus TCP. It publishes readings to
Mosquitto on the Windows desktop. Ingest stores them in TimescaleDB and Grafana
displays the machine state and trends.

**Bench milestone:** telemetry flows from the spare laptop through the Pi to the
Windows desktop. The installed gateway reads only. Start/Stop and heartbeat tests
use a separate simulator session.

**Bench status (2026-11-19):** the laptop → Pi → desktop path is commissioned
for simulator telemetry. The read-only Pi recovered from a process failure,
clean reboot, Ethernet loss and clean power restoration. The three-device
broker outage test recovered 104 complete polls with no gaps. See the
[acceptance record](docs/log/timeline.md) for the measured results and the
owner-accepted desktop reboot.

**Next phase:** integrate the [ETO & Dose Tester](docs/eto-dose-tester-handoff.md)
through a separate, read-only machine profile after the installed PLC interface
and measurement chain are confirmed.

- [First boot and deployment](docs/pi-setup.md)
- [Acceptance tests and fault recovery](docs/bench-acceptance.md)
- [Open items and who owns them](docs/log/open-items.md)
- [What carried over from the IPC](docs/decisions.md)
- [MQTT and database contract](docs/data-contract.md)
- [Working with Sol and Terra](docs/agent-workflow.md)

From the project root, run `python -m unittest discover -s tools/tests -v`.
Run `python -m pytest` in `gateway/` and `docker compose config --quiet` in
`cloud/`. Start with the Compose loopback defaults for a desktop-only smoke test.
