# Bench acceptance

Sol owns live testing and records UTC windows, evidence paths, exit codes, and
pass, fail or pending for each row. Vaibhav handles cable and power actions.
Terra Runner can run specified local read-only checks and summarize the evidence.

## Telemetry and replay

1. Bring up the dedicated laptop simulator and installed read-only Pi service.
   Check seven named metrics, UTC and stable values from the simulator, MQTT
   `state` and `status`, database rows and all nine Grafana panels. Use
   `http://127.0.0.1:3001/d/ipc-machine` on the desktop and check the datasource
   and default machine `pi-sim-01`.
2. From the new repository root run
   `gateway/.venv/Scripts/python.exe tools/check_home_lab.py --machine pi-sim-01 --max-age-s 30`.
   Verify Pi clock sync, Windows Time, and the database's current UTC. Investigate
   future timestamps using raw values and measured offsets. The age gate remains
   zero to 30 seconds.
3. Record a UTC window with at least 20 consecutive polls. With the four services
   healthy, stop ingest, stop only the Pi project's Mosquitto for 60 seconds,
   then start Mosquitto. Keep the simulator and gateway running throughout.
   Verify the Pi reconnects and resumes publishing telemetry before starting
   ingest. Include a few polls on both sides of the outage. Query the whole
   window after ingest catches up. Verify timestamps straddle the outage and
   there are zero sequence gaps and zero incomplete samples. Record duplicates
   separately. The initial ingest subscription has to exist before the outage.

From the repo root on Windows, replace the placeholder times with recorded UTC
bounds. Select one continuous gateway process in each query.

```powershell
$fromUtc = '<start UTC with Z>'
$toUtc = '<end UTC with Z>'
Get-Content -Raw tools/check_telemetry_window.sql |
  docker compose -f cloud/docker-compose.yml exec -T timescaledb psql -X `
    -v ON_ERROR_STOP=1 -v machine=pi-sim-01 -v "from_utc=$fromUtc" `
    -v "to_utc=$toUtc" -v min_samples=20 -U factory -d factory -f -
```

## Failure and unattended recovery

| Scenario | Evidence to collect |
|---|---|
| Simulator stopped and restored | Gateway stays online, retained state says `plc: unreachable`, then reports `plc: ok` and fresh data. |
| Wired cable disconnected and reconnected | Watch broker status from the desktop. Leave the cable out until the Pi's retained Last Will says offline. Reconnect, then verify polling and publishing within two minutes. The wired-only setup avoids a Wi-Fi fallback. |
| Gateway process failure | Record the service MainPID and boot ID. Kill only the verified main process using `sudo systemctl kill --signal=KILL --kill-whom=main pi-gateway.service`. Observe a different PID on the same boot, an active service, and fresh data. |
| Pi reboot and cold startup | After a controlled reboot, verify a new boot ID and fresh telemetry before SSH login. Repeat after a clean shutdown and physical power restoration. Record any separately approved abrupt bench cut separately. No replay is promised across process loss. |
| Desktop recovery | Wait for the agreed reboot window, then verify the owner's expected Docker sign-in behavior, all four services, retained volumes, and fresh telemetry. Record the point at which each service actually resumed. |

## Simulator-only command checks

1. With the durable service running, send one Start to `pi-lab/pi-sim-01` using
   `tools/send_command.py` with explicit `--site pi-lab --machine pi-sim-01 --port 18883`
   and the proper broker host. Observe a matching rejection for disabled control
   and fresh stopped telemetry.
2. For writes run a fresh simulator on the Pi's loopback `127.0.0.1:15021` from
   the reviewed tools source, in REMOTE mode with the six-second timeout. Verify
   its process, port and arguments. Make a temporary in-memory copy of the
   reviewed example configuration in a supervised process. Assert the loopback
   endpoint and inherited allowlist before overriding the identity to
   `pi-lab/pi-control-check` with client ID `gw-pi-control-check` and enabling
   control and heartbeat. Terminate the process after at most four minutes.
   Start a separate read-only observer against that same simulator with an
   additional unique identity so it can see stopped/fault telemetry after the
   temporary control gateway exits. Keep the installed service on its
   read-only configuration and usual simulator endpoint.
3. Send allowlisted `motor_start` and `motor_stop` at QoS 1 without retaining the
   message. Check `accepted`, `executed` and the subsequent telemetry transition.
   Replay the same Start payload and `cmd_id` after Stop. Check one executed ack
   for the ID and a duplicate rejection with the simulator still stopped. In
   separate requests send an expired timestamp, excessive TTL, missing UTC
   offset and an unknown command. Verify each verdict and the absence of motion.
4. Start the verified simulator in LOCAL, observe LOCAL telemetry, and check
   that Start is rejected. Restore REMOTE and start once more. Stop the
   temporary gateway to stop its heartbeat and observe `motor_running=false`
   and `fault_code=9` through the read-only observer. Measure the observed
   interval, including polling and transport delay.
5. Query `command_events` by the test command ID and check the matching rows
   in `commands` for valid audit payloads. Use event history for duplicate
   acknowledgements, since the latest command status can be the later rejection.
   Invalid timestamps may leave only the rejection event. Stop the observer
   and simulator, discard temporary config, and verify the durable config has
   both control and heartbeat disabled.

Retain lab volumes and record the final scope of SSH access and firewall rules.
Remove temporary rules, accounts or credentials created for testing. Record
the exact remaining physical or approval dependencies in
[open items](log/open-items.md).
