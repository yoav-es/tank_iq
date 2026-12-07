# Share the running app at a temporary HTTPS address, e.g. to install it on a
# phone or show it to someone. Run from the project folder, with the app up:
#
#   .\scripts\share.ps1
#
# It starts the tunnel service (see docker-compose.yml), finds the
# https://....trycloudflare.com address, lets sign-in work from that address,
# and prints it (also copied to the clipboard). Press Enter (or Ctrl+C)
# to stop sharing: the tunnel stops and the backend goes back to its settings.
# (Closing the window instead leaves the tunnel on: run the script again and
# press Enter, or: docker compose --profile tunnel rm --stop --force tunnel)
#
# Anyone with the address can reach the app while it is shared. The address is
# new every time, and it works only while this computer is on.

Set-Location (Split-Path -Parent $PSScriptRoot)

# Run docker quietly and stop on failure. Docker writes its progress to stderr,
# which Windows PowerShell would report as errors, so success is judged by the
# exit code instead.
function Invoke-Docker {
    $output = & docker @args 2>&1
    if ($LASTEXITCODE -ne 0) {
        throw "docker $($args -join ' ') failed:`n$($output -join "`n")"
    }
    return ($output -join "`n")
}

function Stop-Sharing {
    Write-Host "`nStopping the tunnel..."
    Invoke-Docker compose --profile tunnel rm --stop --force tunnel | Out-Null
    # The backend again without the tunnel's address
    Remove-Item Env:TANKIQ_TRUSTED_ORIGINS -ErrorAction SilentlyContinue
    Invoke-Docker compose up -d --wait backend | Out-Null
    Write-Host 'Stopped. The address no longer works.'
}

try {
    Write-Host 'Starting the tunnel...'
    # A fresh container, so its log holds only this run's address
    Invoke-Docker compose --profile tunnel up -d --force-recreate tunnel | Out-Null

    $url = $null
    $deadline = (Get-Date).AddSeconds(60)
    while (-not $url -and (Get-Date) -lt $deadline) {
        Start-Sleep -Seconds 2
        $log = Invoke-Docker compose logs tunnel
        $found = [regex]::Match($log, 'https://[a-z0-9-]+\.trycloudflare\.com')
        if ($found.Success) { $url = $found.Value }
    }
    if (-not $url) {
        throw 'The tunnel did not print an address within a minute. See: docker compose logs tunnel'
    }

    Write-Host 'Allowing sign-in from that address...'
    $env:TANKIQ_TRUSTED_ORIGINS = $url
    Invoke-Docker compose up -d --wait backend | Out-Null

    Set-Clipboard -Value $url
    Write-Host ''
    Write-Host "  TankIQ is shared at:  $url" -ForegroundColor Green
    Write-Host '  (copied to the clipboard; it can take a few seconds to start answering)'
    Write-Host ''
    Write-Host '  Anyone with this address can open the app while this window is open.'
    Read-Host '  Press Enter to stop sharing' | Out-Null
}
finally {
    Stop-Sharing
}
