param(
    [Parameter(Mandatory=$true)][string]$GameData,
    [Parameter(Mandatory=$true)][string]$ReleaseDirectory,
    [Parameter(Mandatory=$true)][string]$PapyrusImports,
    [Parameter(Mandatory=$true)][string]$Champollion,
    [string]$ArtPython = 'python',
    [string]$PapyrusCompiler,
    [string]$PapyrusFlags = (Join-Path $PSScriptRoot 'inputs\TESV_Papyrus_Flags.flg'),
    [string]$InstallerModule,
    [switch]$SummitArtOnly,
    [switch]$BCE
)
$ErrorActionPreference = 'Stop'
Push-Location -LiteralPath $PSScriptRoot
try {
    $env:PYTHONUTF8='1'
    $env:YSMIR_GAME_DATA=(Resolve-Path -LiteralPath $GameData).Path
    $env:YSMIR_RELEASE_DIR=(Resolve-Path -LiteralPath $ReleaseDirectory).Path
    $env:YSMIR_PAPYRUS=(Resolve-Path -LiteralPath $PapyrusImports).Path
    $env:YSMIR_CHAMP=(Resolve-Path -LiteralPath $Champollion).Path
    $env:YSMIR_FLAGS=(Resolve-Path -LiteralPath $PapyrusFlags).Path
    if (!$PapyrusCompiler) { $PapyrusCompiler=Join-Path (Split-Path $env:YSMIR_GAME_DATA) 'Papyrus Compiler\PapyrusCompiler.exe' }
    $env:YSMIR_COMPILER=(Resolve-Path -LiteralPath $PapyrusCompiler).Path
    $options=@()
    if ($BCE) {$options+='--bce'}
    if (!$SummitArtOnly) {
        & dotnet build builder/Ysmir.Builder.csproj --nologo -p:NuGetAudit=false
        if ($LASTEXITCODE) {throw 'Builder compilation failed'}
        & python build_release.py @options
        if ($LASTEXITCODE) {throw 'Release import or script compilation failed'}
    }
    & $ArtPython builder/summit_art.py
    if ($LASTEXITCODE) {throw 'Summit mesh or texture generation failed'}
    & python builder/summit_compare.py --collect-fx
    if ($LASTEXITCODE) {throw 'Could not load the original Apocrypha effect maps'}
    & $ArtPython builder/summit_compare.py --installer
    if ($LASTEXITCODE) {throw 'Summit installer preview failed'}
    if (!$SummitArtOnly) {
        & dotnet exec builder/bin/Debug/net9.0/Ysmir.Builder.dll $PSScriptRoot --v2
        if ($LASTEXITCODE) {throw 'Plugin generation failed'}
        & python build_release.py --report
        if ($LASTEXITCODE) {throw 'Build report generation failed'}
    }
    & python verify.py
    if ($LASTEXITCODE) {throw 'Main plugin verification failed'}
    if ($SummitArtOnly) {
        # Keep the existing BCE archive and all executable content byte-identical.
        & python package_runtime.py --summit-art-only
    } else {
        & python package_runtime.py @options
    }
    if ($LASTEXITCODE) {throw 'Packaging failed'}
    & python verify_release.py @options
    if ($LASTEXITCODE) {throw 'Release verification failed'}
    if ($InstallerModule) {
        & node installer/verify-install.cjs dist/unpack $InstallerModule
        if ($LASTEXITCODE) {throw 'Installer simulation failed'}
    }
} finally { Pop-Location }
