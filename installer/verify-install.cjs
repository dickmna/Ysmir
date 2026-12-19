// Run against an unpacked release with Vortex's native FOMOD installer.
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const root = path.resolve(process.argv[2]);
const { ModInstaller } = require(path.resolve(process.argv[3]));

const members = fs.readdirSync(root, { recursive: true })
    .filter(n => fs.statSync(path.join(root, n)).isFile()).map(n => n.replaceAll("/", "\\"));
const core = members.filter(n => n.startsWith("Core\\"));
const patch = "Ysmir - Immersive Illusion Spells Patch.esp";
const main = "Ysmir - Shout System Overhaul.esp";
const ussepPatch = "Ysmir - USSEP Patch.esp";
const ussep = "unofficial skyrim special edition patch.esp";
const deps = ["gts spells addon.esp", "gts spells throw voice tweak.esp"];
assert.equal(core.length, 108);
for (const name of ["FreeformHighHrothgarBScript", "YSMR_AncientDragonborn"])
    assert(core.some(n => n.toLowerCase() === ("Core\\Scripts\\" + name + ".pex").toLowerCase()));
assert.equal(core.filter(n => n.toLowerCase().includes("\\ysmir\\fury\\")).length, 23);
assert.equal(members.filter(n=>n.endsWith(".esp")).length,19);
assert(core.includes("Core\\meshes\\ysmir\\storm\\lightning.nif"));
assert(!core.some(n => /MPSShockImpacts02\.nif|\\magic\\LightningBolt03\.nif/i.test(n)));
assert(!members.some(n => /(?:^|\\)(?:ysmir(?:words)?\.txt|[^\\]+\.(?:bat|cmd))$/i.test(n)));
assert(ModInstaller.testSupported(members, ["XmlScript"]).supported);

async function install(active, installed, type, selection, mask=31) {
    let choose, next, visited = false;
    const api = new ModInstaller(onlyActive => onlyActive ? active : installed,
        () => "2.11.0", () => "1.7.104.0", () => "2.3.1",
        (name, _, set, advance) => {
            assert.equal(name, "Ysmir - Shout System Overhaul");
            choose = set;
            next = advance;
        }, () => {}, (steps, index) => {
            const step = steps[index];
            if (!step?.optionalFileGroups || visited) return;
            visited = true;
            assert.equal(steps.length, 1);
            const [game,group] = step.optionalFileGroups.group;
            assert.equal(game.options.length,5);
            assert(game.options.every(x=>x.type==='Recommended' && x.selected));
            const chosen=game.options.filter((_,i)=>mask&(1<<i)).map(x=>x.id);
            const [option] = group.options;
            assert.equal(group.options.length, 1);
            assert.equal(option.name, "Immersive Illusion Spells");
            assert.equal(option.type, type);
            assert.equal(option.selected, type === "Recommended");
            setImmediate(() => {
                if(mask!==31) choose(step.id,game.id,chosen);
                if (selection !== undefined) choose(step.id, group.id, selection ? [option.id] : []);
                setTimeout(() => next(true, step.id), 25);
            });
        });
    const result = await api.install(members, [], "Data", root, null, false, true);
    assert(visited && result);
    const copies = result.instructions.filter(i => i.type === "copy");
    const expected = core.map(n => [n.toLowerCase(), n.slice(5).toLowerCase()]);
    let id=((mask&3)|((mask>>1)&12)).toString(16);
    expected.push([("Variants\\"+id+"\\"+main).toLowerCase(),main.toLowerCase()]);
    for (const dir of [mask&2?"Scaled":"Fixed",mask&4?"Walls":null,mask&16?"Exchange":null]) {
        if(!dir)continue;
        for(const n of members.filter(n=>n.startsWith(dir+"\\"))) expected.push([n.toLowerCase(),n.slice(dir.length+1).toLowerCase()]);
    }
    if (active.includes(ussep))
        expected.push([("Optional\\" + ussepPatch).toLowerCase(), ussepPatch.toLowerCase()]);
    if (selection ?? type === "Recommended") expected.push([((mask&1?"Optional\\":"Optional\\Official\\") + patch).toLowerCase(), patch.toLowerCase()]);
    assert.deepEqual(copies.map(i => [i.source.toLowerCase(), i.destination.toLowerCase()]).sort(), expected.sort());
}

(async () => {
    for(let i=0;i<32;i++) {
        await install([],[],'NotUsable',undefined,i);
        await install([ussep,...deps],[ussep,...deps],'Recommended',undefined,i);
    }
    for (const state of ["missing", "inactive", "active"]) {
        const installedUssep = state === "missing" ? [] : [ussep];
        const activeUssep = state === "active" ? [ussep] : [];
        for (const available of [[], [deps[0]], [deps[1]]])
            await install([...activeUssep, ...available], [...installedUssep, ...available], "NotUsable");
        for (const active of [[], [deps[0]], [deps[1]]]) {
            await install([...activeUssep, ...active], [...installedUssep, ...deps], "Optional");
            await install([...activeUssep, ...active], [...installedUssep, ...deps], "Optional", true);
        }
        await install([...activeUssep, ...deps], [...installedUssep, ...deps], "Recommended");
        await install([...activeUssep, ...deps], [...installedUssep, ...deps], "Recommended", false);
    }
    console.log("97 isolated installer scenarios passed.");
    process.exit(0);
})().catch(err => { console.error(err); process.exit(1); });
setTimeout(() => { console.error("Timed out waiting for the installer."); process.exit(2); }, 60000);
