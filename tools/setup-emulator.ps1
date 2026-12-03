<#
  Instala el emulador y la imagen Android TV a partir de los ZIP descargados,
  crea el AVD "SimpleIPTV_TV" y lo arranca.

  Uso:
    powershell -ExecutionPolicy Bypass -File tools\setup-emulator.ps1
#>
param(
  [string]$Sdk = $(if ($env:ANDROID_HOME) { $env:ANDROID_HOME } else { "C:\Users\Hans\iptv-build\sdk" }),
  [string]$Zips = "C:\Users\Hans\iptv-build\downloads",
  [string]$AvdName = "SimpleIPTV_TV",
  [switch]$NoLaunch
)

$ErrorActionPreference = "Stop"
$emuZip = Join-Path $Zips "emulator.zip"
$imgZip = Join-Path $Zips "android-tv-34-x86.zip"
if (!(Test-Path $emuZip)) { throw "Falta $emuZip" }
if (!(Test-Path $imgZip)) { throw "Falta $imgZip" }

function Expand-ToTemp([string]$zip, [string]$name) {
  $dir = Join-Path $env:TEMP "simpleiptv-$name"
  if (Test-Path $dir) { Remove-Item $dir -Recurse -Force }
  New-Item -ItemType Directory -Force $dir | Out-Null
  Write-Host "Descomprimiendo $zip ..."
  Expand-Archive -Path $zip -DestinationPath $dir -Force
  return $dir
}

# --- Emulador ---
$emuTmp = Expand-ToTemp $emuZip "emulator"
$emuExe = Get-ChildItem $emuTmp -Recurse -Filter "emulator.exe" | Select-Object -First 1
if (!$emuExe) { throw "No se encontró emulator.exe dentro del ZIP" }
$emuRoot = Split-Path $emuExe.FullName
$emuDst = Join-Path $Sdk "emulator"
if (Test-Path $emuDst) { Remove-Item $emuDst -Recurse -Force }
New-Item -ItemType Directory -Force $emuDst | Out-Null
Copy-Item (Join-Path $emuRoot "*") $emuDst -Recurse -Force
Write-Host "Emulador instalado en $emuDst"

# --- Imagen de sistema ---
$imgTmp = Expand-ToTemp $imgZip "android-tv-34"
$systemImg = Get-ChildItem $imgTmp -Recurse -Filter "system.img" | Select-Object -First 1
if (!$systemImg) { throw "No se encontró system.img dentro del ZIP" }
$imgRoot = Split-Path $systemImg.FullName
$imgDst = Join-Path $Sdk "system-images\android-34\android-tv\x86"
if (Test-Path $imgDst) { Remove-Item $imgDst -Recurse -Force }
New-Item -ItemType Directory -Force $imgDst | Out-Null
Copy-Item (Join-Path $imgRoot "*") $imgDst -Recurse -Force
Write-Host "Imagen instalada en $imgDst"

# --- AVD ---
$avdManager = Join-Path $Sdk "cmdline-tools\latest\bin\avdmanager.bat"
$avds = & $avdManager list avd 2>&1 | Out-String
if ($avds -notmatch [regex]::Escape($AvdName)) {
  Write-Host "Creando AVD $AvdName ..."
  "no" | & $avdManager create avd -n $AvdName -k "system-images;android-34;android-tv;x86" -d "tv_1080p" --force
} else {
  Write-Host "AVD $AvdName ya existe"
}

if (!$NoLaunch) {
  $emu = Join-Path $emuDst "emulator.exe"
  Start-Process -FilePath $emu -ArgumentList @(
    "-avd", $AvdName, "-no-snapshot", "-no-boot-anim",
    "-gpu", "swiftshader_indirect", "-no-audio"
  )
  Write-Host "Emulador lanzado. Espera ~1-2 min y ejecuta: adb devices"
}
