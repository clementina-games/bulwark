// Walks through every stage with a CHEATS build (Select clears a stage):
// boots, starts at stage --from (default 1), and for each stage waits for
// play, saves a screenshot, presses Select, and follows the tally.
//   python3 tools/make_manifest.py --cheats && clementina build
//   node tools/walk.mjs [--from N] [--to N] [--shots dir]
import {spawnSync} from 'node:child_process';
import {existsSync, mkdirSync, readFileSync, writeFileSync} from 'node:fs';
import {dirname, join, resolve} from 'node:path';
import {fileURLToPath} from 'node:url';

// The SDK checkout: CLEMENTINA_SDK, else a clementina-sdk beside this repo or beside its folder.
const repo = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const sdk = process.env.CLEMENTINA_SDK
  ?? [resolve(repo, '../clementina-sdk'), resolve(repo, '../../clementina-sdk')].find(d => existsSync(d))
  ?? resolve(repo, '../clementina-sdk');
const {startEmulatorProcess} = await import(join(sdk, 'packages/emulator-client/dist/node.js'));
const bin = join(process.env.HOME, '.clementina/bin');
const arg = (n, d) => { const i = process.argv.indexOf(n); return i < 0 ? d : process.argv[i + 1]; };
const FROM = Number(arg('--from', 1)), TO = Number(arg('--to', 35));
const SHOTS = arg('--shots', 'shots/walk');
mkdirSync(SHOTS, {recursive: true});
const L = {};
for (const line of readFileSync('build/bulwark.lbl', 'utf8').split('\n')) {
  const m = line.match(/^al ([0-9A-F]+) \.(\w+)$/); if (m) L[m[2]] = parseInt(m[1], 16);
}
const K = {RIGHT: 0x4F, LEFT: 0x50, ENTER: 0x28, TAB: 0x2B};
const sleep = ms => new Promise(r => setTimeout(r, ms));
const e = await startEmulatorProcess({executable: join(bin, 'clementina-automation'), sdRoot: resolve('build/sd')});
const c = e.client;
const mode = async () => (await c.readMemory(0x280, 3))[2];
const peek = async (name) => (await c.readMemory(L[name], 1))[0];
async function tap(k, ms = 70) { await c.setHidUsage(7, K[k], true); await sleep(ms); await c.setHidUsage(7, K[k], false); await sleep(70); }
async function until(f, ms = 30000) { const t = Date.now(); while (Date.now() - t < ms) { if (await f()) return true; await sleep(50); } return false; }
async function shot(name) {
  await c.pause();
  const vb = join(SHOTS, name + '.video.bin');
  writeFileSync(vb, Buffer.from(await c.video()));
  const r = spawnSync(join(bin, 'clementina-render'), [vb]);
  writeFileSync(join(SHOTS, name + '.png'), r.stdout);
  await c.run();
}
try {
  await c.launchBoot();
  await until(async () => (await mode()) === 1);
  await sleep(500);
  await tap('ENTER');
  await until(async () => (await mode()) === 6);
  for (let i = 1; i < FROM; i++) await tap('RIGHT');
  await tap('ENTER');
  for (let s = FROM; s <= TO; s++) {
    if (!await until(async () => (await mode()) === 2)) { console.log('stage', s, 'never started, mode', await mode()); break; }
    await sleep(1500);
    const lvl = await peek('level');
    await shot('stage' + String(s).padStart(2, '0'));
    await tap('TAB');
    const ok = await until(async () => (await mode()) === 7, 15000);
    console.log('stage', s, 'level', lvl, ok ? 'cleared' : 'NOT cleared, mode ' + await mode(), 'killed', await peek('en_killed'));
    if (!ok) break;
  }
  if (TO === 35) { await until(async () => (await mode()) === 5, 20000); console.log('final mode', await mode()); await sleep(2500); await shot('ending'); }
} finally { await e.close(); }
