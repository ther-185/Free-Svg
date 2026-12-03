#requires -Version 5.1
param([string]$PythonExe = '')

# The optional executable is a bootstrap interpreter. local_runtime.py owns
# creation, dependency checks and the choice of the actual worker interpreter.
$ErrorActionPreference = 'Continue'
$candidates = @()
if ($PythonExe) {
    $candidates += @{ Exe = $PythonExe; Prefix = @() }
}
else {
    $windowsPaths = [IO.Path]::DirectorySeparatorChar -eq '\'
    $profileDir = if ($windowsPaths -and $env:USERPROFILE) { $env:USERPROFILE } else { [Environment]::GetFolderPath('UserProfile') }
    $storageRoot = $env:FREE_SVG_HOME
    if ($storageRoot) {
        # Accept the quoting and home shorthand a user may paste into a shell.
        $storageRoot = $storageRoot.Trim()
        while ($storageRoot.Length -ge 2 -and
               (($storageRoot.StartsWith('"') -and $storageRoot.EndsWith('"')) -or
                ($storageRoot.StartsWith("'") -and $storageRoot.EndsWith("'")))) {
            $storageRoot = $storageRoot.Substring(1, $storageRoot.Length - 2).Trim()
        }
    }
    if ($storageRoot) {
        if ($storageRoot -eq '~') {
            $storageRoot = $profileDir
        }
        elseif ($storageRoot.StartsWith('~/') -or $storageRoot.StartsWith('~\')) {
            $storageRoot = [IO.Path]::Combine($profileDir, $storageRoot.Substring(2))
        }
        $absolute = if ($windowsPaths) { $storageRoot -match '^(?:[a-zA-Z]:[\\/]|[\\/]{2}[^\\/]+[\\/][^\\/]+)' }
                    else { $storageRoot.StartsWith('/') }
        if (-not $absolute) { throw 'FREE_SVG_HOME must be an absolute filesystem path.' }
    }
    else {
        $storageRoot = [IO.Path]::Combine($profileDir, '.codex')
    }
    $worker = if ($windowsPaths) { 'venvs\free-svg\Scripts\python.exe' } else { 'venvs/free-svg/bin/python' }
    $sharedPython = [IO.Path]::Combine($storageRoot, $worker)
    if (Test-Path -LiteralPath $sharedPython -PathType Leaf) {
        $candidates += @{ Exe = $sharedPython; Prefix = @() }
    }
    foreach ($name in @('py', 'python', 'python3')) {
        $app = Get-Command $name -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
        if ($app) {
            $prefix = @()
            if ($name -eq 'py') { $prefix = @('-3') }
            $candidates += @{ Exe = $app.Source; Prefix = $prefix }
        }
    }
}
foreach ($candidate in $candidates) {
    $prefix = $candidate.Prefix
    try {
        & $candidate.Exe @prefix -c 'import sys; sys.exit(sys.version_info < (3, 12))' 2>$null
        if ($LASTEXITCODE -ne 0) { continue }
    }
    catch { continue }
    $json = & $candidate.Exe @prefix -X utf8 (Join-Path $PSScriptRoot 'local_runtime.py')
    if ($LASTEXITCODE -ne 0) { throw 'Free-Svg environment setup failed. See the installer output above.' }
    $runtime = $json | ConvertFrom-Json -ErrorAction Stop
    if (-not (Test-Path -LiteralPath $runtime.python -PathType Leaf)) { throw 'Free-Svg did not return a usable Python path.' }
    return [string]$runtime.python
}
throw 'Free-Svg needs a working Python 3.12 or newer to create its user environment.'
