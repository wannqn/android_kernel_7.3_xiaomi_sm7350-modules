#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Compile the public ABI on arm32/arm64 and execute actual encoder functions against a recording HFI transport (no phone)."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess as sp
import tempfile

A=Path(__file__).resolve().parents[2]
TOP=A.parents[2]
B=TOP/'ref-modules/qcom/opensource/video-driver/legacy'
D=A/'msm/vidc'
CC=shutil.which('clang')
EXTRACT=shutil.which('llvm-objcopy')
def run(args, **kw): return sp.check_output([str(x) for x in args], **kw)
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def decl(file, label):
    s=(D/file).read_text()
    start=s.index(label)
    body=s.index('{',start)
    depth=1
    for i in range(body+1,len(s)):
        if s[i]=='{': depth+=1
        if s[i]=='}':
            depth-=1
            if not depth: return s[start:i+1]
    raise ValueError(label)

ABI = r'''
#include <linux/types.h>
#include <linux/v4l2-controls.h>
#include "vidc/media/msm_vidc_utils.h"
_Static_assert(V4L2_CTRL_CLASS_MPEG == V4L2_CTRL_CLASS_CODEC, "class");
_Static_assert(V4L2_CID_MPEG_VIDC_VENC_COMPLEXITY == (V4L2_CTRL_CLASS_CODEC|0x2000)+137, "control");
_Static_assert(sizeof(struct msm_vidc_input_crop_payload) == 28, "crop");
_Static_assert(sizeof(struct msm_vidc_extradata_index) == 32, "index");
_Static_assert(__builtin_offsetof(struct msm_vidc_extradata_index, input_crop) == 4,"union offset");
__attribute__((section(".abi"),used,aligned(4)))
const struct { unsigned controls[9]; struct msm_vidc_extradata_index sample; } fixture = {
  {EXTRADATA_ENC_INPUT_CROP, MSM_VIDC_EXTRADATA_INPUT_CROP,
   V4L2_CID_MPEG_VIDC_VENC_COMPLEXITY, MSM_VIDC_CROP_LEFT, MSM_VIDC_CROP_TOP,
   MSM_VIDC_CROP_WIDTH,MSM_VIDC_CROP_HEIGHT,sizeof(struct msm_vidc_input_crop_payload),
   sizeof(struct msm_vidc_extradata_index)},
  {MSM_VIDC_EXTRADATA_INPUT_CROP,.input_crop={28,1,0,2,4,1080,1920}}
};
'''
preamble = r'''
#include <stdint.h>
#include <stdbool.h>
#include <string.h>
#include <errno.h>
#include <assert.h>
#include <stdio.h>
#include <linux/videodev2.h>
#include "vidc/media/msm_vidc_utils.h"
typedef uint32_t u32;
#define s_vpr_h(...) ((void)0)
#define s_vpr_l(...) ((void)0)
#define s_vpr_e(...) ((void)0)
#define INPUT_PORT 0
#define OUTPUT_PORT 1
#define SZ_4K 4096
#define ALIGN(x,s) (((x)+(s)-1)&~((s)-1))
#define VIDC_LOW_POWER 8
#define MSM_VIDC_ENCODER 1
struct v4l2_ctrl {int val;};
struct hfi_device {int dummy;};
struct core {struct hfi_device *device;};
struct msm_vidc_inst {struct core *core; void *session; u32 sid; int session_type; int flags; bool rt; struct v4l2_ctrl *ctrl; struct {u32 extradata_ctrls;} prop; struct {struct v4l2_format v4l2_fmt;} fmts[2];};
#define get_v4l2_codec(i) V4L2_PIX_FMT_HEVC
#define get_ctrl(i,c) ((c)==V4L2_CID_MPEG_VIDC_VENC_COMPLEXITY?(i)->ctrl:NULL)
#define is_realtime_session(i) ((i)->rt)
static int msm_vidc_cvp_usage=1;
static int msm_comm_set_extradata(struct msm_vidc_inst *i,u32 id,u32 on){(void)i;(void)id;(void)on;return 0;}
static _Alignas(8) unsigned char msg[64];
static int calls, fail_send;
int create_pkt_cmd_session_set_property(struct hfi_cmd_session_set_property_packet *,u32,u32,void *,u32);
static int sendprop(const void *session, u32 id, void *p,u32 n) {
    struct msm_vidc_inst *inst=(struct msm_vidc_inst *)session;
    ++calls;
    if(fail_send) return -EIO;
    memset(msg,0,sizeof(msg));
    return create_pkt_cmd_session_set_property((void*)msg,inst->sid,id,p,n);
}
#define call_hfi_op(h,op,s,id,p,n) ((void)(h),sendprop((s),(id),(p),(n)))
'''
main=r'''
int main(void) {
    struct v4l2_ctrl c={100};
    struct hfi_device h={0}; struct core core={&h}; struct msm_vidc_inst i={0};
    i.core=&core;i.session=&i;i.ctrl=&c;i.sid=0x728;i.session_type=MSM_VIDC_ENCODER;
    i.prop.extradata_ctrls=EXTRADATA_ENC_INPUT_CROP;
    assert(msm_venc_set_extradata(&i)==0 && calls==1);
    uint32_t crop[]={28,0x11001,0x728,1,0x201006,1,0x0700000e};
    assert(!memcmp(msg,crop,sizeof(crop)));
    fail_send=1;assert(msm_venc_set_extradata(&i)==-EIO);fail_send=0;
    /* Include combinations where the indexed crop record crosses a page. */
    int sizes=0,borders=0;
    for(unsigned w=128;w<=4096;w+=128) for(unsigned h=32;h<=2160;h+=16)
      for(unsigned hevc=0;hevc<2;hevc++) for(unsigned flags=0;flags<8;flags++) {
        i.fmts[INPUT_PORT].v4l2_fmt.fmt.pix_mp.width=w;
        i.fmts[INPUT_PORT].v4l2_fmt.fmt.pix_mp.height=h;
        i.fmts[OUTPUT_PORT].v4l2_fmt.fmt.pix_mp.pixelformat=hevc?V4L2_PIX_FMT_HEVC:V4L2_PIX_FMT_H264;
        i.prop.extradata_ctrls=((flags&1)?EXTRADATA_ENC_INPUT_ROI:0)|((flags&2)?EXTRADATA_ENC_INPUT_HDR10PLUS:0)|((flags&4)?EXTRADATA_ENC_INPUT_CROP:0);
        unsigned roi=ALIGN(w/(hevc?32:16),8)*(h/(hevc?32:16))*2;
        unsigned before=1024+2*24+((flags&1)?(roi+24):0)+((flags&2)?(1024+24):0);
        unsigned expected=ALIGN(before+((flags&4)?56:0),4096);
        assert(msm_vidc_calculate_enc_input_extra_size(&i)==expected);
        if ((flags&4)&&expected>ALIGN(before,4096)) borders++;
        sizes++;
      }
    assert(borders>0);
    int cases=0;
    for(int rt=0;rt<=1;rt++) for(int in=0;in<=1;in++)
      for(int val=0;val<=100;val++) {
         i.rt=rt;c.val=val;i.flags=0x40;int prev=calls;
         assert(msm_vidc_power_save_mode_enable(&i,in)==0 && calls==prev+1);
         u32 expect=in||(!rt&&!val);
         u32 packet[]={24,0x11001,0x728,1,0x0200600e,expect?2:1};
         assert(!memcmp(msg,packet,sizeof(packet)));assert(i.flags==(0x40|(expect?VIDC_LOW_POWER:0)));
         cases++;
      }
    i.ctrl=NULL;i.flags=0x40;
    assert(!msm_vidc_power_save_mode_enable(&i,false)&&i.flags==0x40);
    fail_send=1;assert(msm_vidc_power_save_mode_enable(&i,true)==-EIO&&i.flags==0x40);
    i.session_type=0;int prev=calls; assert(!msm_vidc_power_save_mode_enable(&i,true)&&calls==prev);
    printf("crop HFI wire packet + failure; %d complexity decisions + NULL/error/decoder; %d plane sizes (%d crop page transitions) ok\n",cases,sizes,borders);
    return 0;
}
'''
def macros(names):
    pool={}
    for f in D.glob('*.h'):
        s=f.read_text().replace('\\\n',' ')
        pool.update(dict(re.findall(r'^\s*#define[ \t]+(HFI_[A-Za-z0-9_]+)[ \t]+([^\n]+)',s,re.M)))
    res={}
    def add(k):
        if k in res:return
        for x in re.findall(r'\bHFI_[A-Za-z0-9_]+\b',pool[k]):add(x)
        res[k]=pool[k]
    for n in names:add(n)
    return '\n'.join('#define '+k+' '+v for k,v in res.items())
def mainfn(args):
    assert sha(A/'include/uapi/vidc/media/msm_vidc_utils.h')==sha(B/'include/uapi/vidc/media/msm_vidc_utils.h')
    assert sha(A/'include/uapi/vidc/media/msm_media_info.h')==sha(B/'include/uapi/vidc/media/msm_media_info.h')
    result={}
    with tempfile.TemporaryDirectory() as temp:
        t=Path(temp);abi=t/'abi.c';abi.write_text(ABI); blobs=[]
        for arch in ('armv7a-linux-gnueabi','aarch64-linux-gnu'):
            for root in (A,B):
                run([CC,'-target',arch,'-std=gnu11','-D__EXPORTED_HEADERS__','-ffreestanding','-I',TOP/'kernel/include/uapi','-isystem','/usr/include','-I',root/'include/uapi','-c',abi,'-o',t/'abi.o'])
                run([EXTRACT,'-O','binary','--only-section=.abi',t/'abi.o',t/'abi.bin']);blobs.append((t/'abi.bin').read_bytes())
        assert len(set(blobs))==1
        assert struct.unpack('<17I',blobs[0])==(64,0x0700000e,0x992089,6,7,8,9,28,32,0x0700000e,28,1,0,2,4,1080,1920)
        result['cross_abi_fixture_sha256']=hashlib.sha256(blobs[0]).hexdigest()
        names='HFI_PROPERTY_PARAM_INDEX_EXTRADATA HFI_PROPERTY_CONFIG_VENC_PERF_MODE HFI_VENC_PERFMODE_POWER_SAVE HFI_VENC_PERFMODE_MAX_QUALITY HFI_CMD_SESSION_SET_PROPERTY HFI_PROPERTY_PARAM_VENC_LTR_INFO HFI_PROPERTY_PARAM_VENC_ROI_QP_EXTRADATA HFI_PROPERTY_PARAM_VENC_HDR10PLUS_METADATA_EXTRADATA HFI_PROPERTY_PARAM_VENC_FRAME_QP_EXTRADATA'.split()
        structs=decl('vidc_hfi.h','struct hfi_index_extradata_config {')+';\n'+decl('vidc_hfi_helper.h','struct hfi_cmd_session_set_property_packet {')+';\n'
        s=preamble.replace('int create_pkt_cmd_session_set_property(',structs+'int create_pkt_cmd_session_set_property(')
        s+='\n'+macros(names)+'\n'
        calc='msm_vidc_buffer_calculations.c'
        s+=re.search(r'^#define HDR10PLUS_PAYLOAD_SIZE .+$',(D/calc).read_text(),re.M)[0]+'\n'
        s+=decl(calc,'static inline u32 ROI_EXTRADATA_SIZE(')+'\n'
        s+=decl(calc,'u32 msm_vidc_calculate_enc_input_extra_size(')+'\n'
        for f,label in [('hfi_packetization.c','int create_pkt_cmd_session_set_property('),('msm_vidc_common.c','int msm_comm_set_index_extradata('),('msm_venc.c','int msm_venc_set_extradata('),('msm_vidc_clocks.c','static inline int msm_vidc_power_save_mode_enable(')]:
            s+=decl(f,label)+'\n'
        (t/'h.c').write_text(s+main)
        run([os.environ.get('HOSTCC','cc'),'-std=gnu11','-I',A/'include/uapi',t/'h.c','-o',t/'h'])
        result['host_transport']=run([t/'h'],text=True).strip()
        smem='msm_smem.c'
        vfw='vidc_612.c'
        src='\n'.join(decl(smem,label) for label in ('static int msm_smem_buffer_vmid(', 'static const char *msm_smem_heap_for_vmid(', 'static struct dma_buf *msm_smem_heap_alloc(', 'int msm_smem_memory_prefetch(', 'int msm_smem_memory_drain('))
        src+='\n'+decl(vfw,'struct vidc_fw {')+';\n'
        src+=re.search(r'^#define VIDC_PAS_ID.+$',(D/'vidc_612.h').read_text(),re.M)[0]+'\n'
        src+='\n'.join(decl(vfw,label) for label in ('static bool msm_vidc_valid_mdt(', 'void *vidc_fw_load(', 'void vidc_fw_unload('))
        (t/'services.c').write_text((Path(__file__).with_name('services.inc').read_text()).replace('/* PRODUCTION */',src))
        run([os.environ.get('HOSTCC','cc'),'-std=gnu11',t/'services.c','-o',t/'services'])
        result['host_services']=run([t/'services'],text=True).strip()
    if args.object:
        d=args.object.read_bytes();assert d[:6]==b'\x7fELF\x02\x01' and int.from_bytes(d[18:20],'little')==183
        assert b'Encoder complexity\x00' in d and b'qcom,shima-vidc\x00' in d
        imports={line.split()[-1] for line in run(['llvm-nm','-u',args.object],text=True).splitlines() if line.strip()}
        stock={'mem_buf_dma_buf_copy_vmperm','qcom_secure_system_heap_drain','qcom_mdt_get_size','qcom_mdt_load','pm_stay_awake','pm_relax','qcom_scm_pas_auth_and_reset','qcom_scm_pas_shutdown'}
        assert stock <= imports, stock-imports
        result['checked_service_imports']=sorted(stock)
        result.update(aarch64_object_bytes=len(d),aarch64_object_sha256=sha(args.object))
    print(json.dumps(result,indent=2))
p=argparse.ArgumentParser();p.add_argument('--object',type=Path);mainfn(p.parse_args())
