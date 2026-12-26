param([string]$RuntimeDir = "")
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
if (-not $RuntimeDir) {
    $freak = (Get-Command freak -ErrorAction Stop).Source
    $RuntimeDir = Join-Path (Split-Path (Split-Path $freak -Parent) -Parent) "runtime"
}
if (-not (Test-Path (Join-Path $RuntimeDir "freak_runtime.h"))) {
    throw "Pass -RuntimeDir pointing to installed FREAK runtime headers."
}
$clang = $env:FREAK_CLANG
if (-not $clang) { $clang = (Get-Command clang -ErrorAction Stop).Source }
$object = Join-Path $PSScriptRoot "waveout.o"
& $clang --target=x86_64-w64-windows-gnu -O2 -Wall -Wextra -Werror -I $RuntimeDir -c ../game-window/native/waveout.c -o $object
if ($LASTEXITCODE -ne 0) { throw "WinMM transport compilation failed." }
& freak build --O2 "--link=$object" --link=winmm
if ($LASTEXITCODE -ne 0) { throw "Audio probe build failed." }
