# Data contract

The gateway, cloud services and future web app use this contract. The tag map in
`gateway.yaml` is machine-specific. The Pi bench defaults to `pi-lab/pi-sim-01`.
The payloads below use the original IPC examples.

## Topics

```
factory/{site}/{machine_id}/telemetry   gateway → cloud   every poll, QoS 1
factory/{site}/{machine_id}/state       gateway → cloud   retained latest snapshot
factory/{site}/{machine_id}/status      gateway → cloud   retained online/offline (Last Will)
factory/{site}/{machine_id}/cmd         cloud → gateway   QoS 1
factory/{site}/{machine_id}/cmd/ack     gateway → cloud   QoS 1
```

## Telemetry

```json
{
  "ts": "2026-10-31T01:15:12.250Z",
  "machine_id": "press-01",
  "seq": 18234,
  "metrics": {
    "motor_running": true,
    "motor_speed_rpm": 1450,
    "motor_current_a": 12.4,
    "spindle_temp_c": 61.2,
    "mode": "REMOTE",
    "part_count": 3482,
    "fault_code": 0
  }
}
```

- `ts` is UTC with `Z`.
- `seq` increases by one per poll and restarts at 1 when the gateway restarts. A gap without a restart means lost messages.
- Counters such as `part_count` are cumulative. A later reading carries the latest total even when an earlier sample is missing.
- `state` carries the same fields plus `"plc": "ok"`, or `"plc": "unreachable"` with no metrics when a read fails.

## Status

```json
{"state": "online", "ts": "2026-11-03T15:33:01.013Z"}
```

`offline` is published on clean shutdown, and by the broker as the Last Will if the gateway dies.

## Command

```json
{
  "cmd_id": "c7f3a2e1-4b2d-4e8a-9f1c-2d6b8e0a7c11",
  "command": "motor_start",
  "params": { "motor": "M1" },
  "issued_by": "operator@client.com",
  "issued_at": "2026-10-31T01:15:20Z",
  "expires_at": "2026-10-31T01:15:30Z"
}
```

- `cmd_id`: unique string up to 64 characters. The gateway rejects duplicates in its 1,000-ID in-memory cache, which resets at process restart.
- `command`: must be listed under `control.commands` in the gateway config.
- `expires_at`: ISO 8601 with a UTC offset, in the future, and no more than `max_ttl_s` away (default 30 s).
- `params` is carried for the audit trail; the current gateway ignores it.

## Acknowledgement

```json
{"cmd_id": "c7f3a2e1-...", "status": "rejected", "reason": "machine in LOCAL mode", "ts": "2026-10-31T01:15:20.410Z"}
```

| status | meaning |
|---|---|
| `accepted` | passed every gateway check; about to write |
| `executed` | the write to the PLC succeeded (not proof the machine moved) |
| `rejected` | failed a check or the PLC write failed; `reason` says which |
| `expired` | arrived after `expires_at` |

A valid command produces two acks: `accepted` then `executed` (or `rejected` if the write fails).

## Tag map

```yaml
read:
  motor_running:   { type: coil,    address: 0 }
  motor_current_a: { type: holding, address: 101, scale: 0.1 }
  mode:            { type: holding, address: 103, enum: { 0: LOCAL, 1: REMOTE } }
  part_count:      { type: holding, address: 104, format: uint32 }
control:
  commands:
    motor_start: { type: coil, address: 10, pulse_ms: 500 }
```

- `type`: `coil`, `discrete`, `holding` or `input`.
- `format` (registers only): `uint16` (default), `int16`, `uint32`, `int32`, `float32`. Two-word formats use big-endian word order; change the decoder if the PLC differs.
- Addresses are 0-based protocol addresses. Holding register 40101 in PLC documentation is usually address 100 here.
- Commands are either a coil (pulsed or set to a fixed `value`) or a holding register with a fixed `value`. The cloud cannot pass a value.

## Database (TimescaleDB)

The schema lives in [`cloud/db/init/01-schema.sql`](../cloud/db/init/01-schema.sql); the ingest service in `cloud/ingest/` fills it.

| Table | One row per | Filled from |
|---|---|---|
| `telemetry` (hypertable) | metric per reading: numbers and booleans (0/1) in `value`, enums in `value_text` | `telemetry` |
| `gateway_status` | gateway, latest online/offline | `status` (including the Last Will) |
| `commands` | command, with its latest status | `cmd`, then updated by `cmd/ack` |
| `command_events` | ack, exactly as received | `cmd/ack` |

`commands` plus `command_events` are the audit log. `confirmed` is meant to be set by the backend when telemetry shows the expected change; nothing sets it yet. Grafana reads through a separate `grafana_reader` login that can only `SELECT`.
