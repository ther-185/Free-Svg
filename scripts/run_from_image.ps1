#requires -Version 5.1

[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [string]$InputImage,

    [string]$TextManifest,

    [Parameter(Mandatory = $true)]
    [string]$OutputRoot,

    [ValidateSet('auto', 'powerpoint', 'wps', 'ooxml')]
    [string]$HostApplication = 'auto',

    [switch]$UseActivePresentation,

    [switch]$Foreground,

    [switch]$CreateNewPresentation,

    [switch]$KeepBackground,

    [ValidateRange(0, 10000)]
    [int]$StepDelayMs = 8,

    [switch]$Ocr,
    [string]$ReviewedOcr
)

$ErrorActionPreference = 'Stop'
if (($Ocr -and $ReviewedOcr) -or (($Ocr -or $ReviewedOcr) -and $TextManifest)) {
    throw 'Choose one of -Ocr, -ReviewedOcr, or -TextManifest.'
}

if ($UseActivePresentation -and $HostApplication -in @('auto', 'ooxml')) {
    throw 'UseActivePresentation requires an explicit live host (powerpoint or wps). For fast output preserving a saved deck, use draw_ppt_ooxml.py --input-pptx with a separate output path.'
}

$pythonExe = & (Join-Path $PSScriptRoot 'resolve-python.ps1')
$pythonPrefix = @('-X', 'utf8')
$inputPath = (Resolve-Path -LiteralPath $InputImage).Path
$manifestPath = if ($TextManifest) { (Resolve-Path -LiteralPath $TextManifest).Path } else { $null }
$outputRootPath = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($OutputRoot)
New-Item -ItemType Directory -Force -Path $outputRootPath | Out-Null

$allocator = Join-Path $PSScriptRoot 'allocate_figure_name.py'
$vectorizer = Join-Path $PSScriptRoot 'vectorize-png.ps1'
$cacheBuilder = Join-Path $PSScriptRoot 'prepare_geometry_cache.py'
$visibilityCuller = Join-Path $PSScriptRoot 'cull_hidden_geometry.py'
$pptRuntime = Join-Path $PSScriptRoot 'draw_ppt_com.ps1'
$ooxmlRuntime = Join-Path $PSScriptRoot 'draw_ppt_ooxml.py'
foreach ($required in @($allocator, $vectorizer, $cacheBuilder, $visibilityCuller, $pptRuntime, $ooxmlRuntime)) {
    if (-not (Test-Path -LiteralPath $required -PathType Leaf)) { throw "Missing runtime file: $required" }
}

$baseName = (& $pythonExe @pythonPrefix $allocator --root $outputRootPath --reserve | Select-Object -Last 1).Trim()
if ($baseName -notmatch '^figure\d+$') { throw 'Could not allocate output name.' }
$jobRoot = Join-Path $outputRootPath $baseName
$cacheRoot = Join-Path $jobRoot '.free-svg-cache'
$rawSvg = Join-Path $jobRoot "$baseName-vector.svg"
$masterSvg = Join-Path $jobRoot "$baseName.svg"
$outputPptx = Join-Path $jobRoot "$baseName.pptx"
New-Item -ItemType Directory -Force -Path $jobRoot | Out-Null
if ($Ocr -or $ReviewedOcr) {
    $ocrArgs = @((Join-Path $PSScriptRoot 'prepare_ocr.py'), '--input-image', $inputPath, '--output-dir', $jobRoot)
    if ($ReviewedOcr) { $ocrArgs += @('--reviewed-manifest', (Resolve-Path -LiteralPath $ReviewedOcr).Path) }
    & $pythonExe @pythonPrefix @ocrArgs | Out-Null
    if ($LASTEXITCODE) { throw 'OCR preparation failed.' }
    $inputPath = Join-Path $jobRoot 'text-free.png'
    $manifestPath = Join-Path $jobRoot 'text-manifest.json'
}
elseif ($manifestPath) {
    $recordedManifest = Join-Path $jobRoot 'text-manifest.json'
    Copy-Item -LiteralPath $manifestPath -Destination $recordedManifest
    $manifestPath = $recordedManifest
}


$vectorizerArgs = @{
    InputImage = $inputPath
    OutputSvg = $rawSvg
}
& $vectorizer @vectorizerArgs | Out-Null
if ($manifestPath) {
    & $pythonExe @pythonPrefix (Join-Path $PSScriptRoot 'merge_live_text.py') --input-svg $rawSvg --text-manifest $manifestPath --output-svg $masterSvg | Out-Null
    if ($LASTEXITCODE -ne 0) { throw 'Editable text merge failed.' }
}
else {
    Copy-Item -LiteralPath $rawSvg -Destination $masterSvg
}
& $pythonExe @pythonPrefix (Join-Path $PSScriptRoot 'validate_vector_svg.py') --svg $masterSvg | Out-Null
if ($LASTEXITCODE -ne 0) { throw 'SVG validation failed.' }
& $pythonExe @pythonPrefix $cacheBuilder --input $masterSvg --output-dir $cacheRoot --job-id $baseName | Out-Null
if ($LASTEXITCODE -ne 0) { throw 'Geometry cache preparation failed.' }
& $pythonExe @pythonPrefix $visibilityCuller --cache (Join-Path $cacheRoot 'geometry-cache.json') --state (Join-Path $cacheRoot 'drawing-state.json') | Out-Null
if ($LASTEXITCODE -ne 0) { throw 'Duplicate-path filtering failed.' }

$resolvedHost = if ($HostApplication -eq 'auto') { 'ooxml' } else { $HostApplication }
if ($resolvedHost -eq 'ooxml') {
    & $pythonExe @pythonPrefix $ooxmlRuntime --geometry-cache (Join-Path $cacheRoot 'geometry-cache.json') --output-pptx $outputPptx | Out-Null
    if ($LASTEXITCODE -ne 0) { throw 'Editable OOXML drawing failed.' }
}
else {
    $runtimeArgs = @{
        GeometryCache = (Join-Path $cacheRoot 'geometry-cache.json')
        OutputPptx = $outputPptx
        HostApplication = $resolvedHost
        StepDelayMs = $StepDelayMs
    }
    $drawIntoActive = -not $CreateNewPresentation
    if ($UseActivePresentation) { $drawIntoActive = $true }
    if ($drawIntoActive) { $runtimeArgs.UseActivePresentation = $true }
    $bringForwardOnce = -not $KeepBackground
    if ($Foreground) { $bringForwardOnce = $true }
    if ($bringForwardOnce) { $runtimeArgs.Foreground = $true }
    & $pptRuntime @runtimeArgs | Out-Null
}

[pscustomobject][ordered]@{
    ok = $true
    base_name = $baseName
    pptx = $outputPptx
    svg = $masterSvg
    vector_svg = $rawSvg
    text_manifest = $manifestPath
    cache = (Join-Path $cacheRoot 'geometry-cache.json')
} | ConvertTo-Json -Compress
