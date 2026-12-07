# Supplement Science - Phase 3 read-only environment inspection (Windows side)
# Run in: Windows PowerShell (normal user, NOT as Administrator)
# Changes nothing. Writes one report file to your Desktop.
# Usage:  powershell -ExecutionPolicy Bypass -File .\inspect-windows.ps1
$out = Join-Path ([Environment]::GetFolderPath('Desktop')) 'supsci-windows-inspect.txt'
function Section($t) { "`n===== $t =====" }
function Try-Run($label, [scriptblock]$cmd) {
  "--- $label"
  try { & $cmd 2>&1 | Out-String -Width 200 } catch { "not available: $($_.Exception.Message)" }
}
& {
  Section 'Windows'
  Try-Run 'OS' { Get-CimInstance Win32_OperatingSystem | Select-Object Caption, Version, BuildNumber, OSArchitecture }
  Try-Run 'Virtualization firmware / hypervisor' { Get-CimInstance Win32_ComputerSystem | Select-Object HypervisorPresent, TotalPhysicalMemory }
  Section 'CPU / RAM / GPU / Disk'
  Try-Run 'CPU' { Get-CimInstance Win32_Processor | Select-Object Name, NumberOfCores, NumberOfLogicalProcessors, MaxClockSpeed }
  Try-Run 'RAM modules (GB)' { Get-CimInstance Win32_PhysicalMemory | ForEach-Object { [math]::Round($_.Capacity/1GB,1) } }
  Try-Run 'Free RAM and page file' { Get-CimInstance Win32_OperatingSystem | Select-Object @{n='FreeRAM_GB';e={[math]::Round($_.FreePhysicalMemory/1MB,1)}}, @{n='PageFileFree_GB';e={[math]::Round($_.FreeSpaceInPagingFiles/1MB,1)}} }
  Try-Run 'GPUs' { Get-CimInstance Win32_VideoController | Select-Object Name, DriverVersion, DriverDate }
  Try-Run 'nvidia-smi' { nvidia-smi --query-gpu=name,memory.total,memory.used,driver_version,temperature.gpu,power.limit --format=csv }
  Try-Run 'Disks' { Get-PSDrive -PSProvider FileSystem | Select-Object Name, @{n='UsedGB';e={[math]::Round($_.Used/1GB)}}, @{n='FreeGB';e={[math]::Round($_.Free/1GB)}} }
  Section 'WSL'
  Try-Run 'wsl --version' { wsl.exe --version }
  Try-Run 'wsl -l -v' { wsl.exe -l -v }
  Try-Run '.wslconfig' { $p = Join-Path $env:USERPROFILE '.wslconfig'; if (Test-Path $p) { Get-Content $p } else { 'no .wslconfig (WSL defaults: 50% RAM, all CPUs)' } }
  Section 'Tools on Windows'
  foreach ($t in 'docker','git','python','py','ollama','kind','k3d','minikube','terraform','tofu','helm','uv','code') {
    Try-Run $t { $c = Get-Command $t -ErrorAction SilentlyContinue; if ($c) { "$($c.Source)"; & $t --version } else { 'not found' } }
  }
  Try-Run 'kubectl' { $c = Get-Command kubectl -ErrorAction SilentlyContinue; if ($c) { "$($c.Source)"; kubectl version --client } else { 'not found' } }
  Try-Run 'docker info (summary)' { docker info --format 'Server {{.ServerVersion}} | OS {{.OperatingSystem}} | CPUs {{.NCPU}} | Mem {{.MemTotal}} | Context: ' ; docker context ls }
  Try-Run 'ollama models (only if Ollama is running)' { if (Get-Process ollama -ErrorAction SilentlyContinue) { ollama list } else { 'Ollama not running; skipped' } }
  Section 'Listening ports of interest'
  Try-Run 'ports' { Get-NetTCPConnection -State Listen -ErrorAction SilentlyContinue | Where-Object { $_.LocalPort -in 80,443,3000,5432,6443,8000,8080,9090,11434 } | Select-Object LocalAddress, LocalPort, OwningProcess, @{n='Process';e={(Get-Process -Id $_.OwningProcess -ErrorAction SilentlyContinue).ProcessName}} }
} *> $out
"Report written to $out"
