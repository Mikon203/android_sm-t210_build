#!/usr/bin/env python3
"""Download the newest microG / F-Droid APKs that still support API 25 (Android 7.1) and
write vendor/microg/{Android.mk,microg.mk}. Usage: microg_fetch.py <dest>"""
import hashlib, json, os, sys, urllib.request

dest = sys.argv[1]
os.makedirs(dest, exist_ok=True)
REPOS = {
    "https://microg.org/fdroid/repo": ["com.google.android.gms", "com.google.android.gsf", "com.android.vending"],
    "https://f-droid.org/repo": ["org.fdroid.fdroid", "org.fdroid.fdroid.privileged"],
}
MOD = {  # package -> (module name, privileged)
    "com.google.android.gms": ("GmsCore", True),
    "com.google.android.gsf": ("GsfProxy", True),
    "com.android.vending": ("FakeStore", True),
    "org.fdroid.fdroid": ("FDroid", False),
    "org.fdroid.fdroid.privileged": ("FDroidPrivilegedExtension", True),
}
UA = {"User-Agent": "Mozilla/5.0 xcover3velte-ci"}

def get(url):
    return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=600).read()

def ok(v):
    if int(v.get("minSdkVersion", 1)) > 25:
        return False
    nc = v.get("nativecode")
    return (not nc) or any(a in nc for a in ("armeabi-v7a", "armeabi"))

mk, names = ["LOCAL_PATH := $(call my-dir)\n"], []
for repo, pkgs in REPOS.items():
    idx = json.loads(get(repo + "/index-v1.json"))
    for p in pkgs:
        cands = [v for v in idx["packages"].get(p, []) if ok(v)]
        if not cands:
            sys.exit("no API-25 compatible build of " + p)
        v = max(cands, key=lambda x: x["versionCode"])
        name, priv = MOD[p]
        data = get(repo + "/" + v["apkName"])
        if v.get("hashType") == "sha256" and hashlib.sha256(data).hexdigest() != v["hash"]:
            sys.exit("hash mismatch for " + p)
        open(os.path.join(dest, name + ".apk"), "wb").write(data)
        print("fetched %-32s %s (%d KB)" % (p, v.get("versionName"), len(data) // 1024))
        mk.append(
            "include $(CLEAR_VARS)\n"
            "LOCAL_MODULE := %s\n"
            "LOCAL_MODULE_CLASS := APPS\n"
            "LOCAL_MODULE_TAGS := optional\n"
            "LOCAL_BUILT_MODULE_STEM := package.apk\n"
            "LOCAL_MODULE_SUFFIX := $(COMMON_ANDROID_PACKAGE_SUFFIX)\n"
            "LOCAL_CERTIFICATE := PRESIGNED\n"
            "LOCAL_PRIVILEGED_MODULE := %s\n"
            "LOCAL_DEX_PREOPT := false\n"
            "LOCAL_SRC_FILES := %s.apk\n"
            "include $(BUILD_PREBUILT)\n" % (name, "true" if priv else "false", name))
        names.append(name)

open(os.path.join(dest, "Android.mk"), "w").write("\n".join(mk))
open(os.path.join(dest, "microg.mk"), "w").write("PRODUCT_PACKAGES += " + " ".join(names) + "\n")
