$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
$Root = Split-Path $PSScriptRoot -Parent
$EngineFonts = Join-Path $Root 'python-engine\voterslip_engine\fonts'
$PublicFonts = Join-Path $Root 'public\fonts'
New-Item -ItemType Directory -Force -Path $EngineFonts, $PublicFonts | Out-Null

# Use stable upstream raw-file URLs. A fallback is provided for Kalpurush because
# the original project's GitHub tree has changed over time.
$Fonts = @(
  @{
    Name='HindSiliguri-Regular.ttf'
    Urls=@('https://raw.githubusercontent.com/google/fonts/main/ofl/hindsiliguri/HindSiliguri-Regular.ttf')
  },
  @{
    Name='BalooDa2.ttf'
    Urls=@('https://raw.githubusercontent.com/google/fonts/main/ofl/balooda2/BalooDa2%5Bwght%5D.ttf')
  },
  @{
    Name='TiroBangla-Regular.ttf'
    Urls=@('https://raw.githubusercontent.com/google/fonts/main/ofl/tirobangla/TiroBangla-Regular.ttf')
  },
  @{
    Name='Kalpurush.ttf'
    Urls=@(
      'https://raw.githubusercontent.com/potasiyam/Kalpurush/master/release/Kalpurush.ttf',
      'https://raw.githubusercontent.com/hmoazzem/bangla-fonts/master/kalpurush.ttf'
    )
  }
)

function Test-TrueTypeFont([string]$Path) {
  if (!(Test-Path -LiteralPath $Path)) { return $false }
  $info = Get-Item -LiteralPath $Path
  if ($info.Length -lt 4096 -or $info.Length -gt 30000000) { return $false }
  $stream = [System.IO.File]::OpenRead($Path)
  try {
    $header = New-Object byte[] 4
    [void]$stream.Read($header, 0, 4)
    $magic = [System.BitConverter]::ToString($header)
    return ($magic -eq '00-01-00-00' -or $magic -eq '4F-54-54-4F' -or $magic -eq '74-72-75-65')
  } finally { $stream.Dispose() }
}

foreach ($Font in $Fonts) {
  $Destination = Join-Path $EngineFonts $Font.Name
  if (!(Test-TrueTypeFont $Destination)) {
    Remove-Item -LiteralPath $Destination -Force -ErrorAction SilentlyContinue
    $downloaded = $false
    foreach ($Url in $Font.Urls) {
      try {
        Write-Host "Downloading $($Font.Name) from $Url" -ForegroundColor Cyan
        Invoke-WebRequest -Uri $Url -OutFile $Destination -UseBasicParsing -TimeoutSec 60
        if (Test-TrueTypeFont $Destination) { $downloaded = $true; break }
        Remove-Item -LiteralPath $Destination -Force -ErrorAction SilentlyContinue
      } catch {
        Remove-Item -LiteralPath $Destination -Force -ErrorAction SilentlyContinue
        Write-Warning "Font source failed for $($Font.Name): $($_.Exception.Message)"
      }
    }
    if (!$downloaded) { throw "Unable to download a valid $($Font.Name). Check internet access or add the licensed TTF file to $EngineFonts." }
  }
  Copy-Item -LiteralPath $Destination -Destination (Join-Path $PublicFonts $Font.Name) -Force
}

# Copy the Noto families already included with the project to the UI assets.
foreach ($Name in @('NotoSansBengali-Regular.ttf','NotoSansBengali-Bold.ttf','NotoSerifBengali-Regular.ttf')) {
  $Source = Join-Path $EngineFonts $Name
  if (!(Test-TrueTypeFont $Source)) { throw "Bundled Noto font is missing or invalid: $Source" }
  Copy-Item -LiteralPath $Source -Destination (Join-Path $PublicFonts $Name) -Force
}

$Required = @('HindSiliguri-Regular.ttf','NotoSansBengali-Regular.ttf','NotoSansBengali-Bold.ttf','NotoSerifBengali-Regular.ttf','BalooDa2.ttf','TiroBangla-Regular.ttf','Kalpurush.ttf')
$Missing = @($Required | Where-Object { !(Test-TrueTypeFont (Join-Path $EngineFonts $_)) })
if ($Missing.Count -gt 0) { throw ('Font pack incomplete: ' + ($Missing -join ', ')) }
Write-Host 'Font pack verified: all 6 Bengali font families are ready.' -ForegroundColor Green
