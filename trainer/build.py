#!/usr/bin/env python3
"""Build CATG64-Trainer.apk:  python3 trainer/build.py

Needs a JDK, node, and the Android SDK (platforms;android-34 and any
build-tools; found through ANDROID_HOME or ~/Android/Sdk).  No Gradle.

The APK is signed with ~/.android/catg64-trainer.p12, made on the first build
with a random password kept next to it in catg64-trainer.pass.  Keep a copy of
both: Android only installs an update over the app if the same key signed it.
(TRAINER_KEYSTORE names another .p12; its password is in the .pass beside it.)
"""
import os, secrets, shutil, subprocess, sys, zipfile
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "build")
VERSION, CODE = "1.0", 1          # raise both for every release
MIN_SDK, SDK = 26, 34

def run(*cmd, **k):
    r = subprocess.run([str(c) for c in cmd], capture_output=True, text=True, **k)
    if r.returncode: sys.exit(f"build: {os.path.basename(str(cmd[0]))} failed\n{r.stdout}{r.stderr}")
    return r.stdout

def tools():
    sdk = next((p for p in (os.environ.get("ANDROID_HOME"), os.environ.get("ANDROID_SDK_ROOT"), os.path.expanduser("~/Android/Sdk"))
                if p and os.path.isdir(os.path.join(p, "build-tools"))), None)
    if not sdk: sys.exit("build: no Android SDK (set ANDROID_HOME)")
    bt = os.path.join(sdk, "build-tools")
    bt = os.path.join(bt, max(os.listdir(bt), key=lambda v: [int(x) if x.isdigit() else 0 for x in v.replace("-", ".").split(".")]))
    jar = os.path.join(sdk, "platforms", f"android-{SDK}", "android.jar")
    if not os.path.exists(jar): sys.exit(f"build: {jar} is missing: sdkmanager 'platforms;android-{SDK}'")
    return bt, jar

def key():
    ks = os.environ.get("TRAINER_KEYSTORE") or os.path.expanduser("~/.android/catg64-trainer.p12")
    pw = os.path.splitext(ks)[0] + ".pass"
    if not os.path.exists(ks):
        os.makedirs(os.path.dirname(ks), exist_ok=True)
        with os.fdopen(os.open(pw, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w") as f: f.write(secrets.token_urlsafe(24))
        run("keytool", "-genkeypair", "-keystore", ks, "-storetype", "PKCS12", "-storepass:file", pw, "-alias", "trainer", "-keyalg", "RSA",
            "-keysize", "3072", "-validity", "20000", "-dname", "CN=CATG64 Trainer")
        os.chmod(ks, 0o600)
        print(f"made a signing key: {ks} and {pw}\nKEEP A COPY OF BOTH")
    return ks, pw

def main():
    bt, jar = tools()
    print(run(sys.executable, os.path.join(HERE, "data.py")).strip())
    shutil.rmtree(OUT, ignore_errors=True); os.makedirs(os.path.join(OUT, "classes"))
    a = os.path.join(HERE, "android"); o = lambda *p: os.path.join(OUT, *p)
    run(f"{bt}/aapt2", "compile", "--dir", f"{a}/res", "-o", o("res.zip"))
    run(f"{bt}/aapt2", "link", "-o", o("a.apk"), "-I", jar, "--manifest", f"{a}/AndroidManifest.xml", "-A", os.path.join(HERE, "web"),
        "--min-sdk-version", MIN_SDK, "--target-sdk-version", SDK, "--version-code", CODE, "--version-name", VERSION, o("res.zip"))
    src = [os.path.join(d, f) for d, _, fs in os.walk(f"{a}/src") for f in fs if f.endswith(".java")]
    run("javac", "-nowarn", "-Xlint:-options", "-source", "11", "-target", "11", "-classpath", jar, "-d", o("classes"), *src)
    cls = [os.path.join(d, f) for d, _, fs in os.walk(o("classes")) for f in fs]
    run(f"{bt}/d8", "--release", "--lib", jar, "--min-api", MIN_SDK, "--output", OUT, *cls)
    with zipfile.ZipFile(o("a.apk"), "a", zipfile.ZIP_DEFLATED) as z: z.write(o("classes.dex"), "classes.dex")
    run(f"{bt}/zipalign", "-f", "-p", "4", o("a.apk"), o("b.apk"))
    ks, pw = key(); apk = o("CATG64-Trainer.apk")
    run(f"{bt}/apksigner", "sign", "--ks", ks, "--ks-pass", f"file:{pw}", "--ks-key-alias", "trainer", "--out", apk, o("b.apk"))
    run(f"{bt}/apksigner", "verify", "--min-sdk-version", MIN_SDK, apk)
    for f in os.listdir(OUT):
        if f != "CATG64-Trainer.apk": (shutil.rmtree if os.path.isdir(o(f)) else os.remove)(o(f))
    shelf = os.path.join(os.path.dirname(HERE), "APK"); os.makedirs(shelf, exist_ok=True)      # the copy kept in the repository
    apk = shutil.copy(apk, shelf)
    print(f"{apk}  {os.path.getsize(apk) // 1024} KB, version {VERSION}")
if __name__ == "__main__": main()
