# Repair the PostgreSQL role password without deleting the database volume.
# Run from PowerShell: .\FIX_AND_START.ps1

$ErrorActionPreference = "Stop"
Push-Location $PSScriptRoot
try {
    if (-not (Get-Command docker -ErrorAction SilentlyContinue)) {
        throw "Docker was not found. Install/start Docker Desktop, then run this script again."
    }

    if (-not (Test-Path ".env")) {
        Copy-Item ".env.example" ".env"
        Write-Host "Created .env from .env.example. Review it before production use." -ForegroundColor Yellow
    }

    function Read-EnvValue([string]$Name, [string]$Default) {
        $line = Get-Content ".env" | Where-Object { $_ -match "^\s*$([regex]::Escape($Name))\s*=" } | Select-Object -Last 1
        if (-not $line) { return $Default }
        $value = ($line -split "=", 2)[1].Trim()
        if (($value.StartsWith('"') -and $value.EndsWith('"')) -or ($value.StartsWith("'") -and $value.EndsWith("'"))) {
            $value = $value.Substring(1, $value.Length - 2)
        }
        return $value
    }

    $dbUser = Read-EnvValue "POSTGRES_USER" "ner"
    $dbPassword = Read-EnvValue "POSTGRES_PASSWORD" "ner"
    $dbName = Read-EnvValue "POSTGRES_DB" "ner"

    if ($dbUser -notmatch '^[A-Za-z_][A-Za-z0-9_]*$') {
        throw "POSTGRES_USER must contain only letters, digits and underscores, and must not start with a digit."
    }
    if ($dbName -notmatch '^[A-Za-z_][A-Za-z0-9_]*$') {
        throw "POSTGRES_DB must contain only letters, digits and underscores, and must not start with a digit."
    }
    # docker-compose.yml embeds the password in a PostgreSQL URL. Keep it URL-safe.
    if ($dbPassword -notmatch '^[A-Za-z0-9._~-]+$') {
        throw "For this Compose configuration, set POSTGRES_PASSWORD in .env to letters, numbers, dot, underscore, tilde or hyphen only. Then rerun this script."
    }

    Write-Host "Starting the database service..." -ForegroundColor Cyan
    docker compose up -d db
    if ($LASTEXITCODE -ne 0) { throw "Could not start the database container. Check Docker Desktop and docker compose config." }

    $container = (docker compose ps -q db).Trim()
    if (-not $container) { throw "The database container was not created." }

    $healthy = $false
    for ($i = 0; $i -lt 60; $i++) {
        $status = (docker inspect --format '{{if .State.Health}}{{.State.Health.Status}}{{else}}{{.State.Status}}{{end}}' $container).Trim()
        if ($status -eq "healthy") { $healthy = $true; break }
        if ($status -eq "unhealthy" -or $status -eq "exited") {
            docker compose logs --tail=80 db
            throw "The database did not become healthy. See the database logs above."
        }
        Start-Sleep -Seconds 2
    }
    if (-not $healthy) {
        docker compose logs --tail=80 db
        throw "Timed out waiting for PostgreSQL to become healthy."
    }

    # The official Postgres image permits local socket access for the container's
    # postgres OS account. This changes the role password in-place; it does NOT
    # remove or recreate the named pgdata volume.
    $sql = "ALTER ROLE `"$dbUser`" WITH LOGIN PASSWORD '$dbPassword';"
    Write-Host "Synchronizing the database role password with .env (data is preserved)..." -ForegroundColor Cyan
    docker compose exec -T -u postgres db psql -U $dbUser -d $dbName -v ON_ERROR_STOP=1 -c $sql
    if ($LASTEXITCODE -ne 0) {
        throw "Could not alter the database role. If POSTGRES_USER was changed after the volume was created, restore the original bootstrap username in .env and rerun."
    }

    Write-Host "Building and starting backend + frontend..." -ForegroundColor Cyan
    docker compose up -d --build
    if ($LASTEXITCODE -ne 0) { throw "Compose failed while building or starting services. Run: docker compose logs --tail=100 backend" }

    Write-Host "`nServices:" -ForegroundColor Green
    docker compose ps
    Write-Host "`nOpen the app: http://localhost:$((Read-EnvValue 'WEB_PORT' '8080'))" -ForegroundColor Green
    Write-Host "API health:   http://localhost:$((Read-EnvValue 'API_PORT' '8000'))/api/health"
    Write-Host "API docs:     http://localhost:$((Read-EnvValue 'API_PORT' '8000'))/docs"
}
finally {
    Pop-Location
}
