[CmdletBinding()]
param(
    [string]$JdkHome = $env:JAVA_HOME,
    [string]$BuildTools,
    [string]$PlatformJar,
    [string]$Scratch,
    [string]$NativeWorkRoot = [IO.Path]::GetTempPath(),
    [string]$OutputApk
)
$ErrorActionPreference = 'Stop'
$appRoot = $PSScriptRoot
$workspace = [IO.Path]::GetFullPath((Join-Path $appRoot '..\..\..\..'))
$mobile = Join-Path (Split-Path -Parent $appRoot) 'mobile'

if (-not $BuildTools -and $env:ANDROID_HOME) {
    $BuildTools = Join-Path $env:ANDROID_HOME 'build-tools\35.0.0'
}
if (-not $PlatformJar -and $env:ANDROID_HOME) {
    $PlatformJar = Join-Path $env:ANDROID_HOME 'platforms\android-35\android.jar'
}
if (!$JdkHome -or !$BuildTools -or !$PlatformJar) {
    throw 'Specify -JdkHome, -BuildTools and -PlatformJar or set JAVA_HOME and ANDROID_HOME.'
}
if (-not $Scratch) { $Scratch = Join-Path $workspace 'outputs\DragonZ\安卓\build' }
if (-not $OutputApk) { $OutputApk = Join-Path $workspace '帮你写-Android.apk' }
$javac = Join-Path $JdkHome 'bin\javac.exe'
$java = Join-Path $JdkHome 'bin\java.exe'
$jar = Join-Path $JdkHome 'bin\jar.exe'
$keytool = Join-Path $JdkHome 'bin\keytool.exe'
$aapt = Join-Path $BuildTools 'aapt2.exe'
$align = Join-Path $BuildTools 'zipalign.exe'
$d8 = Join-Path $BuildTools 'lib\d8.jar'
$signer = Join-Path $BuildTools 'lib\apksigner.jar'
$lambdaStubs = Join-Path $BuildTools 'core-lambda-stubs.jar'
foreach ($required in @($javac, $java, $jar, $keytool, $aapt, $align, $d8, $signer, $lambdaStubs, $PlatformJar, (Join-Path $mobile 'index.html'))) {
    if (-not (Test-Path -LiteralPath $required -PathType Leaf)) { throw "Missing required input $required" }
}

function Invoke-BuildTool([string]$Tool, [string[]]$ToolArguments) {
    & $Tool @ToolArguments
    if ($LASTEXITCODE -ne 0) { throw "Build tool failed ($LASTEXITCODE): $Tool" }
}

$private = Join-Path $Scratch 'local-signing'
# Windows aapt2 cannot reliably open resource paths containing non-ASCII characters.
# Use an isolated ASCII staging directory and retain the signed APK at the requested path.
$work = Join-Path ([IO.Path]::GetFullPath($NativeWorkRoot)) ('HelpU2WriteAndroid-' + [Guid]::NewGuid().ToString('N'))
if ($work -match '[^\x00-\x7F]') {
    throw 'Specify -NativeWorkRoot in a writable directory containing only ASCII path characters.'
}
$assets = Join-Path $work 'assets\mobile'
$classes = Join-Path $work 'classes'
$dex = Join-Path $work 'dex'
New-Item -ItemType Directory -Path $private, $assets, $classes, $dex -Force | Out-Null
foreach ($file in Get-ChildItem -LiteralPath $mobile -File) {
    if ($file.Extension -in @('.html','.css','.js','.png','.svg','.webp','.ico','.json','.webmanifest')) {
        Copy-Item -LiteralPath $file.FullName -Destination $assets
    }
}
$manifest = Join-Path $work 'AndroidManifest.xml'
$resources = Join-Path $work 'res'
$sourceTree = Join-Path $work 'src'
$platform = Join-Path $work 'android.jar'
$lambda = Join-Path $work 'core-lambda-stubs.jar'
Copy-Item -LiteralPath (Join-Path $appRoot 'AndroidManifest.xml') -Destination $manifest
Copy-Item -LiteralPath (Join-Path $appRoot 'res') -Destination $resources -Recurse
Copy-Item -LiteralPath (Join-Path $appRoot 'src') -Destination $sourceTree -Recurse
Copy-Item -LiteralPath $PlatformJar -Destination $platform
Copy-Item -LiteralPath $lambdaStubs -Destination $lambda
$compiled = Join-Path $work 'compiled.zip'
$unsigned = Join-Path $work 'unsigned.apk'
$aligned = Join-Path $work 'aligned.apk'
$classJar = Join-Path $work 'classes.jar'
$sources = @(Get-ChildItem -LiteralPath $sourceTree -Filter '*.java' -File -Recurse |
    Select-Object -ExpandProperty FullName)

Invoke-BuildTool $aapt @('compile','--dir',$resources,'-o',$compiled)
Invoke-BuildTool $aapt @('link','-o',$unsigned,'--manifest',$manifest,'-I',$platform,'-A',(Split-Path -Parent $assets),$compiled)
Invoke-BuildTool $javac (@('-encoding','UTF-8','-source','8','-target','8','-bootclasspath',"$platform;$lambda",'-d',$classes) + $sources)
Invoke-BuildTool $jar @('--create','--file',$classJar,'-C',$classes,'.')
Invoke-BuildTool $java @('-cp',$d8,'com.android.tools.r8.D8','--release','--min-api','24','--lib',$platform,'--output',$dex,$classJar)

Add-Type -AssemblyName System.IO.Compression.FileSystem
$archive = [IO.Compression.ZipFile]::Open($unsigned, [IO.Compression.ZipArchiveMode]::Update)
try {
    [IO.Compression.ZipFileExtensions]::CreateEntryFromFile($archive,(Join-Path $dex 'classes.dex'),'classes.dex',
        [IO.Compression.CompressionLevel]::Optimal) | Out-Null
} finally { $archive.Dispose() }
Invoke-BuildTool $align @('-f','4',$unsigned,$aligned)

$keystore = Join-Path $private 'inkisle-dev.p12'
$passwordFile = Join-Path $private 'inkisle-dev.pass'
if ((Test-Path -LiteralPath $keystore) -ne (Test-Path -LiteralPath $passwordFile)) {
    throw 'Local signer files are incomplete. Restore both, or choose a fresh scratch directory.'
}
if (-not (Test-Path -LiteralPath $keystore)) {
    $bytes = New-Object byte[] 32
    $random = [Security.Cryptography.RandomNumberGenerator]::Create()
    try { $random.GetBytes($bytes) } finally { $random.Dispose() }
    $password = [BitConverter]::ToString($bytes).Replace('-','')
    $env:INKISLE_LOCAL_SIGNER = $password
    try {
        Invoke-BuildTool $keytool @('-genkeypair','-storetype','PKCS12','-keystore',$keystore,
            '-alias','inkisle-local','-storepass:env','INKISLE_LOCAL_SIGNER','-keyalg','RSA','-keysize','2048',
            '-validity','10950','-dname','CN=HelpU2Write local build','-noprompt')
        [IO.File]::WriteAllText($passwordFile, $password)
    } finally { Remove-Item Env:INKISLE_LOCAL_SIGNER -ErrorAction SilentlyContinue }
}
$env:INKISLE_LOCAL_SIGNER = [IO.File]::ReadAllText($passwordFile).Trim()
$signed = Join-Path $work 'signed.apk'
try {
    Invoke-BuildTool $java @('-jar',$signer,'sign','--ks',$keystore,'--ks-key-alias','inkisle-local',
        '--ks-pass','env:INKISLE_LOCAL_SIGNER','--out',$signed,$aligned)
} finally { Remove-Item Env:INKISLE_LOCAL_SIGNER -ErrorAction SilentlyContinue }

Invoke-BuildTool $java @('-jar',$signer,'verify','--verbose',$signed)
Invoke-BuildTool $align @('-c','4',$signed)
Copy-Item -LiteralPath $signed -Destination $OutputApk -Force
Get-Item -LiteralPath $OutputApk | Select-Object Name, Length
Get-FileHash -LiteralPath $OutputApk -Algorithm SHA256 | Select-Object Algorithm, Hash

