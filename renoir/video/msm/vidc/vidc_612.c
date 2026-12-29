// SPDX-License-Identifier: GPL-2.0-only
/*
 * See vidc_612.h.
 */
#include <linux/device.h>
#include <linux/elf.h>
#include <linux/err.h>
#include <linux/pm_wakeup.h>
#include <linux/firmware.h>
#include <linux/io.h>
#include <linux/of.h>
#include <linux/of_reserved_mem.h>
#include <linux/slab.h>
#include <linux/soc/qcom/mdt_loader.h>

#include "vidc_612.h"

struct vidc_fw {
	struct device *dev;
	void *va;
	size_t size;
};

static bool msm_vidc_valid_mdt(const struct firmware *fw)
{
	const Elf32_Ehdr *ehdr;

	if (fw->size < sizeof(*ehdr))
		return false;
	ehdr = (const Elf32_Ehdr *)fw->data;

	return !memcmp(ehdr->e_ident, ELFMAG, SELFMAG) &&
		ehdr->e_ident[EI_CLASS] == ELFCLASS32 &&
		ehdr->e_ident[EI_DATA] == ELFDATA2LSB &&
		ehdr->e_phoff == sizeof(*ehdr) &&
		ehdr->e_phentsize == sizeof(Elf32_Phdr) &&
		ehdr->e_phnum <= (fw->size - sizeof(*ehdr)) / sizeof(Elf32_Phdr);
}

void *vidc_fw_load(struct device *dev, const char *fw_name)
{
	struct device_node *np;
	struct reserved_mem *rmem;
	const struct firmware *fw;
	struct vidc_fw *vfw;
	char path[64];
	phys_addr_t reloc;
	ssize_t image_size;
	int ret;

	if (!fw_name || !*fw_name ||
	    snprintf(path, sizeof(path), "%s.mdt", fw_name) >= sizeof(path))
		return ERR_PTR(-EINVAL);

	np = of_parse_phandle(dev->of_node, "memory-region", 0);
	rmem = np ? of_reserved_mem_lookup(np) : NULL;
	of_node_put(np);
	if (!rmem || !rmem->size) {
		dev_err(dev, "no memory-region for the venus firmware\n");
		return ERR_PTR(-EINVAL);
	}

	vfw = kzalloc(sizeof(*vfw), GFP_KERNEL);
	if (!vfw)
		return ERR_PTR(-ENOMEM);
	vfw->dev = dev;
	vfw->size = rmem->size;
	ret = request_firmware(&fw, path, dev);
	if (ret)
		goto free;
	if (!msm_vidc_valid_mdt(fw)) {
		ret = -EINVAL;
		goto release;
	}
	image_size = qcom_mdt_get_size(fw);
	if (image_size <= 0 || image_size > rmem->size) {
		ret = image_size < 0 ? image_size : -EINVAL;
		goto release;
	}
	vfw->va = memremap(rmem->base, rmem->size, MEMREMAP_WC);
	if (!vfw->va) {
		ret = -ENOMEM;
		goto release;
	}

	pm_stay_awake(dev);
	ret = qcom_mdt_load(dev, fw, path, VIDC_PAS_ID, vfw->va, rmem->base,
			    rmem->size, &reloc);
	if (!ret)
		ret = qcom_scm_pas_auth_and_reset(VIDC_PAS_ID);
	pm_relax(dev);
	if (ret) {
		dev_err(dev, "starting venus from %s failed: %d\n", path, ret);
		memunmap(vfw->va);
		goto release;
	}
	release_firmware(fw);
	dev_info(dev, "venus up from %s\n", path);
	return vfw;

release:
	release_firmware(fw);
free:
	kfree(vfw);
	return ERR_PTR(ret);
}

void vidc_fw_unload(void *cookie)
{
	struct vidc_fw *vfw = cookie;

	if (IS_ERR_OR_NULL(vfw))
		return;
	qcom_scm_pas_shutdown(VIDC_PAS_ID);
	memunmap(vfw->va);
	kfree(vfw);
}
