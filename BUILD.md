# 构建 Ysmir 2.0.0

本版从原始英文 1.7.1 FOMOD 提取已验证主插件、音频、资源、未改动脚本和兼容补丁。从 1.8.0 仅导入兑换消息及其列表。Release20.cs 在 16 个主插件和 USSEP 补丁中同步三英雄的等级与菲迪尔的法术表。两个归档的固定哈希见 build_release.py。保留文件名 Ysmir - Shout System Overhaul v1.7.1 - FOMOD.zip 和 Ysmir - Shout System Overhaul v1.8.0 - FOMOD.zip，放在同一个输入目录。

构建需要 .NET 9、Mutagen 0.53.1、PowerShell、Python 3 和 lz4。ArtPython 可另用已安装 NumPy 和 Pillow 的解释器。PapyrusImports 指向具备原版函数声明的源码目录。通过 PapyrusFlags 指定本地 Creation Kit 的标志文件。三英雄补丁的验证需要本机 USSEP 插件，可用 YSMIR_USSEP_PLUGIN 覆盖 Data 下的默认路径。构建脚本取用本地官方 Data 和 Papyrus Compiler。用 Champollion 反编译与反汇编。可选的 BCE 开关需要本地吟游诗人学院 BSA，并单独生成 C0DA 兼容补丁。InstallerModule 参数接受独立的 modinstaller.node，供 Node.js 解析压缩包安装步骤。

```powershell
./rebuild.ps1 -GameData 'D:\Games\Skyrim Special Edition\Data' -ReleaseDirectory 'D:\Ysmir\Releases' -PapyrusImports 'D:\Papyrus\Source' -PapyrusFlags 'D:\Papyrus\TESV_Papyrus_Flags.flg' -Champollion 'D:\Tools\Champollion.exe' -ArtPython 'D:\Tools\Python\python.exe' -InstallerModule 'D:\Tools\modinstaller.node' -BCE
```

构建器以 --v2 运行 Release20.cs。16 份同名主插件的四个开关依次占低到高四位，分别控制冷却、成长、治疗和兑换。词墙脚本独立安装，形成 32 种组合。每次只装一个主插件。1.8.0 的原入口消息保留历史编号，运行时直接显示兑换选单。YSMR_ 前缀的选项常量由既有玩家别名在初始化和读档时读取。启用兑换才安装 1.8.0 改写的 DLC2MiraakAltarActivator，普通黑书沿用原版转发行为。

模型与纹理由 builder/summit_art.py 生成，沿用原版幻术星座中六颗星的旋转和闪烁效果。rebuild.ps1 调用 builder/summit_compare.py 的 `--collect-fx` 和 `--installer`，依次读取原版特效贴图并从模型生成安装器预览。安装包由 package_runtime.py 生成到 dist。脚本在打包前运行 verify.py，打包后运行 verify_release.py。原 C# 构建路径保留用于查阅 1.7.1 实现。新版本必须继续在 inputs/stable-formids.json 末尾分配 ID。

## 2.0.0 双龙纹样

已有完整 2.0.0 构建和原安装包时，可以在原命令后加 `-SummitArtOnly`。此时只重新生成纹样，比较原包并限制改动为双龙 NIF、DDS 与安装器预览。BCE 小补丁沿用已有成品。普通构建命令同样生成新版纹样。

复现本地比较图需要保持 YSMIR_GAME_DATA 指向本机 Data，并提供 ConstellationsNewSkills.esp 和该模组的模型与贴图。运行 `python builder/summit_compare.py --collect` 读取本地资料，再用带 NumPy 和 Pillow 的解释器运行 `builder/summit_compare.py`。用于对照的原版星图和特效贴图留在本地，游戏运行时星光直接引用原版贴图。比较图、交互页、投影数据位于 reports/summit-*。

在上述对比图生成后，运行 `python builder/summit_motion.py` 生成本地 GIF 动图，FFMPEG 环境变量可指定编码器路径。加 `--webp` 可用 Pillow 导出动态 WebP。星光位置、闪烁和涟漪依据模型关键帧计算，场景光照、折射和后处理以实际游戏为准。
