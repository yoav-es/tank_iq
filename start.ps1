# Start TankIQ on Windows: one command from a fresh clone.
#
#   powershell -ExecutionPolicy Bypass -File .\start.ps1
#   (add -NoBrowser to not open the browser)
#
# Needs Docker Desktop, running. The first time, it creates .env with a random
# database password; then it builds and starts the app and opens it in the
# browser. Press "Try the demo" there to look around with three years of data.
# Stop with: docker compose down   (your data stays; add -v to delete it too)

param([switch]$NoBrowser)

Set-Location $PSScriptRoot

# Docker writes progress to stderr, which Windows PowerShell would report as
# errors: success is judged by the exit code instead.
function Invoke-Docker {
    $output = & docker @args 2>&1
    if ($LASTEXITCODE -ne 0) {
        throw "docker $($args -join ' ') failed:`n$($output -join "`n")"
    }
}

if (-not (Get-Command docker -ErrorAction SilentlyContinue)) {
    Write-Host 'Docker is not installed. Get Docker Desktop: https://www.docker.com/products/docker-desktop/' -ForegroundColor Red
    exit 1
}
& docker info *> $null
if ($LASTEXITCODE -ne 0) {
    Write-Host 'Docker is installed but not running: start Docker Desktop, wait for it, and run this again.' -ForegroundColor Red
    exit 1
}

if (-not (Test-Path .env)) {
    # A random 64-character hex password (hex: safe inside the database URL)
    $bytes = New-Object byte[] 32
    [Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($bytes)
    $password = ($bytes | ForEach-Object { $_.ToString('x2') }) -join ''
    $lines = Get-Content .env.example | ForEach-Object {
        if ($_ -match '^POSTGRES_PASSWORD=\s*$') { "POSTGRES_PASSWORD=$password" } else { $_ }
    }
    # UTF-8 without a byte-order mark, which Docker Compose would not expect
    [IO.File]::WriteAllText((Join-Path $PSScriptRoot '.env'), ($lines -join "`n") + "`n", (New-Object Text.UTF8Encoding $false))
    Write-Host 'Created .env with a random database password.'
}

Write-Host 'Building and starting TankIQ (the first time takes a few minutes)...'
try {
    Invoke-Docker compose up -d --build --wait --remove-orphans
}
catch {
    Write-Host $_.Exception.Message -ForegroundColor Red
    Write-Host ''
    Write-Host 'Is something else using port 80? See also: docker compose logs' -ForegroundColor Red
    exit 1
}

Write-Host ''
Write-Host '  TankIQ is running at http://localhost' -ForegroundColor Green
Write-Host '  Press "Try the demo" to look around with three years of sample data.'
Write-Host '  API docs: http://localhost:8000/docs'
Write-Host '  Stop it with: docker compose down'
Write-Host ''
if (-not $NoBrowser) { Start-Process 'http://localhost' }
