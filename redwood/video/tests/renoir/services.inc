// SPDX-License-Identifier: GPL-2.0-only
// Host fixtures for interoperation with the mem-buf, heap and PAS service APIs.
#include <assert.h>
#include <errno.h>
#include <elf.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/types.h>
#include <fcntl.h>
typedef uint32_t u32;
typedef uintptr_t phys_addr_t;
#define ARRAY_SIZE(a) (sizeof(a)/sizeof((a)[0]))
#define MEMORY_REGIONS_MAX 8
#define ERR_PTR(err) ((void *)(intptr_t)(err))
#define IS_ERR(p) ((uintptr_t)(p) >= (uintptr_t)-4095)
#define IS_ERR_OR_NULL(p) (!(p) || IS_ERR(p))
#define PTR_ERR(p) ((long)(intptr_t)(p))
#define WARN(cond, ...) (void)(cond)
#define VMID_HLOS 3
#define VMID_CP_BITSTREAM 9
#define VMID_CP_PIXEL 10
#define VMID_CP_NON_PIXEL 11
#define PERM_READ 4
#define PERM_WRITE 2
#define GFP_KERNEL 0
#define MEMREMAP_WC 1
#define dev_err(...) ((void)0)
#define dev_info(...) ((void)0)
struct dma_buf { unsigned id; };
struct dma_heap { int vmid; };
struct msm_vidc_inst { struct { unsigned num_regions; struct { size_t size;unsigned vmid; } region[MEMORY_REGIONS_MAX]; } regions; };
static int ids[3],rights[3],entries,acl_rc,frees;
static int mem_buf_dma_buf_copy_vmperm(struct dma_buf *dbuf,int **vv,int **pp,int *nn) {
  if (acl_rc) return acl_rc;
  *nn=entries;*vv=malloc(sizeof(ids));*pp=malloc(sizeof(rights));assert(*vv&&*pp);
  memcpy(*vv,ids,sizeof(ids));memcpy(*pp,rights,sizeof(rights));return 0;
}
static void kfree(void *p){free(p);frees++;}
static struct dma_heap pool;
static int found,put,pref,release,drain,fail_at;
static int allocated[8],drained[8],released[8];
static struct dma_heap *dma_heap_find(const char *n) {
  if (!strcmp(n,"qcom,secure-bitstream")) pool.vmid=9;
  else if (!strcmp(n,"qcom,secure-pixel")) pool.vmid=10;
  else if (!strcmp(n,"qcom,secure-non-pixel")) pool.vmid=11;
  else return NULL;
  found++;return &pool;
}
static void dma_heap_put(struct dma_heap *h){put++;}
static struct dma_buf *dma_heap_buffer_alloc(struct dma_heap *h,size_t s,int f,int zero) {
  struct dma_buf *b;
  assert(s==8192 && f==(O_RDWR|O_CLOEXEC) && !zero);allocated[pref++]=h->vmid;
  if (pref==fail_at) return ERR_PTR(-ENOMEM);
  b=malloc(sizeof(*b));assert(b);b->id=h->vmid; return b;
}
static void dma_buf_put(struct dma_buf *b){released[release++]=b->id;free(b);}
static int qcom_secure_system_heap_drain(struct dma_heap *h,size_t s){
  assert(s==8192);drained[drain++]=h->vmid;return drain==fail_at?-EBUSY:0;
}
struct device_node{int ref;};struct device{struct device_node *of_node;};
struct reserved_mem{size_t size;phys_addr_t base;};struct firmware{size_t size;unsigned char *data;};
struct device_node n;struct device dev={&n};struct reserved_mem mem={5<<20,0x85d00000};
struct {Elf32_Ehdr e;Elf32_Phdr p;} sample;
struct firmware fw={sizeof sample,(unsigned char *)&sample};
static int held,fwrefs,mapped,awake,mdt_calls,pas_calls,shutdowns,mdt_rc,pas_rc;
static ssize_t required=0x4000;
static void *kzalloc(size_t s,int flags){return calloc(1,s);}
static struct device_node *of_parse_phandle(struct device_node *node,const char *p,int i){
  assert(node==&n&&!strcmp(p,"memory-region")&&!i);held++;return &n;
}
static struct reserved_mem *of_reserved_mem_lookup(struct device_node *node){assert(held==1&&node==&n);return &mem;}
static void of_node_put(struct device_node *node){assert(held==1&&node==&n);held--;}
static int request_firmware(const struct firmware **f,const char *name,struct device *d){
  assert(!strcmp(name,"vpu20_2v.mdt")&&d==&dev);fwrefs++;*f=&fw;return 0;
}
static void release_firmware(const struct firmware *f){assert(fwrefs==1&&f==&fw);fwrefs--;}
static ssize_t qcom_mdt_get_size(const struct firmware *f){assert(fwrefs==1&&f==&fw);return required;}
static void *memremap(phys_addr_t b,size_t s,int type){assert(b==mem.base&&s==mem.size&&type==MEMREMAP_WC&&fwrefs);mapped++;return &mem;}
static void memunmap(void *p){assert(p==&mem&&mapped==1&&!awake);mapped--;}
static void pm_stay_awake(struct device *d){assert(!awake&&mapped&&fwrefs&&d==&dev);awake++;}
static void pm_relax(struct device *d){assert(awake==1&&d==&dev);awake--;}
static int qcom_mdt_load(struct device *d,const struct firmware *f,const char *name,int pas,void *v,phys_addr_t b,size_t s,phys_addr_t *reloc){
  assert(awake&&mapped&&fwrefs&&f==&fw&&d==&dev&&pas==9&&v==&mem&&b==mem.base&&s==mem.size);mdt_calls++;return mdt_rc;
}
static int qcom_scm_pas_auth_and_reset(int pas){assert(pas==9&&awake&&mapped&&fwrefs);pas_calls++;return pas_rc;}
static int qcom_scm_pas_shutdown(int pas){assert(pas==9&&mapped);shutdowns++;return 0;}
/* PRODUCTION */
int main(void){
  bool secure=false;struct dma_buf db={0};struct msm_vidc_inst i={0};
  ids[0]=3;rights[0]=6;entries=1;
  assert(!msm_smem_buffer_vmid(&db,-1,&secure)&&!secure);
  assert(msm_smem_buffer_vmid(&db,10,&secure)==-EACCES);
  ids[1]=10;rights[1]=6;entries=2;
  assert(!msm_smem_buffer_vmid(&db,10,&secure)&&secure);
  assert(msm_smem_buffer_vmid(&db,11,&secure)==-EACCES);
  acl_rc=-EOPNOTSUPP;assert(msm_smem_buffer_vmid(&db,-1,&secure)==-EOPNOTSUPP&&frees==8);
  i.regions.num_regions=3;for(int j=0;j<3;j++){i.regions.region[j].vmid=9+j;i.regions.region[j].size=8192;}
  assert(!msm_smem_memory_prefetch(&i)&&found==3&&put==3&&pref==3&&release==3);
  for(int j=0;j<3;j++) assert(allocated[j]==9+j && released[j]==11-j);
  assert(!msm_smem_memory_drain(&i)&&found==6&&put==6&&drain==3);
  for(int j=0;j<3;j++) assert(drained[j]==9+j);
  pref=release=0;fail_at=2;
  assert(msm_smem_memory_prefetch(&i)==-ENOMEM&&found==8&&put==8&&release==1);
  drain=0;assert(msm_smem_memory_drain(&i)==-EBUSY&&found==10&&put==10&&drain==2);
  memcpy(sample.e.e_ident,ELFMAG,SELFMAG);sample.e.e_ident[EI_CLASS]=ELFCLASS32;sample.e.e_ident[EI_DATA]=ELFDATA2LSB;
  sample.e.e_phoff=sizeof(Elf32_Ehdr);sample.e.e_phentsize=sizeof(Elf32_Phdr);sample.e.e_phnum=1;
  void *ctx=vidc_fw_load(&dev,"vpu20_2v");assert(!IS_ERR_OR_NULL(ctx)&&!awake&&!held&&!fwrefs&&mapped==1&&mdt_calls==1&&pas_calls==1);
  vidc_fw_unload(ctx);assert(shutdowns==1&&!mapped);
  required=mem.size+1;assert(PTR_ERR(vidc_fw_load(&dev,"vpu20_2v"))==-EINVAL&&!awake&&!held&&!fwrefs&&!mapped&&mdt_calls==1&&pas_calls==1);
  required=4096;mdt_rc=-EIO;
  assert(PTR_ERR(vidc_fw_load(&dev,"vpu20_2v"))==-EIO&&mdt_calls==2&&pas_calls==1&&!fwrefs&&!mapped&&!awake);
  mdt_rc=0;pas_rc=-EBUSY;
  assert(PTR_ERR(vidc_fw_load(&dev,"vpu20_2v"))==-EBUSY&&mdt_calls==3&&pas_calls==2&&!fwrefs&&!mapped&&!awake);
  puts("VMID ACL, secure pool prefetch/drain, balanced resources, MDT size and PAS9 load/auth/shutdown service contracts ok");
}
