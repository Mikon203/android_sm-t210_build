#!/usr/bin/env python3
"""Tune the xcover3velte kernel defconfig (3.10.9 Samsung kernel).
Only touches options whose Kconfig symbol really exists in this tree."""
import os, re, sys, glob

work, los = os.environ["WORK"], os.environ["LOS"]
kdir = los + "/kernel/samsung/xcover3velte"
cdir = kdir + "/arch/arm/configs"

cands = [os.path.basename(p) for p in sorted(glob.glob(cdir + "/*xcover3v*defconfig"))]
cands = [c for c in cands if "twrp" not in c] or cands
if not cands:
    sys.exit("no xcover3velte defconfig in " + cdir)
cfg = "xcover3velte_eur_open_defconfig" if "xcover3velte_eur_open_defconfig" in cands else cands[0]
print("defconfig:", cfg)
open(work + "/kernel_defconfig", "w").write(cfg)
path = cdir + "/" + cfg

symbols = set()
for root, dirs, files in os.walk(kdir):
    dirs[:] = [d for d in dirs if d != ".git"]
    for f in files:
        if f.startswith("Kconfig"):
            t = open(os.path.join(root, f), errors="ignore").read()
            symbols.update(re.findall(r"^\s*(?:menu)?config\s+([A-Za-z0-9_]+)", t, re.M))
print(len(symbols), "kconfig symbols indexed")

# always start from the pristine defconfig so re-runs are idempotent
orig = path + ".orig"
if os.path.exists(orig):
    lines = open(orig, errors="ignore").read().splitlines()
else:
    lines = open(path, errors="ignore").read().splitlines()
    open(orig, "w").write("\n".join(lines) + "\n")

def unset(sym):
    global lines
    lines = [l for l in lines if not re.match(r"^(# )?CONFIG_%s(=| is not set)" % re.escape(sym), l)]

def setv(sym, val, force=False):
    if not force and sym not in symbols:
        print("  skip (symbol absent):", sym)
        return False
    unset(sym)
    lines.append("# CONFIG_%s is not set" % sym if val == "n" else "CONFIG_%s=%s" % (sym, val))
    print("  CONFIG_%s=%s" % (sym, val))
    return True

# ZRAM (staging zram in 3.10) + compression
for s in ("SWAP", "ZSMALLOC", "ZRAM", "LZO_COMPRESS", "LZO_DECOMPRESS", "CRYPTO_LZO", "KSM"):
    setv(s, "y")
if "ZRAM_LZ4_COMPRESS" in symbols:
    for s in ("LZ4_COMPRESS", "LZ4_DECOMPRESS", "CRYPTO_LZ4", "ZRAM_LZ4_COMPRESS"):
        setv(s, "y")
else:
    print("  NOTE: this 3.10.9 kernel has no LZ4 backend for ZRAM -> LZO is used")

# SELinux: keep it ENABLED in the kernel, permissive is chosen on the cmdline
# (androidboot.selinux=permissive). Never set SELINUX_BOOTPARAM_VALUE=0: that would *disable* SELinux.
setv("SECURITY_SELINUX_DEVELOP", "y")
if "SECURITY_SELINUX_NEVER_ENFORCE" in symbols:
    setv("SECURITY_SELINUX_NEVER_ENFORCE", "y")
for s in ("SECURITY_SELINUX_ALWAYS_ENFORCE",):
    if s in symbols:
        unset(s); lines.append("# CONFIG_%s is not set" % s)

# I/O scheduler
if "IOSCHED_BFQ" in symbols:
    setv("IOSCHED_BFQ", "y"); setv("CGROUP_BFQIO", "y"); setv("DEFAULT_BFQ", "y")
    for s in ("DEFAULT_CFQ", "DEFAULT_DEADLINE", "DEFAULT_NOOP"):
        unset(s)
    setv("DEFAULT_IOSCHED", '"bfq"', force=True)
else:
    print("  NOTE: BFQ is not in this kernel -> deadline default")
    setv("IOSCHED_DEADLINE", "y")
    for s in ("DEFAULT_CFQ", "DEFAULT_NOOP", "DEFAULT_BFQ"):
        unset(s)
    setv("DEFAULT_DEADLINE", "y")
    setv("DEFAULT_IOSCHED", '"deadline"', force=True)

# Knox / TIMA / RKP bloat
bad = re.compile(r"^CONFIG_((.*_)?(TIMA|RKP|KNOX|DEFEX|PROCA)(_.*)?|FIVE(_.*)?|SEC_RESTRICT_.*)=")
kill = [re.match(r"^CONFIG_([A-Za-z0-9_]+)=", l).group(1) for l in lines if bad.match(l)]
for s in kill:
    unset(s); lines.append("# CONFIG_%s is not set" % s)
print("  disabled Knox/TIMA-type options:", kill)

seen, out = set(), []
for l in reversed(lines):
    m = re.match(r"^(?:# )?CONFIG_([A-Za-z0-9_]+)(?:=| is not set)", l)
    if m:
        if m.group(1) in seen:
            continue
        seen.add(m.group(1))
    out.append(l)
open(path, "w").write("\n".join(reversed(out)) + "\n")
print("wrote", path)
