#!/usr/bin/env python3
"""Compile and exercise the real port functions with an instrumented transport (not hardware)."""
from argparse import ArgumentParser
from pathlib import Path
import re
import subprocess
import tempfile

def func(src, marker):
    a = src.index(marker)
    b = src.index("\n}", a)+2
    return src[a:b]

p = ArgumentParser(description=__doc__)
p.add_argument("project_root", type=Path)
root = p.parse_args().project_root
display = (root/"modules/display-drivers/msm/dsi/dsi_panel.c").read_text()
gpu = (root/"modules/graphics-kernel/kgsl.c").read_text()
uapi = (root/"modules/graphics-kernel/include/uapi/linux/msm_kgsl.h").read_text()
guard = re.search(r"if \(in_compat_syscall\(\).*?cmdsize = sizeof\(struct kgsl_command_object\);",gpu,re.S)[0]
code = r'''
#include <stdbool.h>
#include <stdint.h>
#include <stddef.h>
#include <stdio.h>
#include <errno.h>
#include <stdlib.h>
typedef uint64_t __u64;
#define lockdep_assert_held(x) ((void)0)
#define IS_ENABLED(x) 1
#define DIV_ROUND_UP(a,b) (((a)+(b)-1)/(b))
#define READ_ONCE(x) (x)
enum dsi_cmd_set_type { DSI_CMD_SET_MI_DOZE_HBM, DSI_CMD_SET_MI_DOZE_LBM,
 DSI_CMD_SET_MI_DOZE_HBM_NOLP, DSI_CMD_SET_MI_DOZE_LBM_NOLP,
 DSI_CMD_SET_MI_HBM_ON, DSI_CMD_SET_MI_HBM_OFF,
 DSI_CMD_SET_LP1, DSI_CMD_SET_LP2, DSI_CMD_SET_NOLP, N };
struct entry { unsigned count; };
struct private_mode { struct entry cmd_sets[N]; };
struct mode { struct private_mode *priv_info; };
struct dsi_panel {struct mode *cur_mode; bool mi_doze_requested,mi_bl_ready,mi_aod_nolp;
  unsigned mi_bl_level,mi_doze; bool hbm_enabled,hdr_hbm_active, hbm_thermal_limited;
  int hdr_hbm_work; struct {unsigned bl_max_level;} bl_config;};
typedef unsigned u32;
static unsigned last, count, cancelled;
static bool txfail;
static int dsi_panel_tx_cmd_set(struct dsi_panel *p, enum dsi_cmd_set_type cmd, bool arg)
{ (void)p; (void)arg; count++; last=cmd; return txfail ? -EIO : 0; }
static void cancel_delayed_work(int *w){(void)w;cancelled++;}
'''
for start in ("static int dsi_panel_set_hbm_locked(",
              "static bool dsi_panel_hdr_brightness(", "static bool renoir_has_cmd(",
              "static int renoir_panel_doze("):
    code += "\n"+func(display, start)+"\n"
code += func(uapi, "struct kgsl_command_object {")+";\n"
code += r'''
static bool compat;
static bool in_compat_syscall(void) {return compat;}
static size_t array_size(size_t a, size_t b) {
  size_t res; return __builtin_mul_overflow(a,b,&res) ? SIZE_MAX : res;
}
struct cmds {unsigned numcmds;};
static unsigned compat_size(unsigned cmdsize, struct cmds *param) {
'''+guard+r'''
return cmdsize;
}
#define C(x) do{++cases;if(!(x)){fprintf(stderr,"FAIL line %d: %s\n",__LINE__,#x);return 1;}}while(0)
int main(void) {
 unsigned cases=0;
 struct private_mode priv={0};struct mode m={.priv_info=&priv};
 struct dsi_panel p={.cur_mode=&m};p.bl_config.bl_max_level=4095;
 for(int i=0;i<N;++i) priv.cmd_sets[i].count=1;
 C(renoir_panel_doze(&p,true,DSI_CMD_SET_LP1)==0 && p.mi_doze_requested && !count);
 p.mi_bl_ready=true;
 for(unsigned v=0;v<2048;v++) {
   unsigned prev=p.mi_doze, c=count;
   p.mi_bl_level=v;
   C(renoir_panel_doze(&p,true,DSI_CMD_SET_LP1)==0);
   C(p.mi_doze==(v>100?2u:1u));
   C(count==c+(prev!=p.mi_doze));
   if(prev!=p.mi_doze) C(last==(v>100?DSI_CMD_SET_MI_DOZE_HBM:DSI_CMD_SET_MI_DOZE_LBM));
 }
 C(renoir_panel_doze(&p,false,DSI_CMD_SET_NOLP)==0 && last==DSI_CMD_SET_NOLP && !p.mi_doze);
 txfail=true;
 C(renoir_panel_doze(&p,true,DSI_CMD_SET_LP2)==-EIO && !p.mi_doze);
 txfail=false;
 C(renoir_panel_doze(&p,true,DSI_CMD_SET_LP2)==0 && p.mi_doze==2);
 p.mi_aod_nolp=true;priv.cmd_sets[DSI_CMD_SET_MI_DOZE_HBM_NOLP].count=0;
 C(renoir_panel_doze(&p,false,DSI_CMD_SET_NOLP)==-EOPNOTSUPP && p.mi_doze==2);
 priv.cmd_sets[DSI_CMD_SET_MI_DOZE_HBM_NOLP].count=1;
 C(renoir_panel_doze(&p,false,DSI_CMD_SET_NOLP)==0 && last==DSI_CMD_SET_MI_DOZE_HBM_NOLP);
 priv.cmd_sets[DSI_CMD_SET_MI_DOZE_LBM].count=0;
 C(renoir_panel_doze(&p,true,DSI_CMD_SET_LP2)==0 && last==DSI_CMD_SET_LP2 && !p.mi_doze);
 C(dsi_panel_set_hbm_locked(&p,true)==0 && p.hbm_enabled && last==DSI_CMD_SET_MI_HBM_ON);
 txfail=true;
 C(dsi_panel_set_hbm_locked(&p,false)==-EIO && p.hbm_enabled);
 txfail=false;
 C(dsi_panel_set_hbm_locked(&p,false)==0 && !p.hbm_enabled && last==DSI_CMD_SET_MI_HBM_OFF && cancelled==1);
 priv.cmd_sets[DSI_CMD_SET_MI_HBM_OFF].count=0;
 C(dsi_panel_set_hbm_locked(&p,true)==-EOPNOTSUPP && !p.hbm_enabled);
 for(unsigned v=0;v<4096;v++){
   p.hbm_thermal_limited=false;C(dsi_panel_hdr_brightness(&p,v)==(v>=3276));
   p.hbm_thermal_limited=true;C(!dsi_panel_hdr_brightness(&p,v));
 }
 _Static_assert(sizeof(struct kgsl_command_object)==32, "KGSL object ABI");
 for(unsigned f=0;f<=1;f++) for(unsigned n=0;n<16;n++){
   struct cmds param={.numcmds=n};compat=f;
   for(unsigned bytes=0;bytes<520;bytes++)
      C(compat_size(bytes,&param)==(f && n>1 && bytes==32*n ? 32u : bytes));
 }
 printf("PASS %u host assertions (actual driver C; synthetic transport and requests)\n",cases);
 return 0;
}
'''
with tempfile.TemporaryDirectory(prefix="renoir-driver-state-") as tmp:
    tmp=Path(tmp); c=tmp/"state.c"; exe=tmp/"state"
    c.write_text(code)
    subprocess.run(["cc","-std=c11","-Wall","-Wextra","-Werror","-fsanitize=undefined",str(c),"-o",str(exe)],check=True)
    subprocess.run([str(exe)],check=True)

