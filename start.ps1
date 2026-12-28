param([switch]$Full, [switch]$Install, [switch]$Desktop, [switch]$Cli, [int]$Port=8501, [switch]$NoBrowser)
$ErrorActionPreference='Stop'
Set-Location -LiteralPath $PSScriptRoot
$env:PYTHONUTF8='1'
$env:PYTHONDONTWRITEBYTECODE='1'
# Prefer a project venv, then standard Python 3.12, then an existing compatible core runtime.
$candidates=@()
$venv=Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
if(Test-Path -LiteralPath $venv){$candidates+=$venv}
if(Get-Command py -ErrorAction SilentlyContinue){
    try {
        $p=& py -3.12 -c 'import sys; print(sys.executable)' 2>$null
        if($LASTEXITCODE -eq 0 -and $p){$candidates+=$p}
    } catch { Write-Host 'Python 3.12 launcher entry not found; checking other compatible runtimes.' }
}
if(Get-Command python -ErrorAction SilentlyContinue){$candidates+=(Get-Command python).Source}
# ChatGPT/Codex desktop ships a Python runtime on this machine. No unrelated project packages are used.
$bundleRoot='C:\Program Files\WindowsApps'
try {
    $bundles=Get-ChildItem -LiteralPath $bundleRoot -Directory -Filter 'OpenAI.CodexPrimaryRuntime*' -ErrorAction Stop | Sort-Object LastWriteTime -Descending
    foreach($b in $bundles){$p=Join-Path $b.FullName 'dependencies\python\python.exe';if(Test-Path -LiteralPath $p){$candidates+=$p}}
} catch {}
# On managed Windows the package root may reject listing even when its known interpreter is executable.
$known='C:\Program Files\WindowsApps\OpenAI.CodexPrimaryRuntime.v26-1221-1159-0_26.1221.1159.0_x64__3k8sg7r9htsxt\dependencies\python\python.exe'
if(Test-Path -LiteralPath $known){$candidates+=$known}
function Test-Packages($exe,$modules){
    if(!(Test-Path -LiteralPath $exe)){return $false}
    try {
        & $exe -B -c "import importlib.util as u,sys;sys.exit(0 if all(u.find_spec(m) for m in '$modules'.split(',')) else 1)" 2>$null | Out-Null
        return $LASTEXITCODE -eq 0
    } catch { return $false }
}
$core=$null;$fullPy=$null
foreach($p in ($candidates | Select-Object -Unique)){
    if(!$core -and (Test-Packages $p 'pandas,numpy,openpyxl')){$core=$p}
    if(!$fullPy -and (Test-Packages $p 'pandas,numpy,openpyxl,streamlit,langgraph,matplotlib')){$fullPy=$p}
}
if($Install -or (!$core -and !$fullPy)){
    $setup=$null
    foreach($p in ($candidates | Select-Object -Unique)){if(Test-Path -LiteralPath $p){try{& $p -c 'import sys;sys.exit(0 if sys.version_info[:2]==(3,12) else 1)' 2>$null; if($LASTEXITCODE -eq 0){$setup=$p;break}}catch{}}}
    if(!$setup){throw 'Install 64-bit Python 3.12 and make sure the py launcher is available, then run start.bat again.'}
    Write-Host 'Creating the project Python 3.12 environment and installing requirements (internet required).'
    if(!(Test-Path -LiteralPath $venv)){& $setup -m venv .venv; if($LASTEXITCODE -ne 0){throw 'Could not create virtual environment.'}}
    & $venv -m pip install -r requirements.txt -r requirements-ml.txt
    if($LASTEXITCODE -eq 0){$fullPy=$venv;$core=$venv}else{Write-Warning 'Installation could not finish. A pre-existing core runtime will be used if available.'}
}
if($Full -and !$fullPy){throw 'Full Streamlit/LangGraph mode is not installed. Run .\start.ps1 -Install -Full on an internet-connected machine.'}
if($Desktop -or $Cli){
    if(!$core){throw 'Core runtime missing; run .\start.ps1 -Install first.'}
    if($Cli){& $core -B analyze.py;exit $LASTEXITCODE}
    & $core -B desktop_app.py;exit $LASTEXITCODE
}elseif($fullPy){
    Write-Host "Starting full Streamlit / LangGraph interface on http://localhost:$Port"
    & $fullPy -m streamlit run app.py --server.port $Port --server.address 127.0.0.1
}elseif($core){
    Write-Host "Starting local browser interface on http://127.0.0.1:$Port (same engine, no Streamlit/LangGraph installed)."
    if($NoBrowser){& $core -B local_app.py --port $Port}else{& $core -B local_app.py --port $Port --open}
    if($LASTEXITCODE -ne 0){
        Write-Warning 'Local browser server could not bind or start. Opening the offline desktop interface.'
        & $core -B desktop_app.py
        if($LASTEXITCODE -ne 0){Write-Warning 'Desktop window unavailable. Use .\start.ps1 -Cli for a verified demo report.';exit 1}
    }
}else{throw 'Required core dependencies are unavailable. Run .\start.ps1 -Install after installing Python 3.12 and enabling package downloads.'}
