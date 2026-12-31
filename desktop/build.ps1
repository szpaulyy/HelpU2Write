# Requires Windows .NET Framework 4.x. No package downloads.
[CmdletBinding()]
param([string]$OutputDir, [string]$WebFile)
$ErrorActionPreference = 'Stop'
$projectRoot = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..\..\..\..'))
$source = Join-Path $PSScriptRoot 'InkIsle.cs'
$icon = Join-Path $PSScriptRoot 'inkisle.ico'
if (!$OutputDir) { $OutputDir = $projectRoot }
if (!$WebFile) { $WebFile = Join-Path $OutputDir '帮你写-网站.html' }
if (!(Test-Path -LiteralPath $WebFile -PathType Leaf)) { throw 'Run python tools/package_apps.py --out <OutputDir> first.' }
$output = Join-Path $OutputDir '帮你写.exe'
$compiler = @('Framework64', 'Framework') |
    ForEach-Object { Join-Path $env:WINDIR "Microsoft.NET\$_\v4.0.30319\csc.exe" } |
    Where-Object { Test-Path -LiteralPath $_ -PathType Leaf } |
    Select-Object -First 1
if (-not $compiler) {
    throw 'The Windows .NET Framework 4.x C# compiler was not found.'
}
$references = @('System.dll', 'System.Windows.Forms.dll', 'System.Web.Extensions.dll')
$compilerArguments = @('/nologo', '/target:winexe', '/platform:anycpu', '/optimize+', '/codepage:65001', "/out:$output")
$compilerArguments += $references | ForEach-Object { "/reference:$_" }
$packed = Join-Path $OutputDir 'HelpU2Write.editor.gz'
$stream = [IO.File]::Create($packed)
try {
    $gzip = New-Object System.IO.Compression.GZipStream($stream, [System.IO.Compression.CompressionMode]::Compress)
    try {
        $inputStream = [IO.File]::OpenRead($WebFile)
        try { $inputStream.CopyTo($gzip) } finally { $inputStream.Dispose() }
    } finally { $gzip.Dispose() }
} finally { $stream.Dispose() }
$compilerArguments += "/resource:$packed,offline.html.gz" 
if (Test-Path -LiteralPath $icon -PathType Leaf) { $compilerArguments += "/win32icon:$icon" }
$compilerArguments += $source
& $compiler @compilerArguments
if ($LASTEXITCODE -ne 0) { throw "HelpU2Write compilation failed ($LASTEXITCODE)." }
Get-Item -LiteralPath $output
