# Open items

| Work | Owner | Status |
|---|---|---|
| P01. Bootstrap a separate Git repository from IPC `ec90228` | Sol | Complete locally |
| P02. Configure roles and verify the fresh-chat handoff | Sol, Terra | Both roles dispatched. First work commands blocked by Windows policy. Lead completed the edits and checks. |
| P03. Image the card, connect Ethernet and power, establish trusted SSH | Vaibhav, then Sol | Complete. Key-based SSH works, and the owner confirmed the US keyboard and console login. |
| P04. Start the desktop stack and bind MQTT to the scoped LAN | Sol | Complete for the desktop bench. MQTT and the temporary simulator use the desktop Wi-Fi address and Pi-scoped firewall rules. Grafana and PostgreSQL stay on loopback. |
| P04. Bring the spare laptop onto the bench LAN and run the dedicated simulator | Vaibhav, then Sol | Awaiting the powered-on laptop and its current IPv4 address. The desktop simulator is running meanwhile. |
| P05. Validate the unit on the Pi and deploy the read-only service | Sol | Complete on the Pi. The pinned release and dependencies are installed, native unit validation passed and the service is enabled. |
| P06. Prove three-device telemetry, replay, simulator control, and service recovery | Sol | Pi-to-desktop tests passed for telemetry, one-minute replay, process recovery, reboot, PLC disconnection, and isolated simulator control. Final laptop-to-Pi-to-desktop acceptance is pending. |
| P06. Disconnect and reconnect Ethernet, restore power, and choose a desktop reboot window | Vaibhav, with Sol observing | Stable bench telemetry verified. Awaiting an owner-attended window. |
| P06. Capture evidence and remove temporary test access | Sol | Pi staging uploads and temporary control processes cleaned up. Await laptop cutover before removing the desktop simulator and its rule. |

The dedicated Pi milestone comes first. Real PLC and production-cloud work are
tracked in [decisions](../decisions.md). The Pi repository starts local. A push
depends on an authorized remote for this project.

## Next hands-on steps

1. Bring the spare laptop back onto the trusted bench network and provide its
   current IPv4 address for the final simulator.
2. Coordinate the Pi Ethernet, cold power restoration and desktop reboot checks
   with Sol observing. Leave the current boot storage attached.
