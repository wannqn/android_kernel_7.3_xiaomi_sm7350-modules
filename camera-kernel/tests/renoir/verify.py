#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Cross-compile reference/candidate UAPI layouts; validate real board DT and object imports."""
from pathlib import Path
import sys, json, re, shlex, struct, subprocess, tempfile, runpy, hashlib
C=Path(__file__).resolve().parents[2]; T=C.parents[1]
R=T/'ref-modules/qcom/opensource/camera-kernel'; B=T/'build-integration'; O=Path(sys.argv[1]).resolve() if len(sys.argv)>1 else B/'vendor-objtest/staged/camera-kernel'
D=B/'out-dt/renoir-merged.dtb'; ET=runpy.run_path(str(T/'devicetrees/tools/renoir/verify-dt.py'))
HW=ET['fdt'](D.read_bytes()); strings,cells=ET['strings'],ET['cells']
def h(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def compat(x):return strings(x.get('compatible',b''))
def by(c):return [(p,v) for p,v in HW.items() if c in compat(v) and v.get('status',b'okay\0').rstrip(b'\0') in (b'ok',b'okay')]
PH={cells(v['phandle'])[0]:p for p,v in HW.items() if 'phandle' in v}
expect=[(0,1,1,True,True),(0,0,5,False,False),(1,0,0,True,True),(1,1,3,False,True)]
slots=[]
for path,v in sorted(by('qcom,cam-sensor')):
 i=cells(v['cell-index'])[0];cci,master,phy,act,flash=expect[i]
 assert f'/qcom,cci{cci}/' in path and cells(v['cci-master'])==[master] and cells(v['csiphy-sd-index'])==[phy]
 assert ('actuator-src' in v)==act and ('led-flash-src' in v)==flash and 'ois-src' not in v
 for prop,ty in [('eeprom-src','qcom,eeprom'),('actuator-src','qcom,actuator'),('led-flash-src','qcom,camera-flash')]:
  if prop in v:
   target=HW[PH[cells(v[prop])[0]]];target_idx={0:0,2:2,3:1}[i] if prop=='led-flash-src' else i
   assert cells(target['cell-index'])==[target_idx] and ty in compat(target),(prop,i,ty,target)
 slots.append({'slot':i,'cci':cci,'master':master,'csiphy':phy,'position':['wide','front','macro','ultra'][i]})
assert len(slots)==4
counts={c:len(by(c)) for c in ('qcom,cci','qcom,csiphy-v1.2.4','qcom,vfe580','qcom,vfe-lite580','qcom,csid580','qcom,csid-lite580','qcom,eeprom','qcom,actuator','qcom,camera-flash','qcom,msm-cam-smmu-cb','qcom,ois','qcom,cam-icp','qcom,cam-jpeg')}
assert list(counts.values())==[2,6,3,2,3,2,4,2,3,5,0,1,1],counts
def structmap(base):
 return {m for p in (base/'include/uapi/camera/media').glob('*.h') for m in re.findall(r'^\s*struct\s+(\w+)\s*\{',re.sub(r'/\*.*?\*/','',p.read_text(),flags=re.S),re.M)}
st=sorted(structmap(C)&structmap(R))
extra=['VIDIOC_CAM_CONTROL','CAM_SENSOR_PROBE_CMD','CAM_QUERY_CAP','CAM_CONFIG_DEV','CAM_ACQUIRE_DEV','CAM_REQ_MGR_MAX_HANDLES_V2']
fields={'cam_control':'op_code size handle_type reserved handle','cam_csiphy_info':'lane_assign lane_cnt secure_mode settle_time data_rate','cam_sensor_query_cap':'slot_info secure_camera actuator_slot_id eeprom_slot_id ois_slot_id flash_slot_id csiphy_slot_id','cam_cmd_probe':'data_type reg_addr expected_data data_mask camera_id','cam_ois_opcode':'prog coeff pheripheral memory fw_addr_type is_addr_increase is_addr_indata fwversion fwchecksumsize fwchecksum','cam_cmd_ois_info':'opcode is_ois_pre_init','cam_cmd_power':'power_settings','cam_packet':'payload','cam_req_mgr_link_info_v2':'num_devices dev_hdls'}
checks=[o+'(struct '+n+')' for n in st for o in ('sizeof','__alignof__')]+[f'__builtin_offsetof(struct {n}, {f})' for n,ff in fields.items() for f in ff.split()]+extra
headers=sorted(p.name for p in (R/'include/uapi/camera/media').glob('*.h') if (C/'include/uapi/camera/media'/p.name).is_file())
clang=B/'toolchain/clang/clang-r596125/bin'
cmd=shlex.split((O/'drivers/cam_req_mgr/.cam_mem_mgr.o.cmd').read_text().splitlines()[0].split(' := ',1)[1])
flags=[x for x in cmd[1:cmd.index('-c')] if not x.startswith('-Wp,-MMD,')]
def build(base,td):
 src=td/'layout.c'; src.write_text('#include <linux/kernel.h>\n'+''.join(f'#include <media/{n}>\n' for n in headers)+'\nconst __u64 __attribute__((used,section(".camera.abi"))) cam_abi[] = {\n'+',\n'.join(checks)+'\n};\n')
 obj=td/'layout.o'; dest=td/'layout.abi'
 subprocess.run([clang/'clang','-I'+str(base/'include/uapi/camera'),*flags,'-c',src,'-o',obj],cwd=O,check=True)
 subprocess.run([clang/'llvm-objcopy','--dump-section','.camera.abi='+str(dest),obj],check=True)
 return struct.unpack('<'+'Q'*len(checks),dest.read_bytes())
with tempfile.TemporaryDirectory() as d:
 a=build(R,Path(d));b=build(C,Path(d))
 bad={k:[x,y] for k,x,y in zip(checks,a,b) if x!=y};assert not bad,bad
sym=subprocess.check_output([clang/'llvm-nm','-u',O/'camera.o'],text=True); imports=set(re.findall(r' U (\w+)',sym))
need={'qcom_secure_cma_heap_alloc','qcom_iommu_set_fault_handler_sync','synx_register_ops','synx_deregister_ops','dma_heap_find','dma_heap_put','qcom_scm_camera_protect_phy_lanes','qti_flash_led_prepare'}
assert need<=imports,sorted(need-imports)
print(json.dumps({'arm64_composite':h(O/'camera.o'),'actual_dt_sha256':h(D),'common_uapi_structures':len(st),'layout_and_ioctl_checks':len(checks),'checked_imports':sorted(need),'slots':slots,'enabled_hardware':counts,'physical_test':False},indent=2))
