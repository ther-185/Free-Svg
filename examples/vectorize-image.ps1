#requires -Version 5.1
<#
.SYNOPSIS
  Trace a PNG, optionally restore editable text, and validate the final SVG.

.DESCRIPTION
  Supply -InputImage to trace a PNG or -RawSvg to use an existing traced SVG.
  The helper writes master.svg and svg-report.json in the output directory.

.EXAMPLE
  .\vectorize-image.ps1 -InputImage in\fig.png -OutputRoot out -TextManifest text.json

.EXAMPLE
  .\vectorize-image.ps1 -RawSvg out\raw.svg -OutputRoot out -TextManifest text.json
#>
[CmdletBinding(DefaultParameterSetName = 'Trace')]
param(
    [Parameter(Mandatory = $true, ParameterSetName = 'Trace')]
    [string]$InputImage,

    [Parameter(Mandatory = $true, ParameterSetName = 'ExistingSvg')]
    [string]$RawSvg,

    [Parameter(Mandatory = $true)]
    [string]$OutputRoot,

    [string]$TextManifest,

    [string]$PythonExe = '',

    [string]$TracerPath = '',

    [ValidateSet('style', 'balanced', 'compact', 'fidelity')]
    [string]$Quality = 'style',

    [int]$Colors,

    [int]$Faces,

    [switch]$NativeGradients
)

$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'

$scripts = Join-Path (Split-Path -Parent $PSScriptRoot) 'scripts'
if (-not (Test-Path -LiteralPath $scripts -PathType Container)) {
    throw "Install the complete Free-Svg directory so the example can find its bundled scripts."
}

$PythonExe = & (Join-Path $scripts 'resolve-python.ps1') -PythonExe $PythonExe
$pythonPrefix = @('-X', 'utf8')

New-Item -ItemType Directory -Force -Path $OutputRoot | Out-Null
$OutputRoot = (Resolve-Path -LiteralPath $OutputRoot).Path
$masterSvg = Join-Path $OutputRoot 'master.svg'
$reportPath = Join-Path $OutputRoot 'svg-report.json'

if ($PSCmdlet.ParameterSetName -eq 'Trace') {
    $inputPath = (Resolve-Path -LiteralPath $InputImage).Path
    $rawSvg = Join-Path $OutputRoot 'raw.svg'
    $vectorArgs = @{
        InputImage  = $inputPath
        OutputSvg   = $rawSvg
        Quality     = $Quality
        PythonExe   = $PythonExe
    }
    if ($TracerPath) { $vectorArgs.TracerPath = $TracerPath }
    if ($PSBoundParameters.ContainsKey('Colors')) { $vectorArgs.Colors = $Colors }
    if ($PSBoundParameters.ContainsKey('Faces')) { $vectorArgs.Faces = $Faces }
    if ($NativeGradients) { $vectorArgs.NativeGradients = $true }
    Write-Host "[1/3] Tracing PNG with the $Quality preset"
    & (Join-Path $scripts 'vectorize-png.ps1') @vectorArgs | Out-Null
    if ($LASTEXITCODE -ne 0) { throw "Tracing failed with exit code $LASTEXITCODE." }
}
else {
    $rawSvg = (Resolve-Path -LiteralPath $RawSvg).Path
    Write-Host "[1/3] Using traced SVG at $rawSvg"
}

if (-not (Test-Path -LiteralPath $rawSvg -PathType Leaf)) { throw "Traced SVG not found: $rawSvg" }

if ($TextManifest) {
    $manifestPath = (Resolve-Path -LiteralPath $TextManifest).Path
    Write-Host '[2/3] Restoring editable text'
    $mergeOutput = & $PythonExe @pythonPrefix (Join-Path $scripts 'merge_live_text.py') `
        --input-svg $rawSvg --text-manifest $manifestPath --output-svg $masterSvg 2>&1
    if ($LASTEXITCODE -ne 0) { throw "merge_live_text failed: $mergeOutput" }
    Write-Host "      $mergeOutput"
}
else {
    Write-Host '[2/3] Copying the traced SVG to the final SVG'
    Copy-Item -LiteralPath $rawSvg -Destination $masterSvg -Force
}

Write-Host '[3/3] Validating the final SVG'
$validation = & $PythonExe @pythonPrefix (Join-Path $scripts 'validate_vector_svg.py') --svg $masterSvg --report $reportPath 2>&1
if ($LASTEXITCODE -ne 0) {
    Write-Host "      validation FAILED, see $reportPath"
    Write-Host "$validation"
    throw 'Vector validation failed.'
}
$summary = $validation | Out-String
Write-Host '      validation PASS'

[ordered]@{
    ok          = $true
    raw_svg     = $rawSvg
    master_svg  = $masterSvg
    report      = $reportPath
    validation  = ($summary | ConvertFrom-Json -ErrorAction SilentlyContinue)
} | ConvertTo-Json -Depth 6 -Compress
