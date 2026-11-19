# Open items

| Work | Owner | Status |
|---|---|---|
| P01. Bootstrap a separate Git repository from IPC `ec90228` | Sol | Complete locally |
| P02. Configure roles and verify the fresh-chat handoff | Sol, Terra | Both roles dispatched. First work commands blocked by Windows policy. Lead completed the edits and checks. |
| P03. Image the card, connect Ethernet and power, establish trusted SSH | Vaibhav, then Sol | Owner booted the flashed Pi. Desktop resolved the hostname and verified OpenSSH answers. Awaiting console fingerprint, username and key loaded in Windows SSH agent. |
| P04. Start the desktop stack and verify local smoke; then bind MQTT to the scoped LAN | Sol, Terra | Loopback stack and desktop smoke passed. LAN scope waits for verified Pi address. |
| P04. Bring the spare laptop onto the bench LAN and run the dedicated simulator | Vaibhav, then Sol | Waiting for Pi and laptop |
| P05. Validate the unit on the Pi and deploy the read-only service | Sol | Unit syntax checked under WSL with a stand-in executable. Native deployment waits for SSH. |
| P06. Prove three-device telemetry, replay, simulator control, and service recovery | Sol | Desktop telemetry, replay and loopback simulation passed. Three-device acceptance waits for deployment. |
| P06. Disconnect and reconnect Ethernet, restore power, and choose a desktop reboot window | Vaibhav, with Sol observing | Waiting for stable telemetry |
| P06. Capture evidence and remove temporary test access | Sol | Waiting for acceptance |

The dedicated Pi milestone comes first. Real PLC and production-cloud work are
tracked in [decisions](../decisions.md). The Pi repository starts local. A push
depends on an authorized remote for this project.

## Next hands-on steps

1. Follow [first boot](../pi-setup.md#1-first-boot--vaibhav). Provide the Pi's wired
   IPv4 address, SSH username, and trusted host-key fingerprint.
2. Bring the spare laptop back onto the trusted bench network for the final simulator.
3. After Sol confirms stable readings, coordinate the cable, power and desktop reboot checks.
