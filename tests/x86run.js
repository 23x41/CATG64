// Runs a program image (pg.x86_image's JSON) on playground/x86.js and prints the result as JSON.
//   node tests/x86run.js image.json [lockstep N] [dump ADDR N]
// With a list of images ([{...}, ...]) it runs them all and prints a list.
const path = require("path"), fs = require("fs");
const X86 = require(path.join(__dirname, "..", "playground", "x86.js"));
const b64 = s => Uint8Array.from(Buffer.from(s, "base64"));
const i32 = s => { const u = b64(s); return Array.from(new Int32Array(u.buffer, u.byteOffset, u.length / 4)); };
function machineOf(img, opts = {}) {
  return new X86.Machine({
    low: b64(img.low), code: b64(img.code), base: img.base, entry: img.entry, haltAt: img.haltAt, gdt: img.gdt, gdtLimit: img.gdtLimit,
    ops: i32(img.ops), user: b64(img.user), kinds: b64(img.kinds), bases: img.bases ? i32(img.bases) : null,
    input: b64(img.input), timer: img.timer, recover: img.recover, maxOps: img.maxOps, ...opts });
}
function runOne(img, lock, dump) {
  const m = machineOf(img, { lockstep: lock });
  const t0 = Date.now();
  m.run();
  const st = m.state();
  st.ms = Date.now() - t0;
  if (lock) st.lock = m.lock;
  if (dump) {
    const [a, n] = dump, bytes = [];
    for (let i = 0; i < n; i++) bytes.push(m.pr8(a + i).toString(16).padStart(2, "0"));
    st.dump = bytes.join("");
    const rbx = BigInt(st.regs[3]); const stack = [];
    for (let p = 0x180000n - 8n; p >= rbx; p -= 8n) stack.push(m.prd(Number(p), 8).toString(16).padStart(16, "0"));
    st.dstack = stack;
  }
  st.stopBases = m.stopBases.length;
  return st;
}
if (require.main === module) {
  const imgs = JSON.parse(fs.readFileSync(process.argv[2], "utf8"));
  const arg = (k) => { const i = process.argv.indexOf(k); return i > 0 ? process.argv.slice(i + 1, i + 3).map(Number) : null; };
  const lock = arg("lockstep")?.[0] || 0, dump = arg("dump");
  const res = Array.isArray(imgs) ? imgs.map(im => runOne(im, lock, im.dump || dump)) : runOne(imgs, lock, dump);
  process.stdout.write(JSON.stringify(res));
}
module.exports = { machineOf, runOne };
