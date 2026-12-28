#!/usr/bin/env python3
"""Offline Renoir contract against the actual 7.3 ET_RELs, Dec23 inventory and DTs.

Run after the 32 audio + single TFA composite targets; pass the port workspace
and vendor build output. This is neither modpost, a kernel boot, nor an ADSP test.
"""
from pathlib import Path
import argparse
import json
import re
import struct
import subprocess
import sys


def require(ok, msg):
    if not ok:
        raise SystemExit("FAIL: " + msg)


def strings(blob):
    return blob.rstrip(b"\0").decode().split("\0")


def cells(blob):
    return struct.unpack(">%dI" % (len(blob) // 4), blob)


def ids(obj, undefined):
    cmd = ["nm", "-u" if undefined else "--defined-only", str(obj)]
    return {line.split()[-1] for line in subprocess.check_output(cmd, text=True).splitlines() if line.strip()}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("workspace", type=Path)
    p.add_argument("vendor_out", type=Path)
    a = p.parse_args()
    root = a.workspace.resolve()
    v = a.vendor_out.resolve()
    sys.path.insert(0, str(root / "audit"))
    from board_gate import fingerprint

    stock = json.loads((root / "audit/reference-data.json").read_text())["renoir_stock"]
    audio = v / "audio-kernel"
    names = set(re.findall(r"^obj-m \+= (\w+)\.o$", (audio / "Kbuild").read_text(), re.M))
    donor = (root / "ref-modules/qcom/opensource/audio-kernel/legacy/build/lahaina.bzl").read_text()
    expect = set(re.findall(r'"(\w+)"', donor.split("modules = [", 1)[1].split("]", 1)[0]))
    require(names == expect and len(names) == 32, "ianchb lahaina module contract")
    obj = {n: audio / (n + ".o") for n in names}
    obj["tfa98xx_dlkm"] = v / "renoir/tfa98xx/tfa98xx_dlkm.o"
    for n, path in obj.items():
        h = path.read_bytes()[:20]
        require(h[:7] == b"\x7fELF\x02\x01\x01" and struct.unpack_from("<HH", h, 16) == (1, 183), n + ": not ARM64 ET_REL")
    wanted = set(obj)
    vendor = {n.removesuffix(".ko") for n in stock["vendor_dlkm"]["modules"]}
    early = {n.removesuffix(".ko") for n in stock["vendor_ramdisk_modules"]}
    loaded = set(stock["vendor_dlkm"]["loads"]["modules.load"])
    require(wanted <= vendor and wanted - loaded == wanted & early and len(wanted & loaded) == 28,
            "Dec23 vendor/first-stage placement")
    trees = [fingerprint(f.read_bytes()) for f in
             (root / "out-dt-renoir" / n for n in ["renoir-merged.dtb", "ref612/renoir-merged.dtb"])]
    cards = [next(node for node in t.values()
                  if node.get("qcom,model") == b"lahaina-shimaidp-snd-card\0") for t in trees]
    card = cards[0]
    for key in ["compatible", "asoc-codec-names", "asoc-cpu-names", "qcom,audio-routing",
                "qcom,msm-mi2s-master", "qcom,mi2s-audio-intf"]:
        require(card[key] == cards[1][key], key + " changed")
    routes = strings(card["qcom,audio-routing"])
    require(len(routes) % 2 == 0 and "msm-dai-q6-mi2s.4" in strings(card["asoc-cpu-names"]), "routing")
    byname = dict(zip(strings(card["asoc-codec-names"]), cells(card["asoc-codec"]), strict=True))
    handle = {cells(n["phandle"])[0]: n for n in trees[0].values() if "phandle" in n}
    for name, compat in [("wcd938x_codec", "qcom,wcd938x-codec"),
                         ("tfa98xx.1-0034", "tfa,tfa98xx"), ("tfa98xx.1-0035", "tfa,tfa98xx")]:
        node = handle[byname[name]]
        require(compat in strings(node["compatible"]) and node.get("status", b"okay\0") in (b"okay\0", b"ok\0"), name)
        if name.startswith("tfa"):
            require(cells(node["reg"]) == (int(name[-2:], 16),), name + " I2C address")
    edges = {
        ("tfa98xx_dlkm", "q6_dlkm"): ["send_tfa_cal_" + s for s in ("apr", "in_band", "set_bypass", "set_tx_enable")],
        ("platform_dlkm", "q6_dlkm"): ["elliptic_add_component_controls"],
        ("machine_dlkm", "wcd938x_dlkm"): ["wcd938x_mbhc_hs_detect"],
        ("wcd938x_dlkm", "mmhardware_sysfs_dlkm"): ["register_kobj_under_mmsysfs"],
    }
    for (consumer, provider), symbols in edges.items():
        need, have = ids(obj[consumer], True), ids(obj[provider], False)
        for sym in symbols:
            require(sym in need and sym in have and "__export_symbol_" + sym in have, f"{consumer} -> {provider}: {sym}")
    for n, tokens in {
        "machine_dlkm": ["tfa98xx-aif-1-34", "tfa98xx-aif-1-35", "msm-dai-q6-mi2s.4"],
        "platform_dlkm": ["TERT_MI2S_RX_DL_HL", "TX4_CDC_DMA_UL_US", "ULTRAOUND_HOSTLESS Playback", "ULTRAOUND_HOSTLESS Capture"],
        "q6_dlkm": ["elliptic_us_io", "elliptic_us_ctrl_io"],
    }.items():
        data = obj[n].read_bytes()
        for token in tokens:
            require(token.encode() + b"\0" in data, n + ": " + token)
    require(b"aw88261-aif" not in obj["machine_dlkm"].read_bytes().lower(), "Redwood AW DAI remains")
    print(f"PASS: 33 ARM64 composites, 33 Dec23 filenames; 28 vendor loads + 5 early; {len(routes)//2} reference routes; stereo TFA/WCD938x DT; 7 cross-module ELF export edges.")
    print("This does not establish .ko modpost/CRC, runtime firmware/ACDB, routing, proximity, or physical output.")


if __name__ == "__main__":
    main()
