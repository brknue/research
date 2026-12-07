# Install or update Universe Simulator as an app on Windows (rule TOOL-INSTALL-01).
#
# One line in PowerShell:
#   irm https://raw.githubusercontent.com/brknue/research/universe-simulator/universe-simulator/tools/install_windows.ps1 | iex
#
# It finds Python 3.11 or newer (and offers to install it with winget if there is none), downloads
# tools/install.py from the same branch, and runs it. install.py downloads the simulator, keeps your
# data\ folder on updates, runs a short check, and puts a "Universe Simulator" shortcut on the desktop
# and in the Start menu. Run the same line again to update.
#
# Run a downloaded copy with options instead:
#   powershell -ExecutionPolicy Bypass -File install_windows.ps1 -Dest D:\Sims\Universe
#   powershell -ExecutionPolicy Bypass -File install_windows.ps1 -Uninstall

param(
    [string]$Dest = "",
    [string]$Ref = "",
    [switch]$Uninstall
)

$RawBase = 'https://raw.githubusercontent.com/brknue/research/universe-simulator/universe-simulator'

function Find-Python {
    foreach ($c in @(@('py', '-3'), @('python'), @('python3'))) {
        $exe = $c[0]
        if (-not (Get-Command $exe -ErrorAction SilentlyContinue)) { continue }
        $pre = @($c | Select-Object -Skip 1)
        try {
            $ok = & $exe @pre -c 'import sys; print(int(sys.version_info >= (3, 11)))' 2>$null
        } catch { continue }
        if ($LASTEXITCODE -eq 0 -and "$ok".Trim() -eq '1') { return ,$c }
    }
    return $null
}

# Under 'irm | iex' this script runs in the caller's session: no 'exit' (it would close the window before the
# message can be read) and no session-wide settings outside the functions.
function Install-UniverseSimulator {
    $ErrorActionPreference = 'Stop'          # local to this function, not the caller's session
    $py = Find-Python
    if (-not $py) {
        Write-Host 'Python 3.11 or newer was not found.'
        if (Get-Command winget -ErrorAction SilentlyContinue) {
            $answer = Read-Host 'Install Python 3.13 now with winget? (y/n)'
            if ($answer -match '^[yY]') {
                winget install -e --id Python.Python.3.13 --scope user
                $env:Path = [Environment]::GetEnvironmentVariable('Path', 'User') + ';' + $env:Path
                $py = Find-Python
            }
        }
        if (-not $py) {
            Write-Host 'Install Python from https://www.python.org/downloads/ (tick "Add python.exe to PATH"), then run this again.'
            return
        }
    }

    $installer = Join-Path $env:TEMP 'universe-simulator-install.py'
    Write-Host "Downloading the installer from $RawBase/tools/install.py"
    Invoke-WebRequest -UseBasicParsing -Uri "$RawBase/tools/install.py" -OutFile $installer

    $pyArgs = @($installer)
    if ($Dest) { $pyArgs += @('--dest', $Dest) }
    if ($Ref) { $pyArgs += @('--ref', $Ref) }
    if ($Uninstall) { $pyArgs += '--uninstall' }

    $exe = $py[0]
    $pre = @($py | Select-Object -Skip 1)
    & $exe @pre @argv
    $code = $LASTEXITCODE
    Remove-Item -LiteralPath $installer -ErrorAction SilentlyContinue
    if ($code -ne 0) { Write-Host 'The install did not finish; see the message above.' }
}

Install-UniverseSimulator
