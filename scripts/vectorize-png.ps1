#requires -Version 5.1
<#
.SYNOPSIS
  Trace a PNG with Free-Svg and validate the resulting SVG.

.DESCRIPTION
  Runs scripts\free-svg.py followed by scripts\validate_vector_svg.py.

.EXAMPLE
  powershell -File scripts\vectorize-png.ps1 -InputImage in\fig.png -OutputSvg out\raw.svg
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [string]$InputImage,

    [Parameter(Mandatory = $true)]
    [string]$OutputSvg,

    [string]$TracerPath = '',

    [ValidateSet("style", "balanced", "compact", "fidelity")]
    [string]$Quality = "style",

    [switch]$NativeGradients,

    [ValidateRange(1, 512)]
    [int]$Colors,

    [ValidateRange(2, 1000000)]
    [int]$Faces,

    [ValidateSet(2, 3, 4)]
    [int]$Scale,

    [double]$BudgetFaces,

    [double]$BudgetColors,

    [switch]$KeepEntities,

    [string]$PythonExe = '',
    [string]$Canvas,
    [int]$WorkPixels,
    [switch]$SeparateFills,
    [switch]$Svg11Doctype
)

$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
if (-not $TracerPath) { $TracerPath = Join-Path $PSScriptRoot 'free-svg.py' }

$pythonExe = & (Join-Path $PSScriptRoot 'resolve-python.ps1') -PythonExe $PythonExe
$pythonPrefix = @('-X', 'utf8')

if (-not (Test-Path -LiteralPath $TracerPath -PathType Leaf)) { throw "Tracer not found: $TracerPath" }
$validator = Join-Path $PSScriptRoot 'validate_vector_svg.py'
if (-not (Test-Path -LiteralPath $validator -PathType Leaf)) { throw "Missing runtime file: $validator" }

$inputPath = (Resolve-Path -LiteralPath $InputImage).Path
$outputPath = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($OutputSvg)
$outputDirectory = Split-Path -Parent $outputPath
if ($outputDirectory) { New-Item -ItemType Directory -Force -Path $outputDirectory | Out-Null }

$traceArguments = @($TracerPath, $inputPath, $outputPath, '--quality', $Quality)
if ($NativeGradients) { $traceArguments += '--native-gradients' }
if ($PSBoundParameters.ContainsKey('Canvas')) { $traceArguments += @('--canvas', $Canvas) }
if ($PSBoundParameters.ContainsKey('WorkPixels')) { $traceArguments += @('--work-pixels', [string]$WorkPixels) }
if ($SeparateFills) { $traceArguments += '--separate-fills' }
if ($Svg11Doctype) { $traceArguments += '--svg11-doctype' }
if ($PSBoundParameters.ContainsKey('Colors')) { $traceArguments += @('--colors', [string]$Colors) }
if ($PSBoundParameters.ContainsKey('Faces')) { $traceArguments += @('--faces', [string]$Faces) }
if ($PSBoundParameters.ContainsKey('Scale')) { $traceArguments += @('--scale', [string]$Scale) }
if ($PSBoundParameters.ContainsKey('BudgetFaces')) { $traceArguments += @('--budget-faces', [string]$BudgetFaces) }
if ($PSBoundParameters.ContainsKey('BudgetColors')) { $traceArguments += @('--budget-colors', [string]$BudgetColors) }
if ($KeepEntities) { $traceArguments += '--keep-entities' }

& $PythonExe @pythonPrefix @traceArguments | Out-Null
if ($LASTEXITCODE -ne 0) { throw "Tracing failed with exit code $LASTEXITCODE." }
if (-not (Test-Path -LiteralPath $outputPath -PathType Leaf)) { throw "Tracer produced no SVG: $outputPath" }

& $PythonExe @pythonPrefix $validator --svg $outputPath | Out-Null
if ($LASTEXITCODE -ne 0) { throw "Tracing result is not a valid SVG: $outputPath" }

[ordered]@{
    ok         = $true
    tracer     = $TracerPath
    output_svg = $outputPath
    quality    = $Quality
} | ConvertTo-Json -Compress
