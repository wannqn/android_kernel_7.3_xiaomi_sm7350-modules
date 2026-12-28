#!/usr/bin/env python3
"""Offline (no device) Renoir DRM/KGSL contract validation. Pass port project root."""
import argparse
import hashlib
import json
import struct
import subprocess
import tempfile
from pathlib import Path

def require(ok, detail):
    if not ok:
        raise ValueError(detail)

def fdt(path):
    buf = path.read_bytes()
    magic, size, off, strings, _, _, _, _, s_size, data_size = struct.unpack_from(">10I", buf)
    require(magic == 0xd00dfeed and size <= len(buf), str(path))
    limit = off + data_size
    stack, nodes = [], {}
    while off < limit:
        tag, = struct.unpack_from(">I", buf, off)
        off += 4
        if tag == 1:
            end = buf.index(0, off, limit)
            stack.append(buf[off:end].decode())
            nodes["/".join(stack) or "/"] = {}
            off = (end + 4) & ~3
        elif tag == 2:
            stack.pop()
        elif tag == 3:
            n, name = struct.unpack_from(">II", buf, off)
            off += 8
            key = buf[strings+name:buf.index(0, strings+name, strings+s_size)].decode()
            nodes["/".join(stack) or "/"][key] = buf[off:off+n]
            off = (off+n+3) & ~3
        elif tag == 9:
            require(not stack, "unfinished node stack")
            return nodes
        else:
            require(tag == 4, f"invalid FDT token {tag}")
    raise ValueError("no end token")

def packets(blob):
    offset, count = 0, 0
    while offset < len(blob):
        require(len(blob)-offset >= 7, "truncated command header")
        n = int.from_bytes(blob[offset+5:offset+7], "big")
        require(offset+7+n <= len(blob), "truncated command payload")
        offset += 7+n
        count += 1
    return count

def dt_tests(root):
    path = root / "out-dt-renoir"
    dev = fdt(path / "renoir-merged.dtb")
    ref = fdt(path / "ref612/renoir-merged.dtb")
    panels = [k for k in dev if k.split("/")[-1].startswith("qcom,mdss_dsi_k9_")]
    require(len(panels) == 5, f"expected five K9 assemblies; got {panels}")
    modes, commands, pktcnt = {}, 0, 0
    digest = hashlib.sha256()
    for panel in sorted(panels):
        for n, props in dev.items():
            if not (n == panel or n.startswith(panel + "/")):
                continue
            # Exclude only numeric DT references; clock/pinctrl *addresses* can
            # be renumbered by unrelated board-tree changes.
            keys = lambda p: {k: v for k, v in p.items() if k.startswith(("qcom,mdss-dsi-", "qcom,mdss-dsc-", "qcom,compression-", "mi,mdss-dsi-"))}
            require(keys(ref[n]) == keys(props), "K9 panel reference differs: "+n)
            for k, v in sorted(props.items()):
                if (k.startswith(("mi,mdss-dsi-", "qcom,mdss-dsi-"))
                    and k.endswith("-command") and k != "qcom,mdss-dsi-te-dcs-command" and v):
                    try:
                        pktcnt += packets(v)
                    except ValueError as e:
                        raise ValueError(f"{n}:{k}: {e}") from e
                    commands += 1
                    digest.update(n.encode()+b"\0"+k.encode()+b"\0"+v)
            if "qcom,mdss-dsi-panel-framerate" not in props:
                continue
            get = lambda key: int.from_bytes(props[key], "big")
            fps = get("qcom,mdss-dsi-panel-framerate")
            modes.setdefault(panel.split("/")[-1], []).append(fps)
            require((get("qcom,mdss-dsi-panel-width"), get("qcom,mdss-dsi-panel-height")) == (1080, 2400), n)
            require((get("qcom,mdss-dsc-slice-width"), get("qcom,mdss-dsc-slice-height")) == (1080, 12), n)
            require(props["qcom,compression-mode"] == b"dsc\0", n)
            for cmd in ("doze-hbm", "doze-lbm", "hbm-on", "hbm-off"):
                require(props.get("mi,mdss-dsi-"+cmd+"-command"), (n, cmd))
        require(sorted(modes[panel.split("/")[-1]]) == [60, 90], panel)
    def single(tok):
        a = [p for p in dev.values() if tok.encode() in p.get("compatible", b"").split(b"\0")]
        require(len(a) == 1, f"{tok}: got {len(a)}")
        return a[0]
    gpu = single("qcom,adreno-gpu-a660-shima")
    require(int.from_bytes(gpu["qcom,chipid"], "big") == 0x06060010, "GPU chipid")
    cb = single("qcom,smmu_sde_unsec")
    require("qcom,iommu-earlymap" in cb and struct.unpack(">3I", cb["iommus"])[1:] == (0x800, 0x402), "MDP earlymap route")
    return {"panels": modes, "command_sets": commands, "packets": pktcnt,
            "command_digest": digest.hexdigest(), "gpu_chipid": "0x06060010",
            "nonsecure_mdp_sid_mask": ["0x800", "0x402"]}

def buffers(root):
    display = root / "modules/display-drivers"
    ref = root / "ref-modules/qcom/opensource/display-drivers"
    c = r'''
#include <stdio.h>
#include "mmm_color_fmt.h"
int main(void) {
    unsigned dim[] = {0,1,16,31,32,33,127,128,129,255,256,257,511,512,513,1080,1920,2400,4095,4096};
    unsigned fmts[] = {MMM_COLOR_FMT_NV12, MMM_COLOR_FMT_NV21, MMM_COLOR_FMT_NV12_UBWC};
    for (unsigned f=0; f<3; ++f)
        for (unsigned i=0; i<sizeof(dim)/sizeof(*dim); ++i) {
            unsigned d=dim[i], t=fmts[f];
            printf("%u %u %u %u %u %u\n",f,d,MMM_COLOR_FMT_Y_STRIDE(t,d),
              MMM_COLOR_FMT_UV_STRIDE(t,d),MMM_COLOR_FMT_Y_SCANLINES(t,d),
              MMM_COLOR_FMT_UV_SCANLINES(t,d));
        }
}
'''
    with tempfile.TemporaryDirectory(prefix="renoir-venus-") as tmp:
        tmp = Path(tmp)
        src = tmp / "layout.c"
        src.write_text(c)
        tables = []
        for tree in (display, ref):
            exe = tmp / "layout"
            subprocess.run(["cc", "-std=c11", "-Werror", "-Wall", "-I"+str(tree/"include/uapi/display/media"), str(src), "-o", str(exe)], check=True)
            tables.append(subprocess.check_output([str(exe)]))
        require(tables[0] == tables[1], "Venus differs from working 6.12")
        for line in tables[0].splitlines():
            fmt, d, ys, uvs, ysl, uvsl = map(int, line.split())
            if not fmt:
                align = lambda x, n: (x+n-1)//n*n
                require((ys, uvs, ysl, uvsl) == (align(d,512), align(d,512), align(d,512), align((d+1)//2,256)), f"NV12 {d}")
    return {"format_cases": len(tables[0].splitlines()), "values": len(tables[0].splitlines())*4}

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project_root", type=Path)
    a = parser.parse_args()
    print(json.dumps({**dt_tests(a.project_root), **buffers(a.project_root)}, indent=2))

if __name__ == "__main__":
    main()

