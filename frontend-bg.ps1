param(
    [ValidateSet('start', 'stop', 'status')]
    [string]$Action = 'start'
)

$ErrorActionPreference = 'Stop'

$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
$Frontend = Join-Path $Root 'frontend'
$PidFile = Join-Path $Frontend '.vite-bg.pid'
$LogFile = Join-Path $Frontend '.vite-bg.log'
$ErrFile = Join-Path $Frontend '.vite-bg.err.log'
$Port = 5173

function Test-Port {
    param([int]$P)
    try {
        return [bool](Get-NetTCPConnection -LocalPort $P -State Listen -ErrorAction SilentlyContinue)
    } catch {
        return $false
    }
}

function Read-BackgroundPid {
    if (-not (Test-Path $PidFile)) { return 0 }
    $raw = (Get-Content $PidFile -Raw -ErrorAction SilentlyContinue).Trim()
    if ($raw -match '^\d+$') { return [int]$raw }
    return 0
}

function Remove-DuplicateEnv {
    $seen = @{}
    $vars = [Environment]::GetEnvironmentVariables()
    foreach ($key in @($vars.Keys)) {
        $normalized = ([string]$key).ToUpperInvariant()
        if ($seen.ContainsKey($normalized)) {
            [Environment]::SetEnvironmentVariable([string]$key, $null)
        } else {
            $seen[$normalized] = [string]$key
        }
    }
}

switch ($Action) {
    'start' {
        if (Test-Port $Port) {
            Write-Output "ALREADY_RUNNING port=$Port"
            exit 0
        }
        if (-not (Test-Path (Join-Path $Frontend 'node_modules\vite'))) {
            Write-Output "DEPS_MISSING frontend/node_modules/vite"
            exit 2
        }
        $cmdLine = '/c cd /d "{0}" && npm run dev > "{1}" 2> "{2}"' -f $Frontend, $LogFile, $ErrFile
        Remove-DuplicateEnv
        $psi = New-Object System.Diagnostics.ProcessStartInfo
        $psi.FileName = 'cmd.exe'
        $psi.Arguments = $cmdLine
        $psi.UseShellExecute = $false
        $psi.CreateNoWindow = $true
        $psi.WindowStyle = [System.Diagnostics.ProcessWindowStyle]::Hidden
        $flags = $psi.GetType().GetField('_creationFlags',
            [System.Reflection.BindingFlags] 'Instance,NonPublic')
        if ($flags) { $flags.SetValue($psi, 0x00000008) }
        $proc = [System.Diagnostics.Process]::Start($psi)
        Set-Content -Path $PidFile -Value ([string]$proc.Id) -Encoding ascii

        $ready = $false
        for ($i = 0; $i -lt 30; $i++) {
            if (Test-Port $Port) { $ready = $true; break }
            Start-Sleep -Milliseconds 200
        }
        if ($ready) {
            Write-Output ("STARTED pid={0} url=http://127.0.0.1:{1}/" -f $proc.Id, $Port)
            exit 0
        }
        Write-Output ("START_FAILED see {0}" -f $ErrFile)
        exit 3
    }
    'stop' {
        $pidValue = Read-BackgroundPid
        if ($pidValue -gt 0) {
            $oldPreference = $ErrorActionPreference
            $ErrorActionPreference = 'SilentlyContinue'
            & taskkill /PID $pidValue /T /F 2> $null | Out-Null
            $ErrorActionPreference = $oldPreference
            Remove-Item $PidFile -Force -ErrorAction SilentlyContinue
        }
        for ($i = 0; $i -lt 20; $i++) {
            if (-not (Test-Port $Port)) { break }
            Start-Sleep -Milliseconds 200
        }
        if (Test-Port $Port) {
            Write-Output "STOP_FAILED port=$Port still listening"
            exit 4
        }
        Write-Output "STOPPED"
        exit 0
    }
    'status' {
        $pidValue = Read-BackgroundPid
        $listening = Test-Port $Port
        if ($listening) {
            Write-Output ("RUNNING pid={0} port={1}" -f $pidValue, $Port)
        } else {
            Write-Output ("STOPPED pid={0} port={1}" -f $pidValue, $Port)
        }
        exit 0
    }
}
