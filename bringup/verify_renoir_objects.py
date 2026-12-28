#!/usr/bin/env python3
"""Read separate pre-modpost checks; no device, build, network or package action."""
from pathlib import Path
import argparse, hashlib, json
P=argparse.ArgumentParser();P.add_argument('root',type=Path);P.add_argument('--output',type=Path);a=P.parse_args()
groups={}
def add(label,base,names):
 for n in names.split():
  p=(a.root/base/(n+'.o')).resolve()
  if not p.is_relative_to(a.root.resolve()):raise SystemExit(f'outside test root: {p}')
  with p.open('rb') as f:
   head=f.read(20)
   if head[:6]!=b'\x7fELF\x02\x01' or head[16:20]!=b'\x01\x00\xb7\x00':raise SystemExit(f'not an ELF64 AArch64 relocatable: {p}')
   f.seek(0);h=hashlib.file_digest(f,'sha256').hexdigest()
  groups.setdefault(label,{})[str(p.relative_to(a.root.resolve()))]={'bytes':p.stat().st_size,'sha256':h}
add('board','exact/renoir','hwid ir-spi renoir_ion renoir_subsystem_loader fpc1020_tee mi_thermal_interface xiaomi_touch focaltech_touch goodix_core goodix_ts_gesture goodix_ts_tools')
add('wifi-platform','staged/wlan/platform','cnss2/cnss2 cnss_genl/cnss_nl cnss_prealloc/cnss_prealloc cnss_utils/cnss_utils cnss_utils/wlan_firmware_service cnss_utils/cnss_plat_ipc_qmi_svc')
add('wifi-representative-only','exact/qcacld','core/hdd/src/wlan_hdd_main cmn/hif/src/pcie/if_pci')
add('rpc','exact/renoir-fastrpc','frpc-adsprpc')
add('cellular','staged','dataipa/gsim dataipa/ipam dataipa/ipanetm datarmnet/rmnet_core datarmnet/rmnet_ctl rmnet_mem/rmnet_mem datarmnet-ext/offload/rmnet_offload datarmnet-ext/shs/rmnet_shs')
add('peripherals','staged','btpower/btpower btfmslim/bt_fm_slim renoir-fm/radio-i2c-rtc6226-qca nfc-driver/nxp-nci')
add('media','staged','camera-kernel/camera video/msm-vidc mmrm-driver/msm-mmrm synx-kernel/synx-driver cvp-kernel/msm-cvp')
add('secure','staged/securemsm-kernel','qseecom_dlkm smcinvoke_dlkm qcedev-mod_dlkm qce50_dlkm qcrypto-msm_dlkm tz_log_dlkm hdcp_qseecom_dlkm qrng_dlkm')
result={'kind':'prelink-object-evidence-only','scope':'Mixed development header revisions; NOT the release ABI. No modpost, signatures, loaded drivers, ROM boot, hardware claim or partial qcacld proof. Audio, display/GPU and camera owners have independent verification.','count':sum(map(len,groups.values())),'groups':groups}
if a.output:a.output.write_text(json.dumps(result,indent=2)+'\n')
print(result['count'],{n:len(v) for n,v in groups.items()})
