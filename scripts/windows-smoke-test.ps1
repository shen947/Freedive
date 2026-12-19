# Freedive Windows smoke test.
#
# Installs Freedive into a throwaway folder (nothing system-wide), checks the
# setup, runs a few harmless real commands, and saves a report to your Desktop.
#
# Run it from a PowerShell window in the repo folder:
#   powershell -ExecutionPolicy Bypass -File scripts\windows-smoke-test.ps1
#
# What it does on screen: opens Notepad, types one line into it, turns the
# volume up and back down, says the time, and saves a screenshot to
# Pictures\Freedive. It never closes apps, sends anything, or shuts down.

$ErrorActionPreference = "Continue"
$report = New-Object System.Collections.Generic.List[string]
function Note($text) { Write-Host $text; $report.Add($text) }

Note "Freedive smoke test  $(Get-Date -Format s)"
Note "Windows: $([System.Environment]::OSVersion.VersionString)"

$py = Get-Command python -ErrorAction SilentlyContinue
if (-not $py -or (& python --version 2>&1) -match "was not found") {
    Note "FAIL  Python not found. Install it, then run this again:"
    Note "      winget install Python.Python.3.12"
    exit 1
}
Note "OK    $(& python --version 2>&1)"

$venv = Join-Path $env:TEMP "freedive-smoke"
if (-not (Test-Path $venv)) { python -m venv $venv }
$fd = Join-Path $venv "Scripts\freedive.exe"
$pip = Join-Path $venv "Scripts\pip.exe"

$repo = Split-Path -Parent $PSScriptRoot
Note "Installing from $repo ..."
& $pip install --quiet --disable-pip-version-check -e "$repo[windows]" 2>&1 | Out-Null
if (-not (Test-Path $fd)) { Note "FAIL  install didn't create freedive.exe"; exit 1 }
Note "OK    installed"

Note ""
Note "--- freedive doctor ---"
& $fd doctor 2>&1 | ForEach-Object { Note $_ }

$results = @()
function Try-Command($label, $command, $pause = 1) {
    Note ""
    Note "--- $label : freedive `"$command`" ---"
    $out = & $fd --explain $command 2>&1
    $code = $LASTEXITCODE
    $out | ForEach-Object { Note "  $_" }
    $status = if ($code -eq 0) { "PASS" } else { "FAIL" }
    Note "$status  (exit $code)"
    $script:results += [pscustomobject]@{ Test = $label; Status = $status }
    Start-Sleep -Seconds $pause
}

Try-Command "Hinglish phrase"     "chrome kholo"   1

# A risky command with no "yes" typed must be skipped (dry run, so nothing can happen anyway).
Note ""
Note "--- confirmation: freedive --dry-run `"pc band karo`" with no answer ---"
$guard = ($null | & $fd --dry-run "pc band karo" 2>&1) -join " "
$status = if ($guard -match "not doing that") { "PASS" } else { "FAIL" }
Note "  $guard"
Note "$status  (asked and skipped)"
$results += [pscustomobject]@{ Test = "asks before shutdown"; Status = $status }
Try-Command "open an app"         "notepad kholo"  2
Try-Command "type text"           "type Freedive test chal raha hai" 1
Try-Command "volume up"           "volume badhao"  1
Try-Command "volume down"         "volume kam karo" 1
Try-Command "time"                "time kya hai"   0
Try-Command "screenshot"          "screenshot lo"  1
Try-Command "multi-step, Hinglish" "calculator kholo aur volume badhao" 2
Try-Command "multi-step, English" "open notepad and type meeting notes" 2

# Click by name (v0.2): read Notepad's controls through UI Automation, no screenshots.
Note ""
Note "--- click by name: show controls ---"
$list = (& $fd "show controls" 2>&1) -join "`n"
Note $list
$status = if ($list -match "Help") { "PASS" } else { "FAIL" }
Note "$status  (Notepad's Help menu is listed)"
$results += [pscustomobject]@{ Test = "show controls"; Status = $status }
Try-Command "click by name"       "click help" 1
& (Join-Path $venv "Scripts\python.exe") -c "import pyautogui; pyautogui.press('esc')"

Note ""
Note "--- Please check by eye ---"
Note "  1. Did Notepad open with the line 'Freedive test chal raha hai'?"
Note "  2. Did the volume go up and back down?"
Note "  3. Is there a new screenshot in Pictures\Freedive?"
Note "  4. Did Calculator open?"
Note "  5. Did Notepad's Help menu open for a moment?"

Note ""
Note "--- Summary ---"
$results | ForEach-Object { Note ("{0,-22} {1}" -f $_.Test, $_.Status) }

$out = Join-Path ([Environment]::GetFolderPath("Desktop")) "freedive-smoke-test.txt"
$report | Set-Content -Encoding UTF8 $out
Write-Host ""
Write-Host "Report saved to $out. Attach it to an issue if anything failed."
Write-Host "To remove the test install: Remove-Item -Recurse $venv"
