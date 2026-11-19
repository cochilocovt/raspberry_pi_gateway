[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$DesktopAddress,
    [Parameter(Mandatory)][string]$PiAddress,
    [string]$InterfaceAlias = 'Wi-Fi',
    [switch]$Serve
)
$ErrorActionPreference = 'Stop'
$principal = [Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()
if (!$principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
    throw 'Run this script in an elevated Windows PowerShell session.'
}
$profile = Get-NetConnectionProfile -InterfaceAlias $InterfaceAlias
if ($profile.NetworkCategory -ne 'Private') { throw 'The selected network must be Private.' }
if (!(Get-NetIPAddress -IPAddress $DesktopAddress -InterfaceAlias $InterfaceAlias -ErrorAction SilentlyContinue)) {
    throw 'The desktop listener IP is not on the selected interface.'
}
$pi = [Net.IPAddress]::Parse($PiAddress)
if ($pi.AddressFamily -ne 'InterNetwork' -or $PiAddress -notmatch '^192\.168\.[0-9]+\.[0-9]+$') {
    throw 'Expected the bench Pi address on the 192.168.x.x LAN.'
}
$bytes = $pi.GetAddressBytes()
$lower = [byte[]]$bytes.Clone()
$upper = [byte[]]$bytes.Clone()
if ($bytes[3] -eq 0 -or $bytes[3] -eq 255) { throw 'Expected a bench host address.' }
$lower[3]--
$upper[3]++
$range = @("0.0.0.0-$([Net.IPAddress]::new($lower))", "$([Net.IPAddress]::new($upper))-255.255.255.255")
$allow = 'ETO-Dose-MQTT-Pi'
$block = 'ETO-Dose-MQTT-Block'
foreach ($name in $allow,$block) {
    if (Get-NetFirewallRule -Name $name -ErrorAction SilentlyContinue) { Remove-NetFirewallRule -Name $name }
}
New-NetFirewallRule -Name $block -DisplayName 'ETO Dose MQTT block other hosts' -Direction Inbound -Action Block -Profile Any -LocalAddress $DesktopAddress -RemoteAddress $range -Protocol TCP -LocalPort 18884 | Out-Null
New-NetFirewallRule -Name $allow -DisplayName 'ETO Dose MQTT from Pi' -Direction Inbound -Action Allow -Profile Private -InterfaceAlias $InterfaceAlias -LocalAddress $DesktopAddress -RemoteAddress $PiAddress -Protocol TCP -LocalPort 18884 -EdgeTraversalPolicy Block | Out-Null
Get-NetFirewallRule -Name $allow,$block | Select-Object Name,Enabled,Action,Profile
if ($Serve) {
    $status = tailscale serve status --json | ConvertFrom-Json
    if ($status.TCP.'443' -or $status.AllowFunnel) { throw 'Review the existing HTTPS Serve or Funnel configuration before adding the ETO proxy.' }
    tailscale serve --bg --https=443 http://127.0.0.1:3080
    if ($LASTEXITCODE -ne 0) { throw 'Tailscale Serve setup did not complete.' }
}
