# Decisions

## 2026-11-19 · Seed from the tested IPC

Imported selected tracked files from [Contec_ipc_to_cloud at ec90228](https://github.com/cochilocovt/Contec_ipc_to_cloud/tree/ec90228d599c7bbc7aa61247c4391c625f23a243).
The Pi project has independent Git history and Compose volumes. Keep Windows IPC
servicing, credentials, deployment files, and commissioning artifacts in the IPC
project. Change the deployment layer and bench identity. Keep the MQTT contract,
PLC tag map, control logic, dependency pins, and schema inherited from the IPC.

## 2026-11-19 · One Pi for the gateway

Use the Pi 5 (4 GB), Raspberry Pi OS Lite (64-bit), wired home LAN, and `systemd`.
The desktop hosts the cloud stack. The spare laptop supplies the final simulation
endpoint. Use the Pi-specific defaults `pi-lab/pi-sim-01` and `gw-pi-sim-01`.
Keep persistent control and heartbeat disabled.

## 2026-11-19 · Keep ingest's persistent MQTT session

The IPC test lost 30 samples when replay got ahead of ingest. IPC commit `b34d4b0`
fixed the observed loss by retaining the ingest subscription. Preserve its fixed
client ID, `clean_session=False`, and broker persistence. The Pi still buffers in
RAM. Power loss and process failure can lose unflushed samples. As in the IPC
test, verify sequences over a bounded outage window with a continuously running
gateway and PLC. This bench test provides evidence for that window.

The first Pi-project desktop retest lost sequence 28 while ingest was stopping.
Ingest now disconnects and stops its MQTT loop, then drains accepted messages
into the healthy database for up to five seconds before closing it. The window
after this change stored 121 complete polls with zero gaps. The shutdown drain
depends on a healthy database and graceful termination.

## 2026-11-19 · Sol leads, Terra handles bounded work

Set GPT-6.2 Sol to medium and set both GPT-6.1 Terra roles to low. Keep the prior
division of responsibilities, handoffs, independent acceptance and scorecard.
Configure three concurrent workers at most and a nesting depth of one.

## After the bench

1. Verify a supported read-only protocol and map on the spare Keyence KV-8000.
2. For the client KV-X310, confirm firmware and fitted modules, the approved OPC UA
   endpoint and node map, PLC program, network separation, and per-stroke force
   and dose evidence. See the IPC project's [client notes](https://github.com/cochilocovt/Contec_ipc_to_cloud/tree/ec90228d599c7bbc7aa61247c4391c625f23a243/docs/pump-test-rig).
3. Scope production TLS, per-device identity and topic access, operator auth,
   auditing, and telemetry confirmation. The machine owner and plant IT approve
   the deployment. The PLC retains interlocks, Local/Remote, and link-loss behavior.
