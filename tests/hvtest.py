#!/usr/bin/env python3
"""Tests the hypervisor (lib/svm.aa, lib/hv.aa) in QEMU, with real AMD-V.

    python3 tests/hvtest.py             # all of it
    python3 tests/hvtest.py small       # one part

Needs an AMD processor with nested virtualization, /dev/kvm, QEMU and nasm.
HV_GUESTS=guests.img adds PwnSlopSy and InvisOS: a disk packed by PWNY's
os/pack.py with pwnslopsy:128=... and invisos:128=...  It is not changed.
The emulator has no AMD-V, so without them only svm.bin is checked, and the
rest is skipped.
"""
import os, re, shutil, socket, struct, subprocess, sys, tempfile, time
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HV = os.path.join(ROOT, "tests", "hv")
sys.path.insert(0, ROOT)
import CATG64 as C  # noqa: E402

ok = True


def check(cond, what):
    global ok
    print(("  ok    " if cond else "  FAIL  ") + what, flush=True)
    ok = ok and bool(cond)


def nasm(source, out, *options):
    subprocess.run(["nasm", "-f", "bin", *options, source, "-o", out], check=True)


def why_not():
    """what is missing to run the guests, or None"""
    try:
        cpu = open("/proc/cpuinfo").read()
    except OSError:
        return "not Linux"
    if " svm " not in cpu:
        return "the processor has no AMD-V"
    if not os.access("/dev/kvm", os.R_OK | os.W_OK):
        return "/dev/kvm can't be used"
    try:
        if open("/sys/module/kvm_amd/parameters/nested").read().strip() not in ("1", "Y"):
            return "nested virtualization is off"
    except OSError:
        return "kvm_amd is not loaded"
    if not shutil.which("qemu-system-x86_64"):
        return "QEMU is not installed"
    return None


# ---------------------------------------------------------------------
# svm.bin
# ---------------------------------------------------------------------
def test_blob(tmp):
    print("the machine code of lib/svm.asm")
    nasm(os.path.join(ROOT, "lib", "svm.asm"), os.path.join(tmp, "svm.bin"))
    fresh = open(os.path.join(tmp, "svm.bin"), "rb").read()
    check(fresh == open(os.path.join(ROOT, "lib", "svm.bin"), "rb").read(), "lib/svm.bin is what nasm makes of lib/svm.asm")
    # the blob is data in the genome: a program with it has to survive being DNA
    source = os.path.join(tmp, "round.aa")
    with open(source, "w") as f:
        f.write('__SVM_START C H\n.include "svm.aa"\n')
    tool = [sys.executable, os.path.join(ROOT, "CATG64.py")]
    for args in (["build", source, "-o", os.path.join(tmp, "a.img")],
                 ["compile", source, "-o", os.path.join(tmp, "round.fa")],
                 ["build", os.path.join(tmp, "round.fa"), "-o", os.path.join(tmp, "b.img")]):
        subprocess.run(tool + args, check=True, stdout=subprocess.DEVNULL)
    images = [open(os.path.join(tmp, n), "rb").read() for n in ("a.img", "b.img")]
    check(images[0] == images[1] and fresh in images[1], "it goes through DNA unchanged")


# ---------------------------------------------------------------------
# the three small guests
# ---------------------------------------------------------------------
def run_small(tmp, name):
    """builds tests/hv/small.aa with that guest, and gives back what it printed"""
    d = os.path.join(tmp, name)
    os.mkdir(d)
    nasm(os.path.join(HV, name + ".asm"), os.path.join(d, "guest.bin"))
    return run_program(d, "small.aa")


def run_program(d, name, memory=512):
    """builds tests/hv/NAME in the folder d, and gives back what it printed"""
    shutil.copy(os.path.join(HV, name), d)
    image = os.path.join(d, "small.img")
    subprocess.run([sys.executable, os.path.join(ROOT, "CATG64.py"), "build", os.path.join(d, name), "-o", image],
                   check=True, stdout=subprocess.DEVNULL)
    log = os.path.join(d, "serial.txt")
    pc = subprocess.Popen(["qemu-system-x86_64", "-enable-kvm", "-cpu", "host", "-m", str(memory), "-display", "none",
                           "-drive", f"format=raw,file={image}", "-serial", "file:" + log, "-monitor", "none"])
    try:
        for _ in range(100):
            try:
                pc.wait(0.1)
            except subprocess.TimeoutExpired:
                pass
            text = open(log, errors="replace").read().replace("\r", "") if os.path.exists(log) else ""
            if "stop number" in text and text.endswith("\n") or "broken" in text or "no AMD-V" in text:
                break
    finally:
        pc.kill()
        pc.wait()
    return text


def test_small(tmp):
    print("three small guests")
    with ThreadPoolExecutor() as pool:
        hlt, serial, locked = pool.map(lambda n: run_small(tmp, n), ("hlt", "serial", "locked"))
    check("exit 120, stop number 1, rbx 64\n" in hlt, "hlt: stops at once, and its registers come out")
    check("guest: I have a PC of my own\n" in serial and "exit 120" in serial, "serial: prints through COM1")
    check("guest: now I will break out\n" in locked, "locked: can use its memory to the last byte")
    check("exit 1024, outside its memory: 402718720" in locked and "free" not in locked, "locked: can't reach its host")
    if not ok:
        print(hlt, serial, locked, sep="\n---\n")


# ---------------------------------------------------------------------
# memory for the guests
# ---------------------------------------------------------------------
def test_memory(tmp):
    print("memory for the guests")
    # no other part of the kernel may use an address up there
    high = []
    for name in sorted(os.listdir(os.path.join(ROOT, "lib"))):
        if name.endswith(".aa") and name != "svm.aa" and not name.startswith("hv"):
            for const, value in re.findall(r"^\.const\s+(\w+)\s+0x([0-9A-Fa-f]+)", open(os.path.join(ROOT, "lib", name)).read(), re.M):
                # colours, masks and magic numbers are not addresses: those are round, and below 4 GB
                if 0x18000000 <= int(value, 16) < 1 << 32 and int(value, 16) % 0x10000 == 0:
                    high.append((name, const))
    known = {("sound.aa", "SND_HALF")}        # a loudness
    check(set(high) <= known, f"nothing else in lib/ uses memory above 0x18000000 {sorted(set(high) - known) or ''}")

    def run(memory):
        d = os.path.join(tmp, f"mem{memory}")
        os.mkdir(d)
        out = run_program(d, "mem.aa", memory)
        return out, {k: int(v) for k, v in re.findall(r"^([a-z ]+) (-?\d+)$", out, re.M)}

    with ThreadPoolExecutor() as pool:
        (text, one), (_, small), (_, big) = pool.map(run, (1024, 384, 4096))
    mb2 = 2 << 20
    check((1024 << 20) // mb2 - 193 - 2 <= one.get("free", 0) <= (1024 << 20) // mb2 - 193, "1 GB: all of it above 0x18200000")
    check(one.get("a") == 193 * mb2 and one.get("b") == 209 * mb2, "pages come in a row")
    check(one.get("c") == 217 * mb2 and one.get("d") == 193 * mb2, "what was given back is used again, if it fits")
    check(one.get("left") == one.get("free", 0) - 41 and one.get("too much") == 0 and one.get("none") == 0, "no more than there is")
    check(one.get("holds") == 1 and one.get("low") == 0 and one.get("depth") == 0, "it is memory, and the stack is even")
    check(small.get("free") == 0 and small.get("a") == 0, "384 MB: none")
    check(big.get("free", 0) > 1000 and big.get("holds") == 1, "4 GB: over 2 GB, below the devices")
    if not ok:
        print(text)


# ---------------------------------------------------------------------
# the kernel as a host (lib/hv.aa)
# ---------------------------------------------------------------------
def pack(out, guests):
    """a disk with the disks of virtual PCs on it, in the format of PWNY's os/pack.py"""
    entries, at, parts = [], 2048, []
    for name, memory, disks in guests:
        for unit, path in enumerate(disks):
            sectors = -(-os.path.getsize(path) // 512)
            entries.append(struct.pack("<16sIIII", name.encode(), unit, memory, at, sectors))
            parts.append((path, at))
            at += -(-sectors // 2048) * 2048
    with open(out, "wb") as f:
        f.write(b"PWNYDISK" + struct.pack("<Q", len(entries)) + b"".join(entries))
        for path, start in parts:
            f.seek(start * 512)
            f.write(open(path, "rb").read())
        f.truncate(at * 512)


class PC:
    """QEMU with the kernel and a disk of guests; writes to the disks are forgotten"""

    def __init__(self, tmp, name, kernel, guests, memory=1024):
        self.dir = os.path.join(tmp, name)
        os.mkdir(self.dir)
        ser, mon = (os.path.join(self.dir, n) for n in ("serial", "monitor"))
        self.process = subprocess.Popen(
            ["qemu-system-x86_64", "-enable-kvm", "-cpu", "host", "-m", str(memory), "-display", "none", "-snapshot",
             "-drive", f"format=raw,file={kernel},index=0", "-drive", f"format=raw,file={guests},index=2",
             "-serial", f"unix:{ser},server,nowait", "-monitor", f"unix:{mon},server,nowait"], stdin=subprocess.DEVNULL)
        self.serial, self.monitor = self.connect(ser), self.connect(mon)
        self.serial.settimeout(0.05)
        self.text, self.seen = "", 0
        self.order(None)

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.process.kill()
        self.process.wait()

    def connect(self, path):
        for _ in range(200):
            s = socket.socket(socket.AF_UNIX)
            try:
                s.connect(path)
                return s
            except OSError:
                s.close()
                time.sleep(0.05)
        raise RuntimeError("QEMU did not start")

    def order(self, command):
        if command:
            self.monitor.sendall(command.encode() + b"\n")
        got = b""
        while not got.endswith(b"(qemu) "):
            got += self.monitor.recv(65536)

    def listen(self, seconds):
        end = time.time() + seconds
        while time.time() < end:
            try:
                self.text += re.sub(r"\x1b\[[0-9;?]*[A-Za-z]", "", self.serial.recv(65536).decode("latin-1")).replace("\r", "")
            except TimeoutError:
                pass

    def wait(self, text, seconds=20):
        """waits for text that has not been waited for; gives back whether it came"""
        end = time.time() + seconds
        while text not in self.text[self.seen:]:
            if time.time() > end:
                print(f"    waited for {text!r}, had: {self.text[self.seen:][-600:]!r}")
                return False
            self.listen(0.05)
        self.seen = self.text.index(text, self.seen) + len(text)
        return True

    def type(self, line):
        self.serial.sendall(line.encode() + b"\r")

    def keys(self, *keys):
        for key in keys:
            self.order(f"sendkey {key} 30")
            self.listen(0.08)

    def picture(self):
        """(width, height, pixels)"""
        path = os.path.join(self.dir, "picture.ppm")
        self.order(f"screendump {path}")
        data = open(path, "rb").read()
        _, size, _, pixels = data.split(b"\n", 3)
        return (*map(int, size.split()), pixels)


def build_guests(tmp):
    kernel = os.path.join(tmp, "os.img")
    subprocess.run([sys.executable, os.path.join(ROOT, "CATG64.py"), "build", os.path.join(ROOT, "examples", "kernel.aa"),
                    "-o", kernel], check=True, stdout=subprocess.DEVNULL)
    guests = []
    for name in ("devices", "busy", "rude", "draw"):
        image = os.path.join(tmp, name + ".img")
        nasm(os.path.join(HV, name + ".asm"), image)
        os.truncate(image, 1 << 20)
        guests.append((name, 64, [image]))
    for name, options in (("net1", ()), ("net2", ()), ("getter", ("-DGETTER",)), ("giver", ("-DGIVER",))):
        image = os.path.join(tmp, name + ".img")
        nasm(os.path.join(HV, "net.asm"), image, *options)
        os.truncate(image, 1 << 20)
        guests.append((name, 64, [image]))
    disk = os.path.join(tmp, "guests.img")
    pack(disk, guests)
    return kernel, disk


def in_pc(tmp, name, kernel, disk, work):
    with PC(tmp, name, kernel, disk) as pc:
        check(pc.wait("help"), f"{name}: the kernel starts")
        work(pc)


def devices_work(pc):
    pc.type("vm start devices")
    pc.wait("] ready")
    for what in ("chs", "lba", "end", "map", "ide", "timer", "clock", "msr", "cpuid", "vmsave", "text"):
        check(f"[devices] ok {what}\n" in pc.text, f"devices: {what}")
    pc.keys("alt-f2")
    pc.listen(0.3)
    pc.keys("a", "d")
    check(pc.wait("] key A") and pc.wait("] key C"), "devices: keys go to the guest on the screen")
    width, height, pixels = pc.picture()
    letters = [any(pixels[640 * 3 * y + 24 * x:640 * 3 * y + 24 * x + 24] != bytes(24) for y in range(16)) for x in range(3)]
    check((width, height) == (640, 400) and letters == [True, True, False],      # a Q, and the cursor
          "devices: its text screen is shown")
    pc.serial.sendall(b"\x1d")               # Ctrl+]
    pc.listen(0.3)
    pc.type("vm stop devices")
    check(pc.wait("stopped"), "devices: Ctrl+] leads back, and it can be stopped")
    pc.type("vm")
    check(pc.wait("devices: 64 MB, off"), "devices: then it is off")


def crowd_work(pc):
    pc.type("vm")
    free = pc.wait("for more: ") and (pc.listen(0.2) or pc.text[pc.seen:].split(" ")[0])
    pc.type("vm start busy")
    check(pc.wait("[busy] busy"), "busy: a guest that never rests runs")
    pc.type("vm start rude")
    check(pc.wait("[rude] left its memory, reaching for 0x18010000"), "rude: reaching for the host ends it")
    start = time.time()
    pc.type("uptime")
    check(pc.wait(" ticks at 100 Hz") and time.time() - start < 1, "busy: the shell still answers at once")
    ticks = [int(n) for n in re.findall(r"\((\d+) ticks", pc.text)]
    pc.listen(2)
    now = time.time()
    pc.type("uptime")
    pc.wait(" ticks at 100 Hz")
    ticks.append(int(re.findall(r"\((\d+) ticks", pc.text)[-1]))
    rate = (ticks[-1] - ticks[-2]) / (now - start)
    check(85 < rate < 115, f"the kernel's clock still counts 100 a second ({rate:.0f})")
    pc.type("vm start draw")
    check(pc.wait("only room for two"), "a third has to wait")
    pc.type("vm stop rude")
    pc.wait("stopped")
    pc.type("vm start draw")
    check(pc.wait("draw is on: Alt+F3"), "a place is free again")
    pc.listen(0.5)
    before = pc.picture()
    pc.keys("alt-f3")
    pc.listen(0.5)
    check(pc.picture() == (640, 480, b"\xff\x80\x00" * (640 * 480)), "draw: what it drew unseen is on the screen")
    pc.keys("alt-f1")
    pc.listen(0.5)
    after = pc.picture()
    check(after[:2] == before[:2] and after[2] == before[2], "the kernel's own picture comes back")
    pc.keys("alt-f3", "a")
    check(pc.wait("[draw] turned itself off"), "draw: turns its PC off")
    pc.keys("alt-f1")
    pc.listen(0.3)
    for name in ("draw", "busy"):
        pc.type("vm stop " + name)
        pc.wait("stopped")
    pc.type("vm")
    check(bool(free) and pc.wait(f"for more: {free} MB"), "all of their memory comes back")
    # the desktop gives them turns too
    pc.type("gui")
    pc.wait("gui: ")
    pc.keys("esc")
    check(pc.wait("left the desktop"), "the desktop still works")


def network_work(pc):
    pc.type("vm start net1")
    check(pc.wait("[net1] ok card"), "network: a guest finds its card")
    check(pc.wait("[net1] ok nonsense"), "network: rings and frames outside its memory do no harm")
    check(pc.wait("[net1] ok network"), "network: the real network answers it")
    pc.type("vm start net2")
    check(pc.wait("[net2] ok network"), "network: a second guest too")
    check(pc.wait("[net1] ok neighbour") and pc.wait("[net2] ok neighbour"), "network: they reach each other")
    pc.type("net")
    check(pc.wait("(DHCP)"), "network: the kernel gets its own address meanwhile")
    pc.type("ping 10.0.2.2 2")
    check(pc.wait("2 received"), "network: and an answer")
    pc.seen = len(pc.text)
    check(pc.wait("[net1] ok neighbour") and pc.wait("[net2] ok neighbour"), "network: the guests still have theirs")
    check("BAD" not in pc.text, "network: nobody gets a frame that is not for them")


def frames_work(pc):
    pc.type("vm start getter")
    pc.wait("[getter] ok nonsense")
    pc.type("vm start giver")
    check(pc.wait("[getter] ok short frame"), "frames: a short one is filled up with zeros, and so is the checksum")
    check(pc.wait("[getter] ok small buffers"), "frames: one that is too long for the buffers doesn't come, and nothing behind them changes")
    check(pc.wait("[getter] ok queue"), "frames: 200 for a ring of 8 wait, and come in order")
    check("[giver] ok sent" in pc.text and "BAD" not in pc.text, "frames: all were sent")


def test_guests(tmp):
    print("guests of the kernel")
    kernel, disk = build_guests(tmp)
    with ThreadPoolExecutor() as pool:
        list(pool.map(lambda a: in_pc(tmp, a[0], kernel, disk, a[1]), (("devices", devices_work), ("crowd", crowd_work),
                                                                                 ("network", network_work), ("frames", frames_work))))


# ---------------------------------------------------------------------
# whole operating systems
# ---------------------------------------------------------------------
def test_systems(tmp):
    print("PwnSlopSy and InvisOS")
    packed = os.environ.get("HV_GUESTS")
    if not packed:
        print("  skipped  HV_GUESTS=FILE should name a disk packed with pwnslopsy and invisos")
        return
    kernel = os.path.join(tmp, "systems.img")
    subprocess.run([sys.executable, os.path.join(ROOT, "CATG64.py"), "build", os.path.join(ROOT, "examples", "kernel.aa"),
                    "-o", kernel], check=True, stdout=subprocess.DEVNULL)

    def pwnslopsy(pc, key="alt-f2"):
        check(pc.wait("[pwnslopsy] Type `help`"), "PwnSlopSy reaches its shell")
        pc.keys(key)
        pc.listen(0.3)
        pc.keys("t", "i", "m", "e", "ret")
        check(pc.wait("seconds since the start"), "PwnSlopSy: its shell answers")

    def invisos(pc, key="alt-f2"):
        check(pc.wait("is the root file system"), "InvisOS finds its disk")
        pc.keys(key)
        for _ in range(40):
            pc.listen(0.5)
            width, height, pixels = pc.picture()
            # the frame of the login, brighter than the clouds behind it
            if (width, height) == (1600, 900) and max(pixels[1600 * 3 * y + 2400] for y in range(365, 385)) > 100 \
                    and max(pixels[1600 * 3 * y + 2401] for y in range(365, 385)) > 150:
                break
        else:
            width = 0
        check(width == 1600, "InvisOS reaches its graphical login")

    def one(name, *work):
        with PC(tmp, "systems-" + name, kernel, packed, 2048) as pc:
            check(pc.wait("help"), f"{name}: the kernel starts")
            work[0](pc)

    def alone(system, work):
        def go(pc):
            pc.type("vm start " + system)
            work(pc)
        return go

    def both(pc):
        pc.type("vm start pwnslopsy")
        pc.wait("Alt+F1 comes back")
        pc.type("vm start invisos")
        invisos(pc, "alt-f3")
        pc.seen = 0
        pwnslopsy(pc)
        pc.keys("alt-f1")
        pc.listen(0.3)
        pc.type("vm")
        check(pc.wait("pwnslopsy: 128 MB, running") and pc.wait("invisos: 128 MB, running"), "both run at once")

    with ThreadPoolExecutor() as pool:
        jobs = [pool.submit(one, "pwnslopsy", alone("pwnslopsy", pwnslopsy)), pool.submit(one, "invisos", alone("invisos", invisos)),
                pool.submit(one, "both", both)]
        for job in jobs:
            job.result()


PARTS = {"blob": test_blob, "small": test_small, "memory": test_memory, "guests": test_guests, "systems": test_systems}


def main():
    wanted = sys.argv[1:] or list(PARTS)
    missing = why_not()
    with tempfile.TemporaryDirectory() as tmp:
        for part in wanted:
            if part != "blob" and missing:
                print(f"  skipped  {part}: {missing}")
                continue
            PARTS[part](tmp)
    print("all ok" if ok else "FAILED")
    sys.exit(not ok)


if __name__ == "__main__":
    main()
