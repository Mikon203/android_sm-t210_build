#!/usr/bin/env python3
"""Synthesize device/samsung/xcover3velte for LineageOS 14.1 from
 (a) the TeamWin TWRP tree (partition layout, boot image params, dtb) and
 (b) the real stock SM-G389F firmware (ramdisk rc/fstab, keylayouts, blob list)."""
import fnmatch, glob, gzip, os, re, shutil, struct, subprocess, sys

WORK, LOS = os.environ["WORK"], os.environ["LOS"]
STOCK = WORK + "/stock"
TWRP = WORK + "/ref/twrp_device"
DEV = LOS + "/device/samsung/xcover3velte"
HERE = os.path.dirname(os.path.abspath(__file__))
DEFCONFIG = open(WORK + "/kernel_defconfig").read().strip()

# cm-14.1 branch renamed products to lineage_* (breakfast falls back to cm_*)
env = open(LOS + "/vendor/cm/build/envsetup.sh", errors="ignore").read()
PFX = "lineage" if "lineage_$target" in env else "cm"
print("product prefix:", PFX)

shutil.rmtree(DEV, ignore_errors=True)
for d in ("rootdir", "keylayout", "overlay"):
    os.makedirs(DEV + "/" + d)

def w(rel, txt, mode=None):
    p = DEV + "/" + rel
    os.makedirs(os.path.dirname(p), exist_ok=True)
    open(p, "w").write(txt)
    if mode:
        os.chmod(p, mode)

def tmpl(s, **kw):
    for k, v in kw.items():
        s = s.replace("@@%s@@" % k, v)
    return s

# ---------------------------------------------------------------- stock boot.img
def parse_boot(path):
    d = open(path, "rb").read()
    if d[:8] != b"ANDROID!":
        return None
    ks, ka, rs, ra, ss, sa, ta, ps, dts = struct.unpack("<9I", d[8:44])
    cmd = d[64:576].split(b"\0")[0].decode(errors="ignore")
    cmd += " " + d[608:1632].split(b"\0")[0].decode(errors="ignore")
    ro = ps + (ks + ps - 1) // ps * ps
    return dict(cmd=cmd.strip(), ramdisk=d[ro:ro + rs])

boot = parse_boot(STOCK + "/boot.img")
rd = STOCK + "/ramdisk"
shutil.rmtree(rd, ignore_errors=True)
os.makedirs(rd)
if boot and boot["ramdisk"]:
    raw = None
    for dec in (lambda b: gzip.decompress(b),
                lambda b: subprocess.run(["lz4", "-dc"], input=b, capture_output=True, check=True).stdout,
                lambda b: subprocess.run(["xz", "-dc"], input=b, capture_output=True, check=True).stdout):
        try:
            raw = dec(boot["ramdisk"]); break
        except Exception:
            pass
    if raw:
        subprocess.run(["cpio", "-idm", "--no-absolute-filenames"], input=raw, cwd=rd,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
print("stock ramdisk files:", len(os.listdir(rd)))
# hardware name = suffix of the device fstab in the stock ramdisk (universal3475 on this device)
hw = [f.split(".", 1)[1] for f in os.listdir(rd)
      if f.startswith("fstab.") and f.split(".", 1)[1] not in ("goldfish", "ranchu")]
if not hw:
    sys.exit("no fstab.<hardware> in the stock ramdisk; boot.img unpack failed?")
HW = hw[0]
print("ro.hardware =", HW)
cmdline = boot["cmd"] if boot else ""
if "androidboot.hardware" not in cmdline:
    cmdline += " androidboot.hardware=" + HW
cmdline = cmdline.strip()
print("cmdline:", cmdline)

# ---------------------------------------------------------------- BoardConfig
def logical_lines(path):
    out, cur = [], ""
    for l in open(path, errors="ignore").read().splitlines():
        s = l.rstrip()
        if s.endswith("\\"):
            cur += s[:-1] + " "; continue
        out.append(cur + s); cur = ""
    return out

DROP = re.compile(r"^(TW_|RECOVERY_|TARGET_RECOVERY|BOARD_HAS_NO_SELECT_BUTTON|BOARD_SUPPRESS|DEVICE_RESOLUTION|"
                  r"BOARD_RECOVERY_|TARGET_PREBUILT|TARGET_KERNEL|BOARD_KERNEL_CMDLINE|TARGET_USES_UNCOMPRESSED_KERNEL|"
                  r"BOARD_USES_MMCUTILS|TARGET_USERIMAGES|HAVE_SELINUX|PRODUCT_|LOCAL_PATH|BOARD_USE_CUSTOM_RECOVERY|"
                  r"BOARD_CUSTOM_GRAPHICS|TARGET_NO_RECOVERY|TARGET_COPY_OUT|TARGET_CPU_VARIANT|BOARD_HAS_NO_REAL_SDCARD)")
merged, depth = [], 0
for l in logical_lines(TWRP + "/BoardConfig.mk"):
    s = l.strip()
    if re.match(r"^(ifeq|ifneq|ifdef|ifndef)\b", s): depth += 1; continue
    if re.match(r"^endif\b", s): depth = max(0, depth - 1); continue
    if depth or not s or s.startswith("#") or re.match(r"^(-?include|else)\b", s):
        continue
    m = re.match(r"^([A-Za-z0-9_]+)\s*(:=|\+=|\?=|=)", s)
    if m and not DROP.match(m.group(1)):
        merged.append(s.replace("$(LOCAL_PATH)", "$(DEVICE_PATH)"))
joined = "\n".join(merged)
if "BOARD_SYSTEMIMAGE_PARTITION_SIZE" not in joined:
    sys.exit("TWRP BoardConfig lacks BOARD_SYSTEMIMAGE_PARTITION_SIZE; refusing to guess")
if os.path.exists(TWRP + "/dtb"):
    shutil.copy(TWRP + "/dtb", DEV + "/dtb")
else:
    print("WARNING: TWRP tree has no dtb file")

gcc = LOS + "/prebuilts/gcc/linux-x86/arm/"
tc = "arm-eabi-" if os.path.isdir(gcc + "arm-eabi-4.8") else "arm-linux-androideabi-"

w("BoardConfig.mk", tmpl("""# Auto-synthesized by scripts/xcover3velte/synth_tree.py
LOCAL_PATH := device/samsung/xcover3velte
DEVICE_PATH := device/samsung/xcover3velte
BOARD_VENDOR := samsung

# ---- imported from the TeamWin tree (platform, partitions, boot image params) ----
@@MERGED@@

# ---- overrides for a LineageOS 14.1 build ----
TARGET_CPU_VARIANT := cortex-a7
TARGET_SOC := exynos3475

TARGET_KERNEL_SOURCE := kernel/samsung/xcover3velte
TARGET_KERNEL_CONFIG := @@DEFCONFIG@@
TARGET_KERNEL_ARCH := arm
BOARD_KERNEL_IMAGE_NAME := zImage
TARGET_KERNEL_CROSS_COMPILE_PREFIX := @@TC@@
BOARD_KERNEL_CMDLINE := @@CMDLINE@@ androidboot.selinux=permissive
SELINUX_IGNORE_NEVERALLOWS := true

BOARD_EGL_CFG := $(DEVICE_PATH)/egl.cfg
USE_OPENGL_RENDERER := true
TARGET_USES_ION := true
BOARD_USE_SAMSUNG_COLORFORMAT := true
TARGET_RUNNING_WITHOUT_SYNC_FRAMEWORK := true
TARGET_NEEDS_PLATFORM_TEXT_RELOCATIONS := true

# ---- storage / RAM: 768 MB /system, 1.5 GB RAM ----
TARGET_USERIMAGES_USE_EXT4 := true
BOARD_SYSTEMIMAGE_FILE_SYSTEM_TYPE := ext4
TARGET_USES_MKE2FS := true
WITH_DEXPREOPT := false
DONT_DEXPREOPT_PREBUILTS := true

# ---- Lineage recovery ----
TARGET_RECOVERY_FSTAB := $(DEVICE_PATH)/rootdir/fstab.@@HW@@
TARGET_RECOVERY_PIXEL_FORMAT := RGBX_8888
BOARD_HAS_NO_SELECT_BUTTON := true
BOARD_USES_MMCUTILS := true
BOARD_SUPPRESS_EMMC_WIPE := true
BOARD_HAL_STATIC_LIBRARIES := libhealthd.cm

-include vendor/samsung/xcover3velte/BoardConfigVendor.mk
""", MERGED=joined, DEFCONFIG=DEFCONFIG, TC=tc, CMDLINE=cmdline, HW=HW))
w("egl.cfg", "0 0 mali\n")

# ---------------------------------------------------------------- rc files / fstab
BAD = re.compile(r"tima|knox|vaultkeeper|ccscan|sdp_|proca|rkp|fmp_|sec_diag|edmaudit|kknox", re.I)
AOSP_RC = {"init.rc", "init.usb.rc", "init.trace.rc", "init.environ.rc", "init.zygote32.rc",
           "init.zygote64.rc", "init.zygote64_32.rc", "init.usb.configfs.rc"}

def sanitize_rc(txt):
    out, skip = [], False
    for line in txt.splitlines():
        s = line.strip()
        if re.match(r"^(service|on|import)\b", s):
            p = s.split()
            skip = bool(p[0] == "service" and len(p) > 1 and BAD.search(p[1]))
        if skip or re.match(r"^seclabel\b", s):
            continue
        if s and not s.startswith("#") and BAD.search(s):
            out.append("# [stripped] " + line); continue
        out.append(line)
    return "\n".join(out) + "\n"

SKIP_IMPORT = re.compile(r"sec_debug|container|\.fac\.|\$\{")
def imports_of(txt):
    return [i for i in re.findall(r"^\s*import\s+/?(\S+\.rc)", txt, re.M)
            if i not in AOSP_RC and not SKIP_IMPORT.search(i)]

hw_rc = "init.%s.rc" % HW
extra = []   # Samsung imports that live in the stock init.rc (AOSP init.rc will not pull them in)
for i in imports_of(open(rd + "/init.rc", errors="ignore").read()):
    if os.path.exists(rd + "/" + i):
        extra.append(i)
todo = [os.path.basename(f) for f in glob.glob(rd + "/*%s*.rc" % HW)] + extra
done = set()
while todo:
    n = todo.pop()
    if n in done or not os.path.exists(rd + "/" + n):
        continue
    done.add(n)
    txt = open(rd + "/" + n, errors="ignore").read()
    todo += imports_of(txt)
    w("rootdir/" + n, txt if n.startswith("ueventd") else sanitize_rc(txt))
if hw_rc not in done:
    sys.exit("stock ramdisk has no " + hw_rc)
# make the hardware rc pull in the extra Samsung rc files, and drop imports of files we do not ship
have = set(os.listdir(DEV + "/rootdir"))
p = DEV + "/rootdir/" + hw_rc
lines = open(p).read().splitlines()
pre = ["import /" + e for e in extra if e in have and not any(
    re.match(r"^\s*import\s+/?%s\s*$" % re.escape(e), l) for l in lines)]
fixed = []
for l in pre + lines:
    m = re.match(r"^\s*import\s+/?(\S+\.rc)\s*$", l)
    if m and m.group(1) not in have and m.group(1) not in AOSP_RC:
        fixed.append("# [not shipped] " + l); continue
    fixed.append(l)
open(p, "w").write("\n".join(fixed) + "\n")
print("rc files shipped:", sorted(have))

fst = []
sf = rd + "/fstab." + HW
if os.path.exists(sf):
    for l in open(sf, errors="ignore").read().splitlines():
        t = l.split()
        if l.strip() and not l.startswith("#") and len(t) >= 5:
            t[4] = ",".join(x for x in t[4].split(",") if not re.match(
                r"^(verify|forceencrypt|encryptable|fileencryption|support_scfs|quota)", x)) or "wait"
            l = " ".join(t)
        fst.append(l)
else:
    print("no stock fstab; deriving from twrp.fstab")
    for l in open(TWRP + "/twrp.fstab", errors="ignore").read().splitlines():
        m = re.match(r"^(/\S+)\s+(\S+)\s+(/dev/\S+)", l)
        if not m: continue
        mp, fs, dev = m.groups()
        if mp == "/system": fst.append("%s /system ext4 ro,barrier=1 wait" % dev)
        elif mp == "/data": fst.append("%s /data ext4 noatime,nosuid,nodev,barrier=1,data=ordered,noauto_da_alloc wait,check" % dev)
        elif mp == "/cache": fst.append("%s /cache ext4 noatime,nosuid,nodev,barrier=1 wait,check" % dev)
        elif mp in ("/boot", "/recovery"): fst.append("%s %s emmc defaults defaults" % (dev, mp))
fst = [l for l in fst if "zram" not in l]
fst.append("/dev/block/zram0 none swap defaults zramsize=33%,notrim")
w("rootdir/fstab." + HW, "\n".join(fst) + "\n")

# ---------------------------------------------------------------- keylayouts
labels = set()
lh = LOS + "/frameworks/native/include/input/InputEventLabels.h"
if os.path.exists(lh):
    labels = set(re.findall(r"DEFINE_KEYCODE\((\w+)\)", open(lh, errors="ignore").read()))
found = {}
kd = STOCK + "/system/usr/keylayout"
if os.path.isdir(kd):
    for f in os.listdir(kd):
        if f.endswith(".kl") and re.search(r"gpio|touchkey|sec_|xcover|key", f, re.I):
            found[f] = open(kd + "/" + f, errors="ignore").read().splitlines()
found.setdefault("gpio-keys.kl", ["key 116 POWER WAKE", "key 115 VOLUME_UP", "key 114 VOLUME_DOWN", "key 102 HOME"])
found.setdefault("sec_touchkey.kl", ["key 158 BACK", "key 254 APP_SWITCH"])
for n, ls in found.items():
    out, cam = [], any(re.match(r"^\s*key\s+\d+\s+CAMERA\b", l) for l in ls)
    for l in ls:
        m = re.match(r"^\s*key\s+(\d+)\s+(\w+)(.*)$", l)
        if m and labels and m.group(2) not in labels:
            if not cam:   # unknown label -> the programmable Xcover key
                out.append("key %s CAMERA%s" % (m.group(1), m.group(3))); cam = True
            else:
                out.append("# unsupported: " + l)
            continue
        out.append(l)
    w("keylayout/" + n, "\n".join(out) + "\n")
print("keylayouts:", sorted(found))

# hardware-key overlay only if the resource really exists in this tree (aapt errors otherwise)
res_hit = subprocess.run(["grep", "-rl", 'name="config_deviceHardwareKeys"', LOS + "/frameworks/base/core/res/res/values"],
                         capture_output=True, text=True).stdout.strip()
has_overlay = False
if res_hit:
    w("overlay/frameworks/base/core/res/res/values/config.xml",
      '<?xml version="1.0" encoding="utf-8"?>\n<resources>\n'
      '    <integer name="config_deviceHardwareKeys">19</integer>\n</resources>\n')
    has_overlay = True
print("hardware key overlay:", has_overlay)

# ---------------------------------------------------------------- proprietary-files.txt
PATTERNS = """lib/egl/* lib/hw/*universal3475* lib/hw/*exynos* lib/hw/gralloc.* lib/hw/hwcomposer.* lib/hw/memtrack.*
lib/hw/gps.* lib/hw/sensors.* lib/hw/camera.* lib/hw/audio.primary.* lib/hw/keystore.*
lib/libExynos* lib/libexynos* lib/libOMX.Exynos* lib/libOMX.SEC* lib/libsec-ril* lib/libsecril-client*
lib/libsec*.so lib/libSEC* lib/libsamsung* lib/libfimc* lib/libGLES_mali* lib/libmali* lib/libMali*
lib/libion_exynos* lib/libhwcutils* lib/libvirtualdisplay* lib/libhdmi* lib/libsrp* lib/libseiren*
lib/libaudioproxy* lib/libMcClient* lib/libMcRegistry* lib/libTLC* lib/libtlc* lib/libstagefrighthw.so
lib/libbt-vendor* lib/libgps* lib/libcsc* bin/mcDriverDaemon bin/cbd bin/macloader bin/gpsd
app/mcRegistry/* etc/bluetooth/* etc/wifi/* vendor/* etc/permissions/android.hardware.*.xml
etc/permissions/android.software.sip*.xml etc/media_codecs*.xml etc/media_profiles.xml
etc/audio_policy.conf etc/mixer_paths*.xml etc/gps.xml etc/sensors/*""".split()
sysd = STOCK + "/system"
sel = []
for root, dirs, files in os.walk(sysd):
    for f in files:
        full = os.path.join(root, f)
        rel = os.path.relpath(full, sysd)
        if os.path.islink(full) or " " in rel or rel.endswith((".odex", ".oat", ".vdex", ".art")) or ".default." in f:
            continue
        if any(fnmatch.fnmatch(rel, p) for p in PATTERNS):
            sel.append(rel)
sel = sorted(set(sel))
print(len(sel), "proprietary files matched")
if len(sel) < 20:
    sys.exit("only %d blobs matched; stock system extraction looks wrong" % len(sel))
w("proprietary-files.txt", "# Auto-generated from stock SM-G389F firmware\n" + "\n".join(sel) + "\n")
shutil.copy(HERE + "/extract-files.sh", DEV + "/extract-files.sh")
os.chmod(DEV + "/extract-files.sh", 0o755)

# ---------------------------------------------------------------- product makefiles
bp = {}
for l in open(sysd + "/build.prop", errors="ignore"):
    if "=" in l and not l.startswith("#"):
        k, v = l.rstrip("\n").split("=", 1); bp[k] = v
copies = ["    $(LOCAL_PATH)/rootdir/%s:root/%s" % (f, f) for f in sorted(os.listdir(DEV + "/rootdir"))]
copies += ["    $(LOCAL_PATH)/keylayout/%s:system/usr/keylayout/%s" % (f, f) for f in sorted(os.listdir(DEV + "/keylayout"))]

w("device.mk", tmpl("""LOCAL_PATH := device/samsung/xcover3velte

$(call inherit-product, frameworks/native/build/phone-xhdpi-2048-dalvik-heap.mk)
$(call inherit-product, frameworks/native/build/phone-xhdpi-2048-hwui-memory.mk)

@@OVERLAY@@
PRODUCT_AAPT_CONFIG := normal hdpi
PRODUCT_AAPT_PREF_CONFIG := hdpi
PRODUCT_CHARACTERISTICS := phone

PRODUCT_COPY_FILES += \\
@@COPIES@@

PRODUCT_PACKAGES += audio.a2dp.default audio.usb.default audio.r_submix.default \\
    libtinyalsa tinymix tinyplay tinycap libaudioutils charger_res_images

PRODUCT_PROPERTY_OVERRIDES += \\
    ro.sf.lcd_density=240 \\
    ro.config.low_ram=false \\
    rild.libpath=/system/lib/libsec-ril.so \\
    ro.telephony.default_network=9 \\
    pm.dexopt.first-boot=interpret-only \\
    pm.dexopt.boot=verify-none \\
    pm.dexopt.install=interpret-only \\
    pm.dexopt.bg-dexopt=speed \\
    ro.adb.secure=0

$(call inherit-product-if-exists, vendor/samsung/xcover3velte/xcover3velte-vendor.mk)
""", OVERLAY="DEVICE_PACKAGE_OVERLAYS += $(LOCAL_PATH)/overlay\n" if has_overlay else "",
     COPIES=" \\\n".join(copies)))

w("AndroidProducts.mk", "PRODUCT_MAKEFILES := $(LOCAL_DIR)/%s_xcover3velte.mk\n" % PFX)
w("cm.dependencies", "[]\n")
w("vendorsetup.sh", "add_lunch_combo %s_xcover3velte-userdebug\nadd_lunch_combo %s_xcover3velte-eng\n" % (PFX, PFX))
w("%s_xcover3velte.mk" % PFX, tmpl("""$(call inherit-product, vendor/cm/config/common_full_phone.mk)
$(call inherit-product, device/samsung/xcover3velte/device.mk)
$(call inherit-product-if-exists, vendor/microg/microg.mk)

PRODUCT_NAME := @@PFX@@_xcover3velte
PRODUCT_DEVICE := xcover3velte
PRODUCT_BRAND := samsung
PRODUCT_MODEL := SM-G389F
PRODUCT_MANUFACTURER := samsung
TARGET_SCREEN_WIDTH := 480
TARGET_SCREEN_HEIGHT := 800
TARGET_BOOT_ANIMATION_RES := 480

PRODUCT_BUILD_PROP_OVERRIDES += PRIVATE_BUILD_DESC="@@DESC@@"
BUILD_FINGERPRINT := @@FP@@
""", PFX=PFX, DESC=bp.get("ro.build.description", "xcover3velteeur-user 6.0.1 MMB29K release-keys"),
     FP=bp.get("ro.build.fingerprint", "samsung/xcover3velteeur/xcover3velte:6.0.1/MMB29K/stock:user/release-keys")))
print("device tree written to", DEV)
