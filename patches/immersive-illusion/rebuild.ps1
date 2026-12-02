param(
    [Parameter(Mandatory=$true)][string]$IllusionRoot,
    [Parameter(Mandatory=$true)][string]$GameData,
    [string]$YsmirPlugin = (Join-Path $PSScriptRoot '..\..\package\Ysmir - Shout System Overhaul.esp'),
    [string]$OutputDirectory = (Join-Path $PSScriptRoot 'dist')
)
$ErrorActionPreference = 'Stop'
$illusionMain = Join-Path $IllusionRoot 'Immersive Illusion Spells\GTS Spells Addon.esp'
$illusionTweak = Join-Path $IllusionRoot 'Immersive Illusion Spells - Throw Voice\GTS Spells Throw Voice Tweak.esp'
if (!(Test-Path -LiteralPath $illusionMain)) { $illusionMain = Join-Path $IllusionRoot 'GTS Spells Addon.esp' }
if (!(Test-Path -LiteralPath $illusionTweak)) { $illusionTweak = Join-Path $IllusionRoot 'GTS Spells Throw Voice Tweak.esp' }
$vanillaPlugin = Join-Path $GameData 'Skyrim.esm'
foreach ($patchInput in @($YsmirPlugin, $illusionMain, $illusionTweak, $vanillaPlugin)) {
    if (!(Test-Path -LiteralPath $patchInput -PathType Leaf)) { throw "Missing input: $patchInput" }
}
$patchProject = Join-Path $PSScriptRoot 'builder\Ysmir.IllusionPatch.csproj'
& dotnet build $patchProject --nologo
if ($LASTEXITCODE -ne 0) { throw 'Optional patch builder compilation failed.' }
& dotnet (Join-Path $PSScriptRoot 'builder\bin\Debug\net9.0\Ysmir.IllusionPatch.dll') $YsmirPlugin $illusionMain $illusionTweak $vanillaPlugin $OutputDirectory
if ($LASTEXITCODE -ne 0) { throw 'Optional patch generation failed.' }
& python (Join-Path $PSScriptRoot 'verify_patch.py') --ysmir $YsmirPlugin --illusion $illusionMain --tweak $illusionTweak --vanilla $vanillaPlugin --output $OutputDirectory
if ($LASTEXITCODE -ne 0) { throw 'Optional patch binary verification failed.' }
