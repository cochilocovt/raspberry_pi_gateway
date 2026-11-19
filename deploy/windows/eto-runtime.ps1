[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$DesktopAddress,
    [Parameter(Mandatory)][string]$Origin
)
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '../..')).Path
$runtime = Join-Path $root 'logs/eto-runtime'
$git = (Get-Command git.exe).Source
$ssl = Join-Path (Split-Path (Split-Path $git)) 'usr/bin/openssl.exe'
if (!(Test-Path $ssl)) { throw 'OpenSSL from Git for Windows is required.' }
if (([uri]$Origin).Scheme -ne 'https') { throw 'Supply the private HTTPS origin.' }
if ([Net.IPAddress]::Parse($DesktopAddress).AddressFamily -ne 'InterNetwork') { throw 'Supply the desktop LAN IPv4 address.' }
function Write-Text($path, $body) { [IO.File]::WriteAllText($path, $body + "`n", [Text.UTF8Encoding]::new($false)) }
function Secret {
    $bytes = New-Object byte[] 24
    $rng = [Security.Cryptography.RandomNumberGenerator]::Create()
    try { $rng.GetBytes($bytes) } finally { $rng.Dispose() }
    return ([BitConverter]::ToString($bytes).Replace('-','').ToLowerInvariant())
}
function Checked($exe, [string[]]$arguments) {
    & $exe @arguments
    if ($LASTEXITCODE -ne 0) { throw "$exe exited $LASTEXITCODE" }
}
$dirs = @('broker','app','pi','pki','access')
[void](New-Item -ItemType Directory -Force $runtime)
$sid = [Security.Principal.WindowsIdentity]::GetCurrent().User.Value
Checked icacls @($runtime,'/inheritance:r','/grant:r',("*{0}:(OI)(CI)F" -f $sid),'*S-1-5-18:(OI)(CI)F','*S-1-5-32-544:(OI)(CI)F') | Out-Null
foreach ($dir in $dirs) { [void](New-Item -ItemType Directory -Force (Join-Path $runtime $dir)) }
$broker = Join-Path $runtime 'broker'
$pki = Join-Path $runtime 'pki'
$origin = $Origin.TrimEnd('/')
if (!(Test-Path "$pki/ca.crt")) {
    Checked $ssl @('req','-x509','-newkey','ec','-pkeyopt','ec_paramgen_curve:P-256','-noenc','-sha256',
        '-days','730','-subj','/CN=ETO Simulator MQTT CA','-addext','basicConstraints=critical,CA:TRUE',
        '-addext','keyUsage=critical,keyCertSign,cRLSign','-keyout',"$pki/ca.key",'-out',"$pki/ca.crt")
}
if (!(Test-Path "$broker/server.crt")) {
    Checked $ssl @('req','-new','-newkey','ec','-pkeyopt','ec_paramgen_curve:P-256','-noenc',
        '-subj','/CN=eto-mqtt','-keyout',"$broker/server.key",'-out',"$pki/server.csr")
    Write-Text "$pki/server.ext" "subjectAltName=DNS:eto-mqtt,IP:$DesktopAddress`nextendedKeyUsage=serverAuth`nkeyUsage=digitalSignature"
    Checked $ssl @('x509','-req','-sha256','-days','397','-in',"$pki/server.csr",'-CA',"$pki/ca.crt",
        '-CAkey',"$pki/ca.key",'-CAcreateserial','-extfile',"$pki/server.ext",'-out',"$broker/server.crt")
}
Copy-Item -LiteralPath "$pki/ca.crt" -Destination "$runtime/app/ca.crt"
Copy-Item -LiteralPath "$pki/ca.crt" -Destination "$runtime/pi/ca.crt"
foreach ($entry in @('pi/password','app/ingest','app/command','access/database','access/operator','access/viewer')) {
    $file = Join-Path $runtime $entry
    if (!(Test-Path -LiteralPath $file)) { Write-Text $file (Secret) }
}
function Read-Secret($file) { [IO.File]::ReadAllText((Join-Path $runtime $file)).Trim() }
if (!(Test-Path "$broker/users")) {
    $plain = "eto-pi:$(Read-Secret 'pi/password')`neto-ingest:$(Read-Secret 'app/ingest')`neto-command:$(Read-Secret 'app/command')"
    Write-Text "$broker/users" $plain
    try {
        Checked docker @('run','--rm','--user','0','-v',"${broker}:/work",'--entrypoint','mosquitto_passwd',
                          'eclipse-mosquitto:2.0.22','-U','/work/users')
    } catch {
        Remove-Item -LiteralPath "$broker/users"
        throw
    }
}
$db = Read-Secret 'access/database'
Write-Text "$runtime/app/dsn" "postgresql://eto_app:${db}@timescaledb:5432/factory"
$config = @{
    origin=$origin; dsn_file='/run/eto/dsn'; users_file='/run/eto/users.json'
    ingest_mqtt=@{username='eto-ingest';host='eto-mqtt';port=8883;password_file='/run/eto/ingest';ca_file='/run/eto/ca.crt'}
    command_mqtt=@{username='eto-command';host='eto-mqtt';port=8883;password_file='/run/eto/command';ca_file='/run/eto/ca.crt'}
}
Write-Text "$runtime/app/app.json" ($config | ConvertTo-Json -Depth 4)
Write-Output 'ETO TLS and local runtime credentials prepared.'
