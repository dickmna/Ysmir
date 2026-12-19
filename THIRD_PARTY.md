# 来源与许可

本仓库公开 Ysmir 的生成逻辑、脚本修改与验证工具。游戏文件、参考插件及其模型纹理由构建者自行取得，不放入仓库或 GitHub Release。

| 来源 | 作者 / 本次输入 | 用途与公开范围 |
| --- | --- | --- |
| Skyrim 与 Dragonborn | Bethesda，本地官方主文件和脚本 | 沿用火焰吐息与帕图纳克斯授课的原版接口，重写对应事件和函数。召唤数量参考 Dragon Storm 与 Conjure Ancients 的龙魂阈值。修复对照 USSEP 和 Forceful Tongue 的实物与记录。 |
| Unofficial Skyrim Special Edition Patch | Unofficial Patch Project Team，构建时读取本地 ESP | 自动安装的兼容补丁将松加德三英雄的防扒窃脚本绑定与 Ysmir 的等级、战斗配置和装备合并。脚本由 USSEP 提供。 |
| [Slow Time Edit](https://www.nexusmods.com/skyrimspecialedition/mods/62686) | 1.0，本地下载的原 ESP | 参考限时天赋与二段原生施放的记录结构，保留 Ysmir 自己的三档数值。 |
| [Community Shaders Shout Inventory Model Fix](https://www.nexusmods.com/skyrimspecialedition/mods/185443) | 本地 Mesh Replacer Test 2.0.0-test1，安装包署名 Codex | 构建时读取三个修复模型，并把投声原有条纹材质移植到修复后的白色模型。参考输入由构建者自行取得。 |
| [Overpowered Soul Tear](https://www.nexusmods.com/skyrimspecialedition/mods/76327?tab=files) | Kotoy，1.0，Vanilla damage version | 构建时读取三词锥形命中、死亡监听、复生活动效果、名额天赋和低词级数值，再接回黎明守卫的视觉。原参考插件由构建者自行取得。 |
| [Forceful Tongue — Shouts Overhaul](https://www.nexusmods.com/skyrimspecialedition/mods/36276) | Delta，3.0.9.1 | 龙吼结构、修正、冥想/黑书/召唤机制、三英雄职业、技能、法术、龙吼、天赋、装备及菜单资源的基础。生成器在本地读取 ESP/BSA；仓库包含经改写的必要 Papyrus 逻辑，不附 ESP/BSA、模型或纹理。作者允许署名修改与使用资产，禁止销售；第三方资产仍保留其来源限制。 |
| [Elemental Fury and Battle Fury Shout Overhaul and Compatibility](https://www.nexusmods.com/skyrimspecialedition/mods/93681) | Unstable / Unstable17，3.0，No Shaders 主插件 | 保留 1.4.15 的命中特效、音效和旧存档依赖。新命中由原版临时附魔判定。不发布原插件、DAC/OAR 文件或动画。作者页面不允许直接跨站转载原文件。 |
| [V.A.E.R. - Visual Animated Enchants Reborn](https://www.nexusmods.com/skyrimspecialedition/mods/145018) | L3st4t，2B | 本地构建使用火、冰、电、混沌四张 AE 纹理。双元素组合使用三张从上述贴图按条带拼合的纹理。专属模型沿用 Bethesda 原版元素狂暴的运动和发射时间，使用独立配色及左右手挂点。公开分发前须核对纹理授权。 |
| [Vibrant Weapons EAE](https://www.nexusmods.com/skyrimspecialedition/mods/111430) 和 [Vibrant Weapons First Person Patch](https://www.nexusmods.com/skyrimspecialedition/mods/78616) | 1.2.0 和 1.0 | 参考复合元素、左右手挂点和近景粒子密度。成品未收录这两包的模型、纹理和插件。 |
| [Whirlwind Sprint Redone](https://www.nexusmods.com/skyrimspecialedition/mods/49359) | Aleksi134，1.1，`WhirlwindSprintRedone version 2.esp` | 本地读取敌方碰撞斗篷与踉跄记录。作者页面限制转载、修改与资产使用，故 GitHub 不包含该输入或含有其记录的完整运行包。 |
| [词墙直接解锁的参考模组](https://www.nexusmods.com/skyrimspecialedition/mods/46794) | Nexus mod 46794 | 功能参考；在四个原生词墙脚本的 TeachWord 后加入 UnlockWord。没有捆绑该模组的下载文件。 |
| [Thundering Shouts](https://www.nexusmods.com/skyrimspecialedition/mods/14352?tab=description) | greentea101，SSE 版由 aleksi134 上传，1.1 主文件 | 提供玩家龙吼的文件范围、BSA 目录布局和回声参考。1.4.5 的录音及口型来自 Bethesda 官方英语语音包。 |
| [Airgetlam – Shouts SFX](https://www.nexusmods.com/skyrimspecialedition/mods/90696?tab=description) | Satafinix，1.0 | 本地构建使用寒霜吐息三级释放音。 |
| [Storm Voice – Shout SFX Skypatched](https://www.nexusmods.com/skyrimspecialedition/mods/156285) | pentapox，0.7，部分音频来自 Monument Studios | 本地构建使用 35 个音效和龙魂觉醒的三个混音设置。作者要求资产使用及重新上传事先取得许可。 |
| Skyrim / Dawnguard / Dragonborn | Bethesda Game Studios | 原生记录、脚本、Papyrus 接口和视觉依赖。风暴召唤专属主电弧由官方模型 LightningBolt03 派生。灵魂剥离的弹道、命中与复生使用黎明守卫的视觉。词墙覆盖及部分短桥接脚本来源于游戏逻辑。 |
| [Mutagen](https://github.com/Mutagen-Modding/Mutagen) | Noggog，0.53.1，GPL-3.0-only | 仅用于构建；通过 NuGet 获取。数据构建器以相同许可证提供，不捆绑其二进制。 |

原有来源的权限页面于 2026-11-15 核对，三项音频来源于 2026-11-25 核对。音频由构建者在本地提供，仓库仅保存构建逻辑和校验指纹。公开分发含音频的成品须另行确认各来源授权。

## 许可证范围

- `builder/*.cs` 与项目文件：GPL-3.0-only，见 `builder/LICENSE`。
- 原创 Python/PowerShell 工具、文档、`YSMR_ShoutCooldown.psc`、`YSMR_ElementalFury.psc` 和 `YSMR_VoicePush.psc` 的原创部分：MIT，见根目录 `LICENSE`。
- 其余 Papyrus 源码包含 Delta 或 Bethesda 的既有逻辑及 Ysmir 修改，保留上述来源权利；根目录 MIT 不覆盖原作者部分。
- 稳定 FormID、输入哈希和验证数据用于可复现构建，不授予参考输入的再分发许可。

`YSMR_` 及 `ysmir/` 是当前运行文件的专属命名空间。来源名称仍会出现在构建输入、代码注释与本文件中，以保持准确署名和可追溯性。

## 2.0.0

异典之巅模型沿用本地官方 Skyrim - Meshes0.bsa 中 ApoRespecIllusion.nif 的碰撞、折射、涟漪和朝向节点。双龙轮廓由独立曲线路径生成。兑换消息与流程沿用本机 Ysmir 1.8.0。未从 Constellations 复制模型、贴图或脚本。BCE 适配只使用录制状态接口。
