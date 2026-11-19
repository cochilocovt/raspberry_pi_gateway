# Open items

| Work | Owner | Status |
|---|---|---|
| P01. Bootstrap a separate Git repository from IPC `ec90228` | Sol | Complete locally |
| P02. Configure roles and verify the fresh-chat handoff | Sol, Terra | Both roles dispatched. First work commands blocked by Windows policy. Lead completed the edits and checks. |
| P03. Image the card, connect Ethernet and power, establish trusted SSH | Vaibhav, then Sol | Complete. Key-based SSH works, and the owner confirmed the US keyboard and console login. |
| P04. Start the desktop stack and bind MQTT to the scoped LAN | Sol | Complete. MQTT is on desktop Wi-Fi with a Pi-scoped firewall rule. Grafana and PostgreSQL stay on loopback. The laptop could not reach the three desktop listeners in the isolation check. |
| P04. Bring the spare laptop onto the bench LAN and run the dedicated simulator | Vaibhav, then Sol | Complete. The dedicated automatic simulator runs on the laptop's Wi-Fi at `192.168.1.10:15020` with Pi-only access verified from the Pi and desktop. |
| P05. Validate the unit on the Pi and deploy the read-only service | Sol | Complete on the Pi. The pinned release and dependencies are installed, native unit validation passed and the service is enabled. |
| P06. Prove three-device telemetry, replay, simulator control, and service recovery | Sol | All seven metrics arrived through all three devices. The laptop simulator process recovered. The broker outage replayed 104 complete polls with zero gaps. Isolated Pi command and Pi reboot checks passed earlier. |
| P06. Disconnect and reconnect Ethernet, restore power, and choose a desktop reboot window | Vaibhav, with Sol observing | Physical cable loss passed. The monitor saw the Pi go offline, then timed out awaiting recovery. Awaiting confirmation that the cable is reconnected, along with link light or Pi console diagnostics. Power and desktop reboot checks are still open. |
| P06. Capture evidence and remove temporary test access | Sol | Pi staging and control processes, the desktop simulator, and its firewall rule were cleaned up. Existing IPC-project laptop administration access remains on that separate project's checklist. |

The dedicated Pi milestone comes first. Real PLC and production-cloud work are
tracked in [decisions](../decisions.md). The Pi repository starts local. A push
depends on an authorized remote for this project.

## Next hands-on steps

Coordinate the Pi Ethernet, cold power restoration and desktop reboot checks
with Sol observing. Leave the current boot storage attached.
