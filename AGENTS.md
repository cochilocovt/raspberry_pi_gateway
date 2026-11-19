# Raspberry Pi PLC-to-cloud gateway

Vaibhav owns this project. The Pi 5 reads a simulated PLC over Modbus TCP and publishes
to the desktop MQTT and TimescaleDB stack. The ETO simulator adds a separate broker and a custom dashboard. See
[open items](docs/log/open-items.md) and the [setup guide](docs/pi-setup.md).

The canonical Pi repository is [cochilocovt/raspberry_pi_gateway](https://github.com/cochilocovt/raspberry_pi_gateway).

## Lead and workers

- Start by reading `docs/log/open-items.md` and checking Git status. Fetch a configured
  remote and fast-forward only a clean, non-divergent checkout. State a short numbered
  plan with steps assigned to the lead, `terra_runner` or `terra_scout`.
- GPT-6.2 Sol owns design, safety, contracts, unclear debugging, live device access,
  review, explanations, commits and pushes. GPT-6.1 Terra at low effort fills both roles.
  The scout finds sourced facts read-only. The runner executes specified local tests,
  commands and hash/count-checked exact edits. Workers do not spawn other workers.
- Follow [the delegation workflow](docs/agent-workflow.md). Run at most three
  independent tasks at a time and keep one- or two-call tasks with the lead. Give
  workers self-contained briefs and verify their work independently. Record actual
  outcomes and measurements. On a permission denial, report the exact operation
  and partial changes. If a named role is unavailable, report that and work as lead.
- Finish by updating the timeline and open items, reviewing the diff for secrets,
  and committing. Push only to a configured and authorized Pi-project remote.

## Development

- Run `python -m pytest` in `gateway/` and `python -m unittest discover -s tools/tests -v`
  from the root. Validate Compose with `docker compose config --quiet` in `cloud/`.
- Run `python tools/check_home_lab.py --machine pi-sim-01` to check freshness as well as
  services. Keep the MQTT listener loopback-only until the LAN binding and firewall are
  scoped to the bench. Keep PostgreSQL and the ETO dashboard loopback-only. Add --eto to check the ETO services.
- Use ISO 8601 UTC with `Z`. Keep the existing [MQTT contract](docs/data-contract.md).
  Keep configs, secret material, staging artifacts and logs outside Git.

## Control boundary

Keep persistent control and heartbeat disabled. Allow temporary writes only to a known
bench simulator, with a dedicated MQTT identity and a deadline. Never add generic
register writes or bypass PLC interlocks. The PLC decides whether to act, and the E-stop
stays hardwired. An execution acknowledgement confirms a write, while telemetry confirms
a simulated state change. Real equipment and production writes require plant approval.
