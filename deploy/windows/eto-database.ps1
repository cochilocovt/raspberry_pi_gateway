[CmdletBinding()]
param([switch]$ApplyLive)
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '../..')).Path
$compose = Join-Path $root 'cloud/docker-compose.yml'
$runtime = Join-Path $root 'logs/eto-runtime'
$db = [IO.File]::ReadAllText("$runtime/access/database").Trim()
if ($db -notmatch '^[a-f0-9]{48}$') { throw 'Invalid provisioned database password format.' }
function Db([string]$database, [string]$sql) {
    $sql | docker compose -f $compose exec -T timescaledb psql -X -q -U factory -d $database -v ON_ERROR_STOP=1
    if ($LASTEXITCODE -ne 0) { throw "Database operation failed on $database" }
}
$role = @(
  'DO $$ BEGIN',
  "IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname='eto_app') THEN CREATE ROLE eto_app LOGIN; END IF;",
  'END $$;',
  "ALTER ROLE eto_app PASSWORD '$db';"
) -join "`n"
Db 'factory' $role
$stamp = [DateTime]::UtcNow.ToString('yyyyMMddHHmmss')
$testDb = "eto_rehearsal_$stamp"
$dump = "eto-before-$stamp.dump"
docker compose -f $compose exec -T timescaledb pg_dump -U factory -d factory -Fc -f "/tmp/$dump"
if ($LASTEXITCODE -ne 0) { throw 'Backup failed.' }
docker compose -f $compose cp "timescaledb:/tmp/$dump" "$runtime/$dump"
if ($LASTEXITCODE -ne 0) { throw 'Backup copy failed.' }
Db 'postgres' "CREATE DATABASE $testDb TEMPLATE template0;"
Db $testDb 'CREATE EXTENSION IF NOT EXISTS timescaledb; SELECT timescaledb_pre_restore();'
docker compose -f $compose exec -T timescaledb pg_restore -U factory -d $testDb --exit-on-error --no-owner "/tmp/$dump"
if ($LASTEXITCODE -ne 0) { throw 'Rehearsal restore failed.' }
Db $testDb 'SELECT timescaledb_post_restore();'
$sql = [IO.File]::ReadAllText("$root/cloud/eto/schema.sql")
Db $testDb $sql
Db $testDb $sql
Db $testDb 'SET ROLE eto_app; SELECT count(*) AS rehearsal_rows FROM eto.events;'
if ($ApplyLive) { Db 'factory' $sql }
Write-Output "Rehearsal $testDb passed. Backup saved in ignored runtime directory."
if ($ApplyLive) { Write-Output 'Live additive migration applied.' }
