# Near Far: flash the glasses from Windows PowerShell.
#   .\flash.ps1 COM5            everything. Settings, calibrations and Bluetooth bonds are erased
#   .\flash.ps1 COM5 -AppOnly   new firmware only, everything else stays
# Needs Python and:  py -m pip install "esptool<5"
param([Parameter(Mandatory = $true)][string]$Port, [switch]$AppOnly)
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
$file = if ($AppOnly) { "near_far_revb_v0.1.0_app.bin" } else { "near_far_revb_v0.1.0_merged.bin" }
$address = if ($AppOnly) { "0x20000" } else { "0x0" }
$want = (Select-String -Path SHA256SUMS.txt -SimpleMatch $file).Line.Split(" ")[0]
$have = (Get-FileHash $file -Algorithm SHA256).Hash.ToLower()
if ($want -ne $have) { throw "$file is damaged: the checksum does not match" }
py -m esptool --chip esp32s3 --port $Port --baud 921600 write_flash $address $file
