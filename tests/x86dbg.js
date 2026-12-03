// The x86 machine under the debugger, driven over stdin/stdout for tests/x86debugtest.py.
//   node tests/x86dbg.js image.json
// then one JSON command per line:  {"kind": "to", "g": 1234, "bps": true} | {"kind": "si", "over": false}
//   | {"setBps": [...]} | {"new": true}       -> one line of JSON: the machine's dbgState
const path = require("path"), fs = require("fs"), readline = require("readline");
const X86 = require(path.join(__dirname, "..", "playground", "x86.js"));
const { machineOf } = require("./x86run.js");
const img = JSON.parse(fs.readFileSync(process.argv[2], "utf8"));
let m, bps = [];
const fresh = () => { m = machineOf(img); m.debugOn(2000, img.syms || []); m.setBps(bps); };
fresh();
const rl = readline.createInterface({ input: process.stdin });
rl.on("line", line => {
  if (!line.trim()) return;
  const q = JSON.parse(line);
  let res;
  try {
    if (q.new) fresh();
    if (q.setBps) { bps = q.setBps; m.setBps(bps); }
    let result = null;
    if (q.kind) { m.command(q); while (!m.more()); result = m.cmd.result; }
    const st = m.dbgState(q.hist ?? 40);
    st.result = result;
    res = st;
  } catch (e) { res = { error: String(e && e.stack || e) }; }
  process.stdout.write(JSON.stringify(res) + "\n");
});
