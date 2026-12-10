// A test player for BULWARK. Boots the card in the headless emulator and
// plays frame by frame (a breakpoint on fw_after stops every frame): it reads
// the tanks from memory, lines up with the nearest enemy and fires.
//   node tools/bot.mjs [--frames N] [--stage N] [--shots dir] [--every N] [--measure]
// Prints a line per event and a summary (with --measure: CPU cycles per frame).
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
const MAXF = Number(arg('--frames', 6000)), STAGE = Number(arg('--stage', 1));
const SHOTS = arg('--shots', null), EVERY = Number(arg('--every', 0));
const MEASURE = process.argv.includes('--measure');
if (SHOTS) mkdirSync(SHOTS, {recursive: true});
const L = {};
for (const line of readFileSync('build/bulwark.lbl', 'utf8').split('\n')) {
  const m = line.match(/^al ([0-9A-F]+) \.(\w+)$/); if (m) L[m[2]] = parseInt(m[1], 16);
}
const K = {UP: 0x52, DOWN: 0x51, LEFT: 0x50, RIGHT: 0x4F, Z: 0x1D, ENTER: 0x28};
const e = await startEmulatorProcess({executable: join(bin, 'clementina-automation'), sdRoot: resolve('build/sd')});
const c = e.client;
const held = new Set();
async function hold(keys) {
  for (const k of [...held]) if (!keys.includes(k)) { await c.setHidUsage(7, K[k], false); held.delete(k); }
  for (const k of keys) if (!held.has(k)) { await c.setHidUsage(7, K[k], true); held.add(k); }
}
const lo = L.k_state, hi = L.spr_prev + 1;
async function snap() {
  const m = await c.readMemory(lo, hi - lo);
  const v = (n, i = 0) => m[L[n] - lo + i];
  const t = [];
  for (let i = 0; i < 6; i++) t.push({state: v('k_state', i), x: v('k_x', i), y: v('k_y', i), dir: v('k_dir', i), kind: v('k_kind', i)});
  return {t, mode: (await c.readMemory(0x280, 3))[2], level: v('level'), lives: v('lives'), killed: v('en_killed'),
    next: v('en_next'), base: v('base_dead'), result: v('result'), plevel: v('p_level'), it: v('it_on') ? {x: v('it_x'), y: v('it_y'), kind: v('it_kind')} : null,
    score: [v('score', 2), v('score', 1), v('score')].map(b => b.toString(16).padStart(2, '0')).join('')};
}
async function shot(name) {
  const vb = join(SHOTS, name + '.video.bin');
  writeFileSync(vb, Buffer.from(await c.video()));
  writeFileSync(join(SHOTS, name + '.png'), spawnSync(join(bin, 'clementina-render'), [vb]).stdout);
}
let lastPl = 0, frame = 0, lastMode = -1, stuck = 0, lastPos = '', wander = 0, wdir = 'UP', deaths = 0, lastLives = -1;
let workSum = 0, workN = 0, workMax = 0, tops = [], lastAfter = null, shotN = 0;
try {
  await c.launchBoot();
  await c.addBreakpoint(L.fw_after);
  if (MEASURE) await c.addBreakpoint(L.frame_wait);
  let started = false;
  while (frame < MAXF) {
    if (!started) { await c.run(); started = true; } else await c.resume();
    let st; do { st = await c.state(); } while (st.running);
    if (MEASURE && st.pc === L.frame_wait) {
      const mode = (await c.readMemory(0x280, 3))[2];
      if (lastAfter !== null && mode === 2 && Number(st.cycles) - lastAfter < 200000) {
        const w = Number(st.cycles) - lastAfter; workSum += w; workN++; workMax = Math.max(workMax, w);
        tops.push(w); tops.sort((a, b) => b - a); tops.length = Math.min(tops.length, 6);
      }
      await c.resume(); do { st = await c.state(); } while (st.running);
    }
    if (MEASURE) lastAfter = Number(st.cycles);
    frame++;
    const s = await snap();
    if (s.mode !== lastMode) {
      console.log(`f${frame} mode ${s.mode} stage ${s.level + 1} lives ${s.lives} killed ${s.killed} score ${s.score} result ${s.result} base ${s.base}`);
      lastMode = s.mode;
      if (SHOTS) await shot(`m${String(shotN++).padStart(3, '0')}_mode${s.mode}_s${s.level + 1}`);
    }
    if (s.plevel !== lastPl) { console.log(`f${frame} player level ${s.plevel} lives ${s.lives} score ${s.score}`); lastPl = s.plevel; }
    if (s.lives !== lastLives) { if (lastLives >= 0 && s.lives < lastLives) deaths++; lastLives = s.lives; }
    if (SHOTS && EVERY && frame % EVERY === 0) await shot(`f${String(frame).padStart(6, '0')}`);
    // menus
    if (s.mode === 1) { await hold(frame % 40 < 2 ? ['ENTER'] : []); continue; }
    if (s.mode === 6) {
      const want = STAGE - 1;
      const sel = (await c.readMemory(L.sel_level, 1))[0];
      if (sel !== want) await hold(frame % 4 < 2 ? ['RIGHT'] : []); else await hold(frame % 40 < 2 ? ['ENTER'] : []);
      continue;
    }
    if (s.mode === 4 || s.mode === 5) { await hold(frame % 60 < 2 ? ['ENTER'] : []); continue; }
    if (s.mode !== 2) { await hold([]); continue; }
    const p = s.t[0];
    if (p.state !== 2) { await hold([]); continue; }
    const en = s.t.slice(1).filter(t => t.state === 2);
    const keys = [];
    // never shoot toward the Beacon
    const facing = keysDir => keysDir;
    const safe = k => !((k === 'RIGHT' && p.y >= 148 && p.x < 96) || (k === 'LEFT' && p.y >= 148 && p.x > 96) ||
                        (k === 'DOWN' && p.x > 64 && p.x < 128));
    const fire = frame % 2 === 0;
    const pos = p.x + ',' + p.y;
    stuck = pos === lastPos ? stuck + 1 : 0; lastPos = pos;
    if (stuck > 40 && wander === 0) { wander = 30; wdir = ['UP', 'LEFT', 'RIGHT', 'DOWN'][(frame >> 3) & 3]; }
    if (p.y >= 150 && p.x < 112 && p.x > 48) { keys.push('UP'); if (fire) keys.push('Z'); await hold(keys); continue; }
    if (wander > 0) { wander--; keys.push(wdir); if (fire && safe(wdir)) keys.push('Z'); await hold(keys); continue; }
    if (s.it && Math.abs(s.it.x - p.x) + Math.abs(s.it.y - p.y) < 90) {
      const dx = s.it.x - p.x, dy = s.it.y - p.y;
      keys.push(Math.abs(dx) > 3 ? (dx < 0 ? 'LEFT' : 'RIGHT') : (dy < 0 ? 'UP' : 'DOWN'));
      if (fire && safe(keys[0])) keys.push('Z');
    } else if (en.length) {
      en.sort((a, b) => (Math.abs(a.x - p.x) + Math.abs(a.y - p.y)) - (Math.abs(b.x - p.x) + Math.abs(b.y - p.y)));
      const t = en[0], dx = t.x - p.x, dy = t.y - p.y;
      if (Math.abs(dx) < 6) keys.push(dy < 0 ? 'UP' : 'DOWN');
      else if (Math.abs(dy) < 6) keys.push(dx < 0 ? 'LEFT' : 'RIGHT');
      else if (Math.abs(dx) < Math.abs(dy)) keys.push(dx < 0 ? 'LEFT' : 'RIGHT');
      else keys.push(dy < 0 ? 'UP' : 'DOWN');
      if (fire && safe(keys[0])) keys.push('Z');
    } else if (p.y > 120) keys.push('UP');
    await hold(keys);
  }
} finally {
  console.log(`frames ${frame} deaths ${deaths}`);
  if (MEASURE) console.log(`play frames ${workN} avg cycles ${Math.round(workSum / workN)} max ${workMax}; top ${tops.join(' ')} (60 Hz at 1.2 MHz: 20000)`);
  await e.close();
}
