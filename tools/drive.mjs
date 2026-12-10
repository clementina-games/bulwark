// Drives BULWARK in the headless emulator: boots the card, runs a script of
// waits, key presses and screenshots, and saves PNGs.
//
//   node tools/drive.mjs <script.json> <outdir>
//
// Steps:
//   {"wait": ms}                       run for that wall time
//   {"down": "LEFT"} / {"up": "LEFT"}  hold or release a key
//   {"tap": "Z", "ms": 60}             press, run, release
//   {"shot": "name"}                   pause, save <outdir>/<name>.png, go on
//   {"mem": [address, count]}          print CPU memory
//   {"sym": "name", "count": n}        print memory at a label of build/bulwark.lbl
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

export const KEYS = {
  A: 0x04, D: 0x07, S: 0x16, W: 0x1A, X: 0x1B, Z: 0x1D, ENTER: 0x28, TAB: 0x2B, SPACE: 0x2C,
  RIGHT: 0x4F, LEFT: 0x50, DOWN: 0x51, UP: 0x52,
};
const labels = {};
for (const line of readFileSync('build/bulwark.lbl', 'utf8').split('\n')) {
  const m = line.match(/^al ([0-9A-F]+) \.(\w+)$/); if (m) labels[m[2]] = parseInt(m[1], 16);
}
const [scriptPath, outDir = 'shots'] = process.argv.slice(2);
const script = JSON.parse(readFileSync(scriptPath, 'utf8'));
mkdirSync(outDir, {recursive: true});
const sleep = ms => new Promise(r => setTimeout(r, ms));
const hex = bytes => bytes.map(b => (b ?? 0).toString(16).padStart(2, '0')).join(' ');

const emulator = await startEmulatorProcess({executable: join(bin, 'clementina-automation'), sdRoot: resolve('build/sd')});
const c = emulator.client;
try {
  await c.launchBoot();
  for (const step of script) {
    if (step.wait) await sleep(step.wait);
    if (step.down) await c.setHidUsage(7, KEYS[step.down], true);
    if (step.up) await c.setHidUsage(7, KEYS[step.up], false);
    if (step.tap) {
      await c.setHidUsage(7, KEYS[step.tap], true);
      await sleep(step.ms ?? 80);
      await c.setHidUsage(7, KEYS[step.tap], false);
      await sleep(step.after ?? 80);
    }
    if (step.mem) console.log('mem', step.mem[0].toString(16), hex(await c.readMemory(step.mem[0], step.mem[1])));
    if (step.sym) console.log(step.sym, hex(await c.readMemory(labels[step.sym], step.count ?? 1)));
    if (step.state) console.log('state', JSON.stringify(await c.state()));
    if (step.shot) {
      await c.pause();
      const video = await c.video();
      const vb = join(outDir, step.shot + '.video.bin');
      writeFileSync(vb, Buffer.from(video));
      const r = spawnSync(join(bin, 'clementina-render'), [vb]);
      if (r.status !== 0) console.error(r.stderr.toString());
      writeFileSync(join(outDir, step.shot + '.png'), r.stdout);
      const st = await c.state();
      console.log('shot', step.shot, 'pc', st.pc.toString(16));
      await c.run();
    }
  }
} finally {
  await emulator.close();
}
