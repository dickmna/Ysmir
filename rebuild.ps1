param(
    [Parameter(Mandatory=$true)][string]$GameData,
    [Parameter(Mandatory=$true)][string]$ForcefulTongue,
    [Parameter(Mandatory=$true)][string]$ElementalFury,
    [Parameter(Mandatory=$true)][string]$WhirlwindSprint,
    [Parameter(Mandatory=$true)][string]$SoulTear,
    [Parameter(Mandatory=$true)][string]$ShoutModelFix,
    [Parameter(Mandatory=$true)][string]$ThunderingBsa,
    [Parameter(Mandatory=$true)][string]$Airgetlam,
    [Parameter(Mandatory=$true)][string]$StormVoice,
    [Parameter(Mandatory=$true)][string]$PapyrusCompiler,
    [Parameter(Mandatory=$true)][string[]]$PapyrusImports,
    [Parameter(Mandatory=$true)][string]$PapyrusFlags,
    [Parameter(Mandatory=$true)][string]$Champollion,
    [Parameter(Mandatory=$true)][string]$VaerArchive,
    [Parameter(Mandatory=$true)][string]$BaselineArchive,
    [string]$PreviousAudioPlugin
)
$ErrorActionPreference = 'Stop'
$taskRoot = $PSScriptRoot
$env:YSMIR_GAME_DATA = (Resolve-Path -LiteralPath $GameData).Path
$env:YSMIR_FT_PLUGIN = (Resolve-Path -LiteralPath $ForcefulTongue).Path
$env:YSMIR_ELEMENTAL_PLUGIN = (Resolve-Path -LiteralPath $ElementalFury).Path
$env:YSMIR_SPRINT_PLUGIN = (Resolve-Path -LiteralPath $WhirlwindSprint).Path
$env:YSMIR_SOUL_TEAR_PLUGIN = (Resolve-Path -LiteralPath $SoulTear).Path
$env:YSMIR_SHOUT_MODEL_FIX = (Resolve-Path -LiteralPath $ShoutModelFix).Path
$env:YSMIR_AIRGETLAM = (Resolve-Path -LiteralPath $Airgetlam).Path
$env:YSMIR_STORM_VOICE = (Resolve-Path -LiteralPath $StormVoice).Path
$env:YSMIR_PREVIOUS_AUDIO_PLUGIN = if ($PreviousAudioPlugin) { (Resolve-Path -LiteralPath $PreviousAudioPlugin).Path }
$env:YSMIR_BASELINE = (Resolve-Path -LiteralPath $BaselineArchive).Path
$taskProject = Join-Path $taskRoot 'builder\Ysmir.Builder.csproj'
& dotnet build $taskProject --nologo
if ($LASTEXITCODE -ne 0) { throw 'Builder compilation failed.' }
& python (Join-Path $taskRoot 'builder/fury_art.py') $VaerArchive $env:YSMIR_GAME_DATA
if ($LASTEXITCODE -ne 0) { throw 'Elemental Fury art generation failed.' }
$arcTool = Join-Path $taskRoot 'storm-call-lightning-vfx-fix\no-skse\build_mesh.py'
& python $arcTool $env:YSMIR_GAME_DATA --write-arc (Join-Path $taskRoot 'builder\obj\storm-call-arc.nif')
if ($LASTEXITCODE -ne 0) { throw 'Storm Call beam generation failed.' }
$voiceOutput = Join-Path $taskRoot 'package\Ysmir - Shout System Overhaul.bsa'
$voiceReport = Join-Path $taskRoot 'reports\player-voice.json'
$voiceEncoder = Join-Path (Split-Path $env:YSMIR_GAME_DATA) 'Tools\Audio\xwmaencode.exe'
& python (Join-Path $taskRoot 'builder\shout_voice.py') --game $env:YSMIR_GAME_DATA --template $ThunderingBsa --encoder $voiceEncoder --output $voiceOutput --report $voiceReport
if ($LASTEXITCODE -ne 0) { throw 'Player voice archive generation failed.' }
& dotnet exec (Join-Path $taskRoot 'builder\bin\Debug\net9.0\Ysmir.Builder.dll') $taskRoot
if ($LASTEXITCODE -ne 0) { throw 'Plugin generation failed.' }
$taskSources = Join-Path $taskRoot 'package\Source\Scripts'
$taskPex = Join-Path $taskRoot 'package\Scripts'
$taskDecompiled = Join-Path $taskRoot 'verify-decompiled'
New-Item -ItemType Directory -Path $taskPex,$taskDecompiled -Force | Out-Null
$questInterface = Join-Path $taskRoot 'inputs\quest-interface'
foreach ($interface in @('dlc1vqdragonscript.pex','visualeffect.pex')) {
    & $Champollion (Join-Path $questInterface $interface) -p $questInterface --no-debug-line
    if ($LASTEXITCODE -ne 0) { throw "Could not read the stock Papyrus interface: $interface" }
}
$taskImports = (@($taskSources,$questInterface) + @($PapyrusImports | ForEach-Object { (Resolve-Path -LiteralPath $_).Path })) -join ';'
foreach ($taskSource in Get-ChildItem -LiteralPath $taskSources -Filter '*.psc') {
    & $PapyrusCompiler $taskSource.BaseName "-i=$taskImports" "-o=$taskPex" "-f=$PapyrusFlags"
    if ($LASTEXITCODE -ne 0) { throw "Script compilation failed: $($taskSource.Name)" }
}
& python (Join-Path $taskRoot 'audit_release.py')
if ($LASTEXITCODE -ne 0) { throw 'Baseline script check failed.' }
foreach ($taskScript in Get-ChildItem -LiteralPath $taskPex -Filter '*.pex') {
    & $Champollion $taskScript.FullName -p $taskDecompiled --no-debug-line
    if ($LASTEXITCODE -ne 0) { throw "Script verification failed: $($taskScript.Name)" }
}
& python (Join-Path $taskRoot 'verify.py')
if ($LASTEXITCODE -ne 0) { throw 'Offline validation failed.' }
