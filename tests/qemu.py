"""The real OS in QEMU, for what the emulator has no model of: the drivers of real cards.

    with OS(["-device", "ich9-intel-hda", ...], disk=image_bytes) as o:
        o.type("beep 1000 500"); o.wait("catg> ")

With /dev/kvm it runs on the processor, else QEMU interprets it (slower, and enough for these tests).
"""
import os, re, shutil, socket, subprocess, sys, tempfile, time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
ANSI = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]")
KVM = os.access("/dev/kvm", os.R_OK | os.W_OK) and not os.environ.get("NOKVM")
SLOW = 1 if KVM else 6                                  # so much longer things may take


def missing():
    return None if shutil.which("qemu-system-x86_64") else "QEMU is not installed (qemu-system-x86)"


def image(path):
    """the OS as a disk image, built once"""
    subprocess.run([sys.executable, "CATG64.py", "build", "examples/kernel.aa", "-o", path], cwd=ROOT, check=True, stdout=subprocess.DEVNULL)
    return path


class OS:
    def __init__(self, img, options=(), disk=None, mem=512, machine="pc", drives=None):
        """drives: QEMU's options for the disks, instead of two on the IDE cable; what is written to
        those stays, unless they say snapshot=on"""
        self.dir = tempfile.mkdtemp(prefix="catg64-"); self.text = self.raw = ""; self.at = 0
        if disk is not None:
            with open(self.path("d.img"), "wb") as f: f.write(disk)
        keep = ["-snapshot"] if drives is None else []           # (nothing is written to the images)
        if drives is None:
            drives = ["-drive", f"format=raw,file={img},index=0"] + (["-drive", f"format=raw,file={self.path('d.img')},index=1"] if disk is not None else [])
        drives = [x.replace("DISK", self.path("d.img")).replace("IMG", img) for x in drives]
        cpu = ["-enable-kvm", "-cpu", "host"] if KVM else ["-cpu", "max"]
        self.p = subprocess.Popen(["qemu-system-x86_64", "-machine", machine, *cpu, "-m", str(mem), "-display", "none", "-vga", "std", *keep, "-net", "none",
                                   *drives, *[x.replace("DIR", self.dir) for x in options], "-serial", f"unix:{self.path('ser')},server,nowait",
                                   "-monitor", f"unix:{self.path('mon')},server,nowait"], stdin=subprocess.DEVNULL, stderr=subprocess.PIPE)
        self.ser, self.mon = self.connect("ser"), self.connect("mon"); self.ser.settimeout(.05); self.order(None)
    def path(self, n): return os.path.join(self.dir, n)
    def connect(self, n):
        for _ in range(200):
            s = socket.socket(socket.AF_UNIX)
            try: s.connect(self.path(n)); return s
            except OSError: s.close(); time.sleep(.05)
            if self.p.poll() is not None: break
        raise SystemExit("QEMU did not start: " + self.p.stderr.read().decode()[-500:])
    def order(self, c):
        """a command for QEMU's monitor, and its answer"""
        if c: self.mon.sendall(c.encode() + b"\n")
        got = b""
        while not got.endswith(b"(qemu) "):
            b = self.mon.recv(65536)
            if not b: break
            got += b
        return got.decode("latin-1")
    def listen(self, seconds):
        end = time.time() + seconds
        while time.time() < end:
            try: self.raw += self.ser.recv(65536).decode("latin-1").replace("\r", "")
            except TimeoutError: continue
            i = self.raw.rfind("\x1b"); k = len(self.raw) if i < 0 or ANSI.match(self.raw[i:]) else i
            self.text += ANSI.sub("", self.raw[:k]); self.raw = self.raw[k:]
    def wait(self, what, seconds=20):
        """has it said that, since the last thing waited for?"""
        end = time.time() + seconds * SLOW
        while what not in self.text[self.at:]:
            if time.time() > end or self.p.poll() is not None: return False
            self.listen(.05)
        self.at = self.text.index(what, self.at) + len(what); return True
    def type(self, line): self.ser.sendall(line.encode() + b"\r")
    def run(self, line, seconds=20):
        """a command at the shell -> what it printed"""
        a = len(self.text); self.type(line); self.wait("catg> ", seconds); return self.text[a:]
    def sendkeys(self, text):
        """typed on the machine's keyboard, not over the serial line"""
        for c in text: self.order("sendkey " + {" ": "spc", "\n": "ret", "/": "slash", "-": "minus", ".": "dot"}.get(c, "shift-" + c.lower() if c.isupper() else c)); time.sleep(.03)
    def quit(self):
        try: self.mon.sendall(b"quit\n"); self.p.wait(5)
        except (OSError, subprocess.TimeoutExpired): self.p.kill(); self.p.wait()
    def __enter__(self): return self
    def __exit__(self, *_): self.quit(); shutil.rmtree(self.dir, ignore_errors=True)
