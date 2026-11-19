# ETO & Dose Tester integration handoff

The simulator bench established that the Pi can read a PLC endpoint, publish to
the desktop, recover from outages, and supply fresh data to Grafana. The next
milestone is to read verified data from the actual ETO & Dose Tester through a
separate machine profile. The Codex chat **Review ETO dose tester files** and the
[machine-file assessment at IPC commit ec90228](https://github.com/cochilocovt/Contec_ipc_to_cloud/blob/ec90228d599c7bbc7aa61247c4391c625f23a243/docs/pump-test-rig/machine-file-review-2026-11-13.md)
are the starting evidence.

## What the machine review established

- The documented design uses an upper load cell to measure pressing force and a
  lower receiving cup and load cell to measure dispensed dose. The proposed
  100 N upper and 20 N lower assignment needs confirmation against the installed
  hardware and wiring.
- The ordered two-channel amplifier produces analog outputs. Confirm the
  configured output ranges, PLC analog input modules, scaling, and whole-chain
  force and dose repeatability at the required test values.
- The reviewed files establish a mechanical proposal and instrument orders.
  The installed PLC CPU, firmware, wiring, compatible protocol, and PLC/HMI
  programs remain unverified. KV-X310 and OPC UA are prior candidates.

## First machine milestone

1. Obtain the as-built PLC and HMI model and project versions, I/O schedule,
   installed axis and sensor details, and the approved test specification.
   Confirm the ETO metric, force and dose tolerances, simultaneous versus
   separate modes, priming, and dose settling criteria.
2. Verify both measurement channels locally with the machine team. The PLC
   should acquire force during the press and determine dose from stable cup
   readings before and after dispensing. Agree with the PLC programmer on a
   completed-stroke record that pairs force and dose with run/stroke identity,
   recipe and calibration references, and explicit validity.
3. Implement and test a read-only Pi profile using the verified PLC protocol
   and interface. Compare readings against the local HMI and references.
   Prove completed records survive gateway restarts or link loss through
   durable capture and idempotent ingestion before relying on cloud reports.

The existing simulator profile is the regression baseline. The bench's
one-second poll and in-memory MQTT buffer are suitable for its live display.
Capturing a force peak and retaining production stroke results require the PLC
measurement and durable transfer work above. Keep machine control and heartbeat
writes disabled during read-only commissioning. The PLC and its safety circuit
retain authority over motion, interlocks, and the E-stop. Remote requests are a
later milestone requiring plant approval and supervised tests.
