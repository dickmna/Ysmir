Ysmir - Immersive Illusion Spells Patch 1.2.2

For Ysmir 1.4.6 through 1.4.10 and Immersive Illusion Spells 1.3.1.

Install
Install both main mods and enable Immersive Illusion Spells' Throw Voice addon.
Install this archive with Vortex or MO2 and enable its plugin.
Load this patch after Ysmir and GTS Spells Throw Voice Tweak.esp.

Required plugins
Ysmir - Shout System Overhaul.esp
GTS Spells Addon.esp
GTS Spells Throw Voice Tweak.esp
Their normal official-game dependencies are also required.

Keep the original Throw Voice addon enabled. It is an explicit master of this
patch, so dependency-based sorting places the compatibility patch after it.

Behavior
All three words retain Ysmir's five-second base recovery. The shout menu uses
the corrected front wave and the original Throw Voice stripe texture from Ysmir.
All three words target the aimed surface and use Skyrim's impact wave and voice marker.
The second and third words use Immersive Illusion Spells' invisible area projectile.
Its blindness retains the original target conditions, area of 250, base magnitudes
of 40 and 80, and base durations of 15 and 30 seconds.
The enhanced effects already carry MagicShout and remain eligible for Ysmir's
dragon-soul scaling. Existing recovery modifiers still apply to the base time.

The ESL-flagged ESP overrides Throw Voice and its two enhanced spells. Two private
magic effects supply the original impact and the blindness mechanics.
Their invisible projectile uses Skyrim's standard empty-projectile range so the
original shout's targeting distance governs placement.

Validation
Built and independently checked against the versions above. Plugin structure,
masters, word/spell references, recovery values, growth eligibility, and the
restricted change scope were verified offline. No in-game test was performed.

安装说明
先安装 Ysmir 1.4.6 至 1.4.10 中的一版，以及 Immersive Illusion Spells 1.3.1，启用后者的
GTS Spells Throw Voice Tweak.esp，再安装本补丁。
保留原作者的龙吼调整插件。本补丁将它与 Ysmir 设为前置，自动排序时
会排在它们之后。
一至三词均使用原版目标点法术，在准星落点触发命中特效和声音标记。二、三词保留致盲和龙魂成长，基础冷却五秒。
二、三词通过不可见弹体传递范围致盲。三个词级的落点均使用原版冲击波，菜单沿用主包的投声专属模型。
此前装过独立模型修复的玩家，在这套组合里停用其 Forceful Tongue 与沉浸式幻术三方补丁。

Source/build
The builder is GPL-3.0-only, as specified in ../../builder/LICENSE.
Run rebuild.ps1 with -IllusionRoot pointing at the extracted official 1.3.1
archive and -GameData pointing at Skyrim Special Edition's Data directory.
The build uses the existing Ysmir package; it does not rebuild or change it.
Reference mods and their assets are not included in this optional patch.
