# 构建 Ysmir 1.7.0

运行成品不需要 SKSE 或其他模组。下面是源码重建所需工具和本地输入。

## 工具与输入

- Windows PowerShell、.NET SDK 9、Python 3、NumPy 和 lz4。
- Skyrim Special Edition / Anniversary Edition 的官方 Data 目录及 BSA，包括构建时读取的 HearthFires。主插件的实际 masters 只有 Skyrim、Update、Dawnguard、Dragonborn。
- Forceful Tongue 3.0.9.1 的 `ForcefulTongue.esp`，以及同目录同名 BSA。
- Ysmir 1.6.2 英文 FOMOD。使用 audit_release.py 校验整包 SHA-256。12 个未修改脚本和两个兼容补丁须与基线逐字节相同。对照旧记录逐条检查字段变更和新增 ID。
- V.A.E.R. – Visual Animated Enchants Reborn 2B（145018）本地 RAR，SHA-256 见 `builder/fury_art.py`。tar 需要支持 RAR。从 AE 的四张效果贴图中读取 BC7 数据。每张有四条纹理，三种双元素组合分别取两种元素的上下半张，沿用各自的压缩块和缩小级别。
- Nexus 93681 v3.0 的 `Main Files/No Shaders/Elemental Fury for MCO ADXP.esp`。
- Nexus 49359 v1.1 的 `WhirlwindSprintRedone version 2.esp`。
- Community Shaders Shout Inventory Model Fix 2.0.0-test1 的核心目录，内含 `meshes/Magic` 下的三个共用模型。输入文件及派生投声模型的指纹见 `inputs/shout-menu-fix-sha256.json`。
- Nexus 76327 v1.0 的可选 300 伤害版 `Soul Tear Area Of Effect Vanilla Damage.esp`。它只在构建和离线核对时使用。
- 完整 FOMOD 还需要 USSEP 的 ESP，以生成 `package/USSEP/Ysmir - USSEP Patch.esp`。该轻量补丁覆盖松加德三位英雄的 NPC 记录，声明 Skyrim.esm、USSEP 和 Ysmir 为前置。构建器从游戏 Data 目录读取 USSEP，也可用环境变量 `YSMIR_USSEP_PLUGIN` 指定文件。仅构建主模组时可省略。
- Thundering Shouts 1.1 主文件的 `Thundering Shouts.bsa` 提供 1,166 个文件的路径及封包布局。也可使用与 inputs/shout-audio-sha256.json 指纹一致的 Ysmir 发布版语音 BSA 作为布局模板。玩家配音全部从官方英文 `Skyrim - Voices_en0.bsa` 读取；二、三词释放通过游戏目录下的 Creation Kit 工具 `Tools/Audio/xwmaencode.exe` 解码，按原采样率叠加回声后编码。
- Airgetlam – Shouts SFX Addon 1.0 和 Storm Voice 0.7 的解包目录，均以含 `sound/` 的目录为根。龙魂觉醒的三条混音默认从 `storm voice shout sfx.esp` 读取，也可通过 `-PreviousAudioPlugin` 指定已核验的 Ysmir 1.4.2 或 1.4.10 ESP。映射见 `reports/shout-audio.json`。
- 官方 Creation Kit PapyrusCompiler.exe、原生脚本 import 源码、`TESV_Papyrus_Flags.flg`。
- [Champollion](https://github.com/Orvid/Champollion) 用于对编译出的 PEX 做独立反编译核对。

构建器从官方 Skyrim - Misc.bsa 取出杜耐维尔原任务脚本，用反编译得到的接口编译玩家别名。离线核验从 YSMIR_GAME_DATA 指定的目录读取五个官方主文件。玩家速度修正依据本地 Slow Time Edit 1.0 的记录结构实现。

参考插件的实际 SHA256 记录在 `reports/build.json` 的 `inputs`。NuGet 会获取固定声明版本的 Mutagen 0.53.1。

## 命令

将以下路径替换为自己的路径。`PapyrusImports` 可以有多个目录，需包含原生 Actor、ObjectReference、Quest、词墙监听器及其他被引用脚本的定义。

```powershell
.\rebuild.ps1 `
  -GameData 'D:\Games\Skyrim Special Edition\Data' `
  -ForcefulTongue 'D:\ModSources\ForcefulTongue\ForcefulTongue.esp' `
  -BaselineArchive 'D:\ModSources\Ysmir - Shout System Overhaul v1.6.2 - FOMOD.zip' `
  -VaerArchive 'D:\ModSources\VAEReborn FOMOD Version-145018-2B-1774169732.rar' `
  -ElementalFury 'D:\ModSources\ElementalFury\Main Files\No Shaders\Elemental Fury for MCO ADXP.esp' `
  -WhirlwindSprint 'D:\ModSources\WhirlwindSprint\WhirlwindSprintRedone version 2.esp' `
  -SoulTear 'D:\ModSources\Soul Tear Area Of Effect Vanilla Damage.esp' `
  -ShoutModelFix 'D:\ModSources\Shout Inventory Model Fix\00 Core' `
  -ThunderingBsa 'D:\ModSources\Thundering Shouts\Thundering Shouts.bsa' `
  -Airgetlam 'D:\ModSources\Airgetlam Shouts' `
  -StormVoice 'D:\ModSources\Storm Voice' `
  -PapyrusCompiler 'D:\Games\Skyrim Special Edition\Papyrus Compiler\PapyrusCompiler.exe' `
  -PapyrusImports @('D:\Papyrus\Vanilla', 'D:\Papyrus\DLC') `
  -PapyrusFlags 'D:\Papyrus\TESV_Papyrus_Flags.flg' `
  -Champollion 'D:\Tools\Champollion\Champollion.exe'
```

脚本会生成 ESP、SEQ、47 个美术资源、一个配音 BSA 和 51 个专属路径的音效，编译 14 个脚本，核对源码并复用 1.6.2 的 12 个未改动 PEX，保留两个原版脚本类的修改版，反编译整套脚本后运行 `verify.py`。风暴召唤的专属模型 `meshes/ysmir/storm/lightning.nif` 由 `storm-call-lightning-vfx-fix/no-skse/build_mesh.py` 从官方 `Skyrim - Meshes1.bsa` 的 LightningBolt03 生成。验证器对照第 2 版主电弧的指纹、Overpowered Soul Tear 的 11 条记录及黎明守卫的视觉引用。配音和音效指纹保存在 `inputs/shout-audio-sha256.json`。构建输出位于 `package/`。

发布记录的 ID 来自 `inputs/stable-formids.json`。新记录只能追加，不能重新压缩编号或重用已保留编号。当前验证器分别以 Overpowered Soul Tear 的弹体数据和黎明守卫的视觉字段为基准。

`inputs/miraak-shouts.json` 记录已审计的米拉克专用与灰胡子版本的原生冷却；其中 `overrideNeeded` 是此前统一五秒方案的历史标记。当前验证器要求这些记录全部不被覆盖，直接继承官方冷却。三英雄的共享玩家龙吼也会逐条检查。勇气召唤直接读取召唤体自己的装备。上古卷轴回忆继承松加德本体的属性、AI 和装备，保留独立法术列表。校验时核对主包以及安装 USSEP 补丁时三人的职业、技能、战斗风格、法术、龙吼和装备。回忆中的活人不带松加德光效。戈姆莱斯只在松加德和勇气召唤中保留治疗术，回忆版保留六种战斗龙吼。

保留本地 1.2.4 ESP 与安装包时，可运行 `python audit_1_2_5.py --baseline 'D:\Baselines\Ysmir-1.2.4.esp' --baseline-zip 'D:\Baselines\Ysmir - Shout System Overhaul v1.2.4.zip' --game-data 'D:\Games\Skyrim Special Edition\Data'`，独立确认只撤回五条米拉克覆盖，其余 350 条记录及资源、SEQ 不变，并核对官方冷却基线。旧版本审计工具保留用于对应版本。

## 生成本地安装包

主模组构建完成后，用本地的 Immersive Illusion Spells 1.3.1 解包目录构建投声兼容补丁，再生成安装包。

```powershell
.\patches\immersive-illusion\rebuild.ps1 -IllusionRoot 'D:\ModSources\Immersive Illusion Spells' -GameData 'D:\Games\Skyrim Special Edition\Data'
python package_runtime.py
```

成品为 `dist/Ysmir - Shout System Overhaul v1.7.0 - FOMOD.zip`，可用 MO2 或 Vortex 安装。安装器和包内说明均为英文。主模组包含配音 BSA、51 个 WAV、14 个 PEX、SEQ、36 个模型和 11 张纹理。所有安装使用同一个主 ESP，检测到 USSEP 已启用时自动加装三英雄补丁。沉浸式幻术的投声补丁单独选择。它的两个前置都已启用时默认勾选，两者都已安装但有前置尚未启用时可手动选择，缺少任一前置时该选项不可用。

用 Vortex 的原生安装器验证解压后的 ZIP 时，运行 `node installer/verify-install.cjs <解压目录> <modinstaller.node 的路径>`。附加参数 `python package_runtime.py --playtest` 仍可生成无 USSEP 的扁平主包和复测包。

完整运行包包含参考模组派生记录，遵守来源许可，仅在本地生成；GitHub Release 提供源码包。
