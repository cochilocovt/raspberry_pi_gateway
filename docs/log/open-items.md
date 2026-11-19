# Open items

## Paused by owner on 2026-11-19

The Pi was shut down cleanly. Both Pi gateway services are enabled for the
next boot. ETO simulator writes were disarmed before shutdown. The desktop
stack, private Tailscale proxy, and laptop were left in place, so stored
results remain available and live data will be stale while the Pi is off.

| Order | Owner | Task when work resumes |
|---|---|---|
| 1 | Vaibhav, then Sol | Power on the Pi with Ethernet and its boot storage attached. Verify both services, time sync, fresh ETO and original simulator feeds, and that ETO writes start disarmed. |
| 2 | Vaibhav and Sol | Optional owner walkthrough from a Tailscale device. Use a temporary simulator write window for Select Recipe, Start Test, and Stop After This Stroke, then disarm. |
| 3 | Vaibhav and PLC programmer | Provide the released electrical drawings and I/O list, PLC/HMI models and project revisions, and approved force and dose test criteria. |
| 4 | PLC programmer and Sol | Validate both measurement channels, agree the completed-stroke interface, and commission a separate read-only machine profile once hardware is available. |
| 5 | Machine owner, plant IT, and Sol | Review each proposed production write individually and plan supervised approval tests after read-only acceptance. |
| Optional | Vaibhav and Sol | Run dedicated laptop host reboot and abrupt Pi power-loss tests in an agreed bench window, if still needed. |


| Work | Owner | Status |
|---|---|---|
| P01. Bootstrap a separate Git repository from IPC `ec90228` | Sol | Complete locally |
| P02. Configure roles and verify the fresh-chat handoff | Sol, Terra | Both roles dispatched. First work commands blocked by Windows policy. Lead completed the edits and checks. |
| P03. Image the card, connect Ethernet and power, establish trusted SSH | Vaibhav, then Sol | Complete. Key-based SSH works, and the owner confirmed the US keyboard and console login. |
| P04. Start the desktop stack and bind MQTT to the scoped LAN | Sol | Complete. MQTT is on desktop Wi-Fi with a Pi-scoped firewall rule. Grafana and PostgreSQL stay on loopback. The laptop could not reach the three desktop listeners in the isolation check. |
| P04. Bring the spare laptop onto the bench LAN and run the dedicated simulator | Vaibhav, then Sol | Complete. The dedicated automatic simulator runs on the laptop's Wi-Fi at `192.168.1.10:15020` with Pi-only access verified from the Pi and desktop. |
| P05. Validate the unit on the Pi and deploy the read-only service | Sol | Complete on the Pi. The pinned release and dependencies are installed, native unit validation passed and the service is enabled. |
| P06. Prove three-device telemetry, replay, simulator control, and service recovery | Sol | All seven metrics arrived through all three devices. The laptop simulator process recovered. The broker outage replayed 104 complete polls with zero gaps. Isolated Pi command and Pi reboot checks passed earlier. |
| P06. Physical Ethernet, clean Pi power restoration, and desktop reboot | Vaibhav and Sol | Ethernet recovery and clean Pi power restoration passed. Desktop reboot accepted as successful at the owner's direction. Sol separately verified all four Docker services and fresh Grafana telemetry. |
| P06. Capture evidence and remove temporary test access | Sol | Pi staging and control processes, the desktop simulator, and its firewall rule were cleaned up. Existing IPC-project laptop administration access remains on that separate project's checklist. |

The owner accepted the simulator bench milestone on 2026-11-19. The next phase
is the ETO & Dose Tester. Start with the [machine handoff](../eto-dose-tester-handoff.md)
and confirm the installed controls and measurement requirements before mapping a
real PLC. The canonical Pi repository is
[cochilocovt/raspberry_pi_gateway](https://github.com/cochilocovt/raspberry_pi_gateway).

An abrupt Pi power-loss test and a reboot of the laptop simulator host remain
separate from the completed bench checklist.

## ETO & Dose Tester simulator

| Item | Owner | Status |
|---|---|---|
| Emulator, durable Pi read path, TLS ingest and custom dashboard | Sol, Terra checks | Deployed on the three-device bench. Grafana stopped and data volume preserved. |
| Combined stroke results, quality charts, CSV and synthetic trace | Sol, Terra checks | Local application and deterministic fixture tests passed. |
| Simulator-only command and recovery acceptance | Sol | Local live tests passed. Simulator records reconciled against the database. |
| Private HTTPS and second-device access | Vaibhav, Sol | Tailscale Serve is active. Verified dashboard assets, Viewer sign-in, fresh state, and analytics from the spare laptop. Owner walkthrough of armed simulator controls remains optional. |
| As-built machine commissioning | Vaibhav, PLC programmer, Sol | Pending released electrical/I/O documents, equipment confirmation, test criteria and supervised read-only commissioning. |
