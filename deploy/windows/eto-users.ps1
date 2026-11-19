[CmdletBinding()]
param()
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '../..')).Path
$runtime = Join-Path $root 'logs/eto-runtime'
$accounts = @{
    operator=@{role='operator';password=[IO.File]::ReadAllText("$runtime/access/operator").Trim()}
    viewer=@{role='viewer';password=[IO.File]::ReadAllText("$runtime/access/viewer").Trim()}
}
$code = 'import sys,json; from argon2 import PasswordHasher; h=PasswordHasher(); print(json.dumps({k:dict(role=v["role"],hash=h.hash(v["password"])) for k,v in json.load(sys.stdin).items()}))'
$hashed = ($accounts | ConvertTo-Json -Compress -Depth 4) |
    docker run -i --rm raspberry-pi-gateway-eto-app python -c $code
if ($LASTEXITCODE -ne 0) { throw 'Account hashing failed. Build the ETO app image first.' }
$check = $hashed | ConvertFrom-Json
if (!$check.operator.hash -or !$check.viewer.hash) { throw 'Expected both account hashes.' }
[IO.File]::WriteAllText("$runtime/app/users.json",$hashed,[Text.UTF8Encoding]::new($false))
Write-Output 'ETO Operator and Viewer accounts provisioned.'
