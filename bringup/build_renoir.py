#!/usr/bin/env python3
"""Renoir-only strict vendor build; consumes the SAME 7.3 .config + Module.symvers as Image.
No device, network, installer, root module, or packaging actions. Select groups to diagnose.
"""
import argparse, fcntl, hashlib, json, os, shutil, subprocess, sys, tempfile
from pathlib import Path
V=Path(__file__).resolve().parents[1]; T=V.parent
default_kernel=T/'renoir-release-kernel' if (T/'renoir-release-kernel/Makefile').is_file() else T/'kernel'
K=Path(os.environ.get('KERNEL',default_kernel)).resolve()
O=Path(os.environ.get('OUT',T/'build-integration/release/out')).resolve()
W=Path(os.environ.get('VENDOR_OUT',T/'build-integration/release/vendor-out')).resolve()
G=['mm','secure','mmrm','display','gpu','audio','tfa','board','data','data-ext','bluetooth','fm','nfc','synx','camera','wlan-platform','wlan','video','fastrpc','cvp']
def fail(t):raise SystemExit(t)
def sha(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for chunk in iter(lambda:f.read(1<<20),b''):h.update(chunk)
 return h.hexdigest()
def copy(src,dst):
 src=V/src; dst=W/dst
 # Copy sources (and source symlinks e.g. qcacld-3.0/cmn), never binaries, never user paths.
 def incremental(a,b,**kw):
  if not os.path.isfile(b) or os.stat(a).st_size!=os.stat(b).st_size or os.stat(a).st_mtime_ns!=os.stat(b).st_mtime_ns:
   return shutil.copy2(a,b,**kw)
  return b
 def ignore(root,names):
  return {n for n in names if n=='.git' or n=='__pycache__' or n in ('Module.symvers','modules.order') or n.endswith(('.ko','.o','.cmd','.pyc','.mod','.mod.c'))}
 # copytree symlinks=True raises on already existing symlinks; handle source symlinks separately.
 dst.mkdir(exist_ok=True,parents=True)
 for root,ds,fs in os.walk(src,followlinks=False):
  root=Path(root);target=dst/root.relative_to(src);target.mkdir(parents=True,exist_ok=True)
  for n in [*ds,*fs]:
   a=root/n;b=target/n
   if n in ignore(root,[n]):
    if n in ds:ds.remove(n)
    continue
   if a.is_symlink():
    if n in ds:ds.remove(n)
    if not b.is_symlink(): b.symlink_to(os.readlink(a))
    elif os.readlink(b)!=os.readlink(a): fail(f'stale staged source symlink: {b}')
   elif a.is_file(): incremental(a,b)
 return dst
def py(*args):subprocess.run([sys.executable,*map(str,args)],check=True)
def sfile(p):
 p=W/p/'Module.symvers'
 if not p.is_file(): fail(f'missing prerequisite exported-symbol file: {p}')
 return p
def make(p,expected,opts=(),deps=()):
 p=Path(p).resolve()
 if not p.is_relative_to(W):fail(f'unsafe build location: {p}')
 syms=[] if objonly else [str(sfile(d)) for d in deps]
 cmd=['make','--no-print-directory','-C',str(K),'O='+str(O),'ARCH=arm64','LLVM='+os.environ.get('LLVM','1'),'LLVM_IAS=1','LOCALVERSION=','-j'+str(max(1,int(os.environ.get('JOBS','4')))),'M='+str(p),'KBUILD_MODPOST_WARN=','KBUILD_EXTRA_SYMBOLS='+' '.join(syms),*map(str,opts),'modules']
 if os.environ.get('PAHOLE'):cmd.insert(-1,'PAHOLE='+os.environ['PAHOLE'])
 if objonly:
  special={'cnss2':'cnss2/cnss2','cnss_nl':'cnss_genl/cnss_nl','cnss_prealloc':'cnss_prealloc/cnss_prealloc','cnss_utils':'cnss_utils/cnss_utils','wlan_firmware_service':'cnss_utils/wlan_firmware_service','cnss_plat_ipc_qmi_svc':'cnss_utils/cnss_plat_ipc_qmi_svc','msm_drm':'msm/msm_drm'}
  cmd[-1:]=[special.get(m,m)+'.o' for m in expected]
 log=W/'logs'/('-'.join(p.relative_to(W).parts)+('.objects' if objonly else '')+'.log');print('OBJECTS' if objonly else 'BUILD',p.relative_to(W),flush=True)
 with log.open('wb') as f:r=subprocess.run(cmd,stdout=f,stderr=subprocess.STDOUT)
 if r.returncode:
  print('\n'.join(log.read_text(errors='replace').splitlines()[-24:]),file=sys.stderr)
  fail(f'{p.name}: make exited {r.returncode}; {log}')
 if objonly:return {}
 order=p/'modules.order'
 if not order.is_file(): fail(f'{order} missing')
 out={}
 for line in order.read_text().splitlines():
  q=Path(line).with_suffix('.ko');q=(q if q.is_absolute() else p/q).resolve()
  if not q.is_relative_to(p) or not q.is_file():fail(f'missing/outside module from modules.order: {q}')
  if q.name in out:fail(f'ambiguous module name: {q.name}')
  out[q.name]=q
 missing={n+'.ko' for n in expected}-out.keys()
 if missing:fail(f'{p.name}: missing promised outputs: {sorted(missing)}')
 for n,q in out.items():
  if n in built:fail(f'duplicate output {n}')
  built[n]=q
 return out
def stage(g):
 if g=='mm':
  d=copy('mm-drivers','mm-drivers');u=d/'msm_ext_display'
  (u/'Kbuild').write_text('ccflags-y += -DCONFIG_MSM_EXT_DISPLAY=1 -I$(src)/include\nobj-m += msm_ext_display.o\nmsm_ext_display-y := src/msm_ext_display.o\n')
  make(u,['msm_ext_display'])
 elif g in ('display','gpu'):
  name='display-drivers' if g=='display' else 'graphics-kernel';p=copy(name,name)
  hc=' '.join('-I'+str(W/i/'include') for i in ('mm-drivers/msm_ext_display','mm-drivers/hw_fence','mm-drivers/sync_fence'))
  settings=['CONFIG_ARCH_SHIMA=y','SOCINCLUDE='+hc]
  if g=='display':settings+=['CONFIG_DRM_MSM=m','DISPLAY_ROOT='+str(p)]
  else:settings+=['KGSL_PATH='+str(p),'KCFLAGS=-I'+str(K/'drivers/devfreq')+' '+hc]
  make(p,['msm_drm' if g=='display' else 'msm_kgsl'],settings,['mm-drivers/msm_ext_display','securemsm-kernel','mmrm-driver'])
 elif g=='secure':
  p=copy('securemsm-kernel','securemsm-kernel')
  make(p,['qseecom_dlkm','smcinvoke_dlkm','qcedev-mod_dlkm','qce50_dlkm','qcrypto-msm_dlkm','hdcp_qseecom_dlkm','qrng_dlkm'],['CONFIG_QTI_TZ_LOG=n','SSG_MODULE_ROOT='+str(p),'CONFIG_ARCH_LAHAINA=y','CONFIG_DISABLE_TEST_MODULES=y','CONFIG_QTI_SMMU_PROXY=n','CONFIG_QSEECOM=m'])
 elif g=='audio':
  p=copy('audio-kernel','audio-kernel');py(V/'bringup/audiokbuild.py',p)
  make(p,['mmhardware_sysfs_dlkm', 'q6_dlkm', 'q6_notifier_dlkm', 'apr_dlkm', 'platform_dlkm', 'mius_iio', 'native_dlkm', 'adsp_loader_dlkm', 'q6_pdr_dlkm', 'pinctrl_lpi_dlkm', 'pinctrl_wcd_dlkm', 'swr_dlkm', 'swr_ctrl_dlkm', 'snd_event_dlkm', 'machine_dlkm', 'wcd_core_dlkm', 'bolero_cdc_dlkm', 'va_macro_dlkm', 'tx_macro_dlkm', 'rx_macro_dlkm', 'wsa_macro_dlkm', 'mbhc_dlkm', 'swr_dmic_legacy_dlkm', 'wcd9xxx_dlkm', 'swr_haptics_dlkm', 'stub_dlkm', 'hdmi_dlkm', 'wsa883x_dlkm', 'wcd937x_dlkm', 'wcd937x_slave_dlkm', 'wcd938x_dlkm', 'wcd938x_slave_dlkm'],['KCFLAGS=-I'+str(W/'mm-drivers/msm_ext_display/include')],['mm-drivers/msm_ext_display'])
 elif g=='tfa':
  p=copy('renoir/tfa98xx','renoir/tfa98xx')
  make(p,['tfa98xx_dlkm'],['RENOIR_AUDIO='+str(W/'audio-kernel')],['audio-kernel'])
 elif g=='board':
  p=copy('renoir','renoir');make(p,['hwid','ir-spi','fpc1020_tee','mi_thermal_interface','renoir_ion','renoir_subsystem_loader','xiaomi_touch','focaltech_touch','goodix_core','goodix_ts_gesture','goodix_ts_tools'],['KCFLAGS=-I'+str(W/'display-drivers/include')],['display-drivers'])
 elif g=='data':
  gen=V/'bringup/ddk2kbuild.py';c=['--set','CONFIG_ARCH_LAHAINA=y','--set','CONFIG_ARCH_SHIMA=y']
  p=copy('datarmnet-ext/mem','rmnet_mem');py(gen,p,p/'define_mem.bzl','define_mem("lahaina","perf")',*c);make(p,['rmnet_mem'])
  p=copy('dataipa','dataipa');d='$(src)/drivers/platform/msm'
  h='-include $(src)/config/dataipa_vendor.h '+' '.join('-I'+d+'/'+x for x in ('include','include/linux','include/uapi','gsi','gsi/gsihal','ipa','ipa/ipa_v3','ipa/ipa_v3/ipahal','ipa/ipa_clients','ipa/ipa_v3/dump','ipa/ipa_v3/dump/ipa5.5'))+' -I'+str(V/'datarmnet-ext/mem')+' -I'+str(V/'datarmnet/core')
  py(gen,p,p/'define_modules.bzl','define_modules("lahaina","perf")',*c,'--conf',p/'config/dataipa_GKI.conf','--set','CONFIG_IPA_RMNET_MEM=y','--only','gsim','--only','ipam','--only','ipanetm','--cflags',h);make(p,['gsim','ipam','ipanetm'],deps=['rmnet_mem'])
  p=copy('datarmnet','datarmnet')
  py(gen,p,p/'define_modules.bzl','define_rmnet_core_module("lahaina","perf");define_rmnet_ctl_module("lahaina","perf")',*c,'--set','CONFIG_RMNET_CORE=m','--set','CONFIG_RMNET_CTL=m','--set','CONFIG_RMNET_LA_PLATFORM=y','--set','CONFIG_IPA3=y','--cflags','-I$(src)/core -I'+str(V/'dataipa/drivers/platform/msm/include')+' -I'+str(V/'dataipa/drivers/platform/msm/include/uapi')+' -I'+str(V/'datarmnet-ext/mem'));make(p,['rmnet_core','rmnet_ctl'],deps=['rmnet_mem','dataipa'])
 elif g=='data-ext':
  gen=V/'bringup/ddk2kbuild.py'
  # DerpFest Dec23 contains precisely offload and SHS besides rmnet_mem/core/ctl.
  for n in ('offload','shs'):
   p=copy('datarmnet-ext/'+n,'datarmnet-ext/'+n)
   py(gen,p,p/('define_'+n+'.bzl'),'define_'+n+'("lahaina","perf")','--set','CONFIG_RMNET_CORE=m','--cflags','-I'+str(V/'datarmnet/core')+' -I'+str(V/'datarmnet-ext/mem')+' -I$(src)/include')
   make(p,['rmnet_'+n],deps=['datarmnet','rmnet_mem'])
 elif g=='fm':
  p=copy('renoir-fm','renoir-fm');make(p,['radio-i2c-rtc6226-qca'])
 elif g=='bluetooth':
  p=copy('renoir/btpower','btpower');make(p,['btpower'])
  p=copy('renoir/btfmslim','btfmslim');make(p,['bt_fm_slim'],deps=['btpower'])
 elif g=='nfc':
  p=copy('nfc-driver','nfc-driver');make(p,['nxp-nci'],['CONFIG_NXP_NFC_I2C=m'])
 elif g=='camera':
  p=copy('camera-kernel','camera-kernel')
  make(p,['camera'],['CAMERA_KERNEL_ROOT='+str(p),'SOC_INCLUDE='+str(K/'include'),'CAM_SYNX_INCLUDE='+str(V/'synx-kernel/msm/synx')],['synx-kernel'])
 elif g=='wlan-platform':
  p=copy('wlan/platform','wlan/platform')
  make(p,['cnss2','cnss_utils','cnss_nl','cnss_prealloc','wlan_firmware_service','cnss_plat_ipc_qmi_svc'],['WLAN_PLATFORM_ROOT='+str(p),'CONFIG_CNSS2=m','CONFIG_CNSS2_QMI=y','CONFIG_BUS_AUTO_SUSPEND=y','CONFIG_CNSS2_SSR_DRIVER_DUMP=y','CONFIG_CNSS_UTILS=m','CONFIG_CNSS_GENL=m','CONFIG_WCNSS_MEM_PRE_ALLOC=m','CONFIG_CNSS_QMI_SVC=m','CONFIG_CNSS_PLAT_IPC_QMI_SVC=m','CONFIG_CNSS_OUT_OF_TREE=y','KCFLAGS=-DCONFIG_RENOIR_CNSS -DCONFIG_XIAOMI_WLAN_HWID -I'+str(V/'renoir/hwid/include')+' '+' '.join('-I'+str(p/i) for i in ['inc','cnss_utils','cnss2','cnss_prealloc'])],['renoir'])
 elif g=='wlan':
  w=copy('wlan','wlan');p=w/'qcacld-3.0';plat=w/'platform'
  make(p,['qca_cld3_qca6490'],['WLAN_ROOT='+str(p),'WLAN_PROFILE=lahaina_gki_qca6490','MODNAME=qca_cld3_qca6490','CHIP_NAME=qca6490','BUILD_DIAG_VERSION=y','CONFIG_QCA_CLD_WLAN=m','CONFIG_QCA_WIFI_ISOC=0','CONFIG_QCA_WIFI_2_0=1','QCA_WIFI_FTM_NL80211=y','KCFLAGS=-I'+str(plat/'inc')+' -I'+str(w/'inc-net')+' '+' '.join('-include '+str(p/'configs'/i) for i in ['kbuild_defines.h','config_to_feature.h','grep_defines_lahaina.h'])+' -Wno-macro-redefined -DWLAN_OPEN_SOURCE -Wno-error=missing-prototypes -Wno-error=unused-variable -Wno-error=unused-but-set-variable'],['wlan/platform'])
 elif g=='video':
  p=copy('renoir/video','video');make(p,['msm-vidc'])
 elif g=='mmrm':
  p=copy('mmrm-driver','mmrm-driver');make(p,['msm-mmrm'])
 elif g=='synx':
  p=copy('synx-kernel','synx-kernel');make(p,['synx-driver'])
 elif g=='cvp':
  p=copy('cvp-kernel','cvp-kernel');make(p,['msm-cvp'],['RENOIR_SYNX='+str(V/'synx-kernel'),'RENOIR_FASTRPC='+str(V/'renoir-fastrpc')],['synx-kernel','mmrm-driver','renoir-fastrpc'])
 elif g=='fastrpc':
  p=copy('renoir-fastrpc','renoir-fastrpc');make(p,['frpc-adsprpc'],deps=['securemsm-kernel'])
def main():
 pa=argparse.ArgumentParser(description=__doc__);pa.add_argument('groups',nargs='*');pa.add_argument('--list',action='store_true');pa.add_argument('--objects',action='store_true',help='Compile selected groups to ARM64 objects; never publish .ko or an ABI manifest.');a=pa.parse_args()
 global objonly;objonly=a.objects
 if a.list:print(' '.join(G));return
 groups=a.groups or G
 if set(groups)-set(G):fail('unknown groups: '+str(set(groups)-set(G)))
 if W in (V,K,O,T,W.parent) or any(x.is_relative_to(W) for x in [V,K,O,T]) or W.is_relative_to(V) or W.is_relative_to(K) or W.is_relative_to(O):fail('VENDOR_OUT must be a separate staging directory')
 for f in ['.config','include/config/kernel.release','include/generated/autoconf.h']+([] if objonly else ['Module.symvers']):
  if not (O/f).is_file() or not (O/f).stat().st_size:fail(f'not built yet: {O/f}')
 target_config=(O/'.config').read_text().splitlines()
 if 'CONFIG_ARCH_SHIMA=y' not in target_config:fail('expected Renoir/Shima kernel CONFIG_ARCH_SHIMA=y')
 if 'CONFIG_MODVERSIONS=y' not in target_config:fail('expected target CONFIG_MODVERSIONS=y')
 release=(O/'include/config/kernel.release').read_text().strip()
 if not release.startswith('7.3.'):fail(f'wrong kernel release {release!r}')
 if not (O/'source').is_symlink() or (O/'source').resolve()!=K:
  fail('prepared OUT does not belong to selected KERNEL; configure the same source checkout first')
 githead=subprocess.run(['git','-C',str(K),'rev-parse','HEAD'],capture_output=True,text=True)
 if githead.returncode:fail('expected a Git kernel source checkout with a reproducible release stamp')
 kernel_commit=githead.stdout.strip()
 if not (len(kernel_commit)==40 and ('-g'+kernel_commit[:12]+'-') in release):
  fail(f'prepared kernel release {release!r} does not match selected KERNEL commit {kernel_commit[:12]}')
 def clean_git(root):
  return not subprocess.check_output(['git','-C',str(root),'status','--porcelain','--untracked-files=all'],text=True).strip()
 vendgit=subprocess.run(['git','-C',str(V),'rev-parse','HEAD'],capture_output=True,text=True)
 if vendgit.returncode:fail('expected a Git vendor source checkout')
 vendor_commit=vendgit.stdout.strip()
 if not objonly and (not clean_git(K) or not clean_git(V)):
  fail('release vendor build requires clean kernel and vendor source checkouts')
 (W/'logs').mkdir(parents=True,exist_ok=True)
 lock=(W/'.renoir-lock').open('a');fcntl.flock(lock, fcntl.LOCK_EX)
 if not objonly:
  fingerprint=sha(O/'.config')+' '+sha(O/'Module.symvers')+' '+release+' '+kernel_commit+' '+vendor_commit
  marker=W/'target-abi.txt'
  if marker.exists() and marker.read_text().strip()!=fingerprint:fail('staging cache belongs to a different target ABI, choose fresh VENDOR_OUT')
  marker.write_text(fingerprint+'\n')
 for g in groups:stage(g)
 if objonly:print('OBJECTS ONLY: no modpost, packages or release published.');return
 # No globally publishable manifest on partial group check, even if all outputs passed.
 for name,p in built.items():
  e=p.read_bytes()[:20]
  if len(e)!=20 or e[:6]!=b'\x7fELF\x02\x01' or e[18:20]!=b'\xb7\x00':fail(f'wrong ELF machine {p}')
  vm=subprocess.check_output(['modinfo','-F','vermagic',str(p)],text=True).strip().split()
  if not vm or vm[0]!=release or 'modversions' not in vm:fail(f'wrong vermagic {p}: {vm}')
 if groups!=G:print(f'PARTIAL: {len(built)} modules; no release staged.');return
 dest=W/'dist'
 if dest.exists():fail('dist already exists; refusing to mix generations')
 manifest={n:sha(p) for n,p in sorted(built.items())}
 tmp=Path(tempfile.mkdtemp(prefix='.dist-pending-',dir=W))
 for n,p in sorted(built.items()):
  shutil.copy2(p,tmp/n)
  if sha(tmp/n)!=manifest[n]:fail(f'copy hash changed before publication: {n}')
 if (sha(O/'.config')+' '+sha(O/'Module.symvers')+' '+(O/'include/config/kernel.release').read_text().strip()+' '+subprocess.check_output(['git','-C',str(K),'rev-parse','HEAD'],text=True).strip()+' '+subprocess.check_output(['git','-C',str(V),'rev-parse','HEAD'],text=True).strip())!=fingerprint or not clean_git(K) or not clean_git(V):
  fail('kernel ABI or kernel/vendor source changed during build; nothing published')
 (tmp/'manifest.json').write_text(json.dumps({'release':release,'kernel_commit':kernel_commit,'vendor_commit':vendor_commit,'config_sha256':sha(O/'.config'),'symvers_sha256':sha(O/'Module.symvers'),'artifacts':manifest},indent=2)+'\n')
 tmp.rename(dest)
 print(f'{len(manifest)} module identities verified. Verify device-specific load closure separately.')
if __name__=='__main__':
 built={};main()
