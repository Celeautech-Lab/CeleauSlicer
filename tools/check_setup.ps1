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

Run (Join-Path $app "unins000.exe") $quiet "removal"
for ($i = 0; (Test-Path (Join-Path $app "CeleauSlicer.exe")) -and $i -lt 30; $i++) { Start-Sleep 1 }
if (Test-Path (Join-Path $app "CeleauSlicer.exe")) { throw "the application is still there" }
if (Opens) { throw "the series are still linked to the application" }
if (-not (Test-Path (Join-Path $settings "kept.txt"))) { throw "the settings were removed" }
Remove-Item (Join-Path $settings "kept.txt")
"installed, updated and removed; settings kept"
