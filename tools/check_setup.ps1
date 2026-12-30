# Installs, updates and removes CeleauSlicer as a user would, without a window. For the Windows build of the CI: it changes the computer it runs on.
param([Parameter(Mandatory)][string]$Setup)
$ErrorActionPreference = "Stop"
$app = Join-Path $env:RUNNER_TEMP "installed"
$settings = Join-Path $env:APPDATA "CeleauTech\CeleauSlicer"
$quiet = "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART"
function Run($file, $arguments, $what) {
  "$(Get-Date -Format HH:mm:ss) $what"
  $p = Start-Process -FilePath $file -ArgumentList $arguments -PassThru
  $null = $p.Handle                                          # without it, the exit code is lost
  if (-not $p.WaitForExit(240000)) {
    Get-Process | Where-Object MainWindowTitle | Format-Table Id, ProcessName, MainWindowTitle | Out-String
    $p.Kill($true)
    throw "$what does not end"
  }
  if ($p.ExitCode -ne 0) { throw "$what failed with exit code $($p.ExitCode)" }
}
function Opens { (Get-Item "HKCU:\Software\Classes\CeleauSlicer.series\shell\open\command" -ErrorAction SilentlyContinue)?.GetValue("") }

Run $Setup ($quiet + "/DIR=$app") "installation"
Run (Join-Path $app "CeleauSlicer.exe") @("--self-test") "self-test once installed"
if ((Opens) -ne "`"$app\CeleauSlicer.exe`" `"%1`"") { throw "a series does not open with the application: $(Opens)" }
if (-not (Test-Path (Join-Path ([Environment]::GetFolderPath("Programs")) "CeleauSlicer.lnk"))) { throw "nothing in the Start menu" }

# Update: a file that the new version does not have goes away, the settings stay.
New-Item -ItemType Directory -Force $settings | Out-Null
Set-Content (Join-Path $settings "kept.txt") "kept"
Set-Content (Join-Path $app "_internal\old.txt") "old"
Run $Setup ($quiet + "/DIR=$app") "update"
if (Test-Path (Join-Path $app "_internal\old.txt")) { throw "a file of the version before is still there" }
Run (Join-Path $app "CeleauSlicer.exe") @("--self-test") "self-test once updated"

# The application updates itself, while an AI application keeps another copy of it open. See check_update.py.
"$(Get-Date -Format HH:mm:ss) update by the application"
$exe = Join-Path $app "CeleauSlicer.exe"
Set-Content (Join-Path $settings "settings.json") '{"language": "fr", "welcomed": true}'          # not a first opening
Set-Content (Join-Path $app "_internal\old.txt") "old"
$env:CHECK_UPDATE_SETUP = $Setup
$env:CHECK_UPDATE_SAID = Join-Path $env:RUNNER_TEMP "update.txt"
$how = [System.Diagnostics.ProcessStartInfo]::new($exe, "mcp")
$how.UseShellExecute = $false
$how.RedirectStandardInput = $true                           # as the AI application does: it stays while this is open
$bridge = [System.Diagnostics.Process]::Start($how)
Start-Sleep 5
if ($bridge.HasExited) { throw "the copy of the AI application did not stay" }
$first = Start-Process -FilePath $exe -ArgumentList "--plugin", (Join-Path $PSScriptRoot "check_update.py") -PassThru
$again = $null
for ($i = 0; -not $again -and $i -lt 240; $i++) {
  Start-Sleep 1
  if (-not $first.HasExited -or (Test-Path (Join-Path $app "_internal\old.txt")) -or (Test-Path (Join-Path $settings "restart.celeau"))) { continue }
  $again = Get-Process CeleauSlicer -ErrorAction SilentlyContinue | Where-Object { $_.Id -notin $first.Id, $bridge.Id -and $_.Path -eq $exe }
}
if (Test-Path $env:CHECK_UPDATE_SAID) { Get-Content $env:CHECK_UPDATE_SAID }
if (-not $again) {
  Get-Process | Where-Object { $_.MainWindowTitle -or $_.ProcessName -like "Celeau*" } | Format-Table Id, ProcessName, MainWindowTitle | Out-String
  Get-ChildItem $settings | Format-Table Name, Length | Out-String
  throw "the application did not update itself: first ended $($first.HasExited), old file there $(Test-Path (Join-Path $app '_internal\old.txt'))"
}
if (-not $bridge.HasExited) { throw "the copy of the AI application is still open" }
Start-Sleep 5
$again | Stop-Process -Force
$again | Wait-Process -Timeout 30 -ErrorAction SilentlyContinue
$kept = Get-Content (Join-Path $settings "settings.json") -Raw | ConvertFrom-Json
if ($kept.updates.installing) { throw "the new version did not see that it was installed" }
if ($kept.language -ne "fr") { throw "the settings were lost" }

Run (Join-Path $app "unins000.exe") $quiet "removal"
for ($i = 0; (Test-Path (Join-Path $app "CeleauSlicer.exe")) -and $i -lt 30; $i++) { Start-Sleep 1 }
if (Test-Path (Join-Path $app "CeleauSlicer.exe")) { throw "the application is still there" }
if (Opens) { throw "the series are still linked to the application" }
if (-not (Test-Path (Join-Path $settings "kept.txt"))) { throw "the settings were removed" }
Remove-Item (Join-Path $settings "kept.txt")
"installed, updated and removed; settings kept"
