/* SPDX-License-Identifier: GPL-2.0-only */
#ifndef RENOIR_DISPLAY_GRAPH_H
#define RENOIR_DISPLAY_GRAPH_H
/*
 * Validate the Renoir hardware graph used by the stock 6.12 DT.
 * Evidence: ianchb DT ffb05ce6578b and wannqn early 6.18 board 837ef4a3c786.
 * Do not change OF properties or global resources. Validate the retained DT
 * graph before the display driver filters it at its own consumers.
 */
#include <linux/kernel.h>
#include <linux/of.h>
#include <linux/string.h>
#include <linux/errno.h>
#include <linux/printk.h>

#define RENOIR_GRAPH_MODEL   "Renoir based on Qualcomm Technologies, Inc SM7350"
#define RENOIR_GRAPH_MDP     "/soc/qcom,mdss_mdp@ae00000"
#define RENOIR_GRAPH_PRIMARY "/soc/qcom,dsi-display-primary"
#define RENOIR_GRAPH_SECOND  "/soc/qcom,dsi-display-secondary"
#define RENOIR_GRAPH_DP      "/soc/qcom,dp_display@ae90000"
#define RENOIR_GRAPH_CTRL0   "/soc/qcom,mdss_dsi_ctrl0@ae94000"
#define RENOIR_GRAPH_CTRL1   "/soc/qcom,mdss_dsi_ctrl1@ae96000"
#define RENOIR_GRAPH_PHY0    "/soc/qcom,mdss_dsi_phy0@ae94900"
#define RENOIR_GRAPH_PHY1    "/soc/qcom,mdss_dsi_phy1@ae96900"
#define RENOIR_GRAPH_DISPCC  "/soc/clock-controller@af00000"
#define RENOIR_GRAPH_TLMM    "/soc/pinctrl@f000000"
#define RENOIR_GRAPH_SMMU    "/soc/apps-smmu@15000000"
#define RENOIR_GRAPH_NS      "/soc/qcom,smmu_sde_unsec_cb"
#define RENOIR_GRAPH_SEC     "/soc/qcom,smmu_sde_sec_cb"
#define RENOIR_GRAPH_WB      "/soc/qcom,wb-display@0"
#define RENOIR_GRAPH_RSCC    "/soc/qcom,sde_rscc"
#define RENOIR_GRAPH_RPMH    "/soc/rsc@af20000/drv@0/sde_rsc_rpmh"
#define RENOIR_GRAPH_PANEL(x) RENOIR_GRAPH_MDP "/qcom,mdss_dsi_k9_" x "_dsc_cmd"

static const char * const renoir_graph_connectors[] = {
	RENOIR_GRAPH_NS, RENOIR_GRAPH_SEC, RENOIR_GRAPH_DP, RENOIR_GRAPH_WB,
	RENOIR_GRAPH_PRIMARY, RENOIR_GRAPH_SECOND, RENOIR_GRAPH_RSCC,
};

static const char * const renoir_graph_panels[] = {
	RENOIR_GRAPH_PANEL("36_02_0a"), RENOIR_GRAPH_PANEL("36_02_0a_mp"),
	RENOIR_GRAPH_PANEL("36_02_0a_p1"), RENOIR_GRAPH_PANEL("36_02_0a_p2"),
	RENOIR_GRAPH_PANEL("42_02_0b_mp"),
};
static const char * const renoir_graph_panel_names[] = {
	"xiaomi 36 02 0a cmd mode dsc dsi panel",
	"xiaomi 36 02 0a mp cmd mode dsc dsi panel",
	"xiaomi 36 02 0a p1 cmd mode dsc dsi panel",
	"xiaomi 36 02 0a p2 cmd mode dsc dsi panel",
	"xiaomi 42 02 0b mp cmd mode dsc dsi panel",
};

static inline bool renoir_display_node_is(const struct device_node *np,
				      const char *path)
{
	struct device_node *expected = of_find_node_by_path(path);
	bool ok = np && np == expected;

	of_node_put(expected);
	return ok;
}
static inline bool renoir_graph_bytes(const struct device_node *np, const char *name,
			       const void *want, size_t n)
{
	int length = -1;
	const void *p = of_get_property(np, name, &length);

	return p && length >= 0 && (size_t)length == n && !memcmp(p, want, n);
}
#define RENOIR_GRAPH_STRING(np, prop, str) renoir_graph_bytes((np), (prop), (str), sizeof(str))
/* Log a property name and exact DT path, not arbitrary property contents. */
static inline bool renoir_graph_bad(const char *path, const char *property)
{
	pr_err("renoir-display: DT predicate failed: %s %s\n", path, property);
	return false;
}
static inline bool renoir_graph_u32s(const struct device_node *np, const char *name,
			      const u32 *want, size_t n)
{
	const __be32 *p;
	int length = -1;
	size_t i;

	p = of_get_property(np, name, &length);
	if (!p || length < 0 || (size_t)length != n * sizeof(*p))
		return false;
	for (i = 0; i < n; i++)
		if (be32_to_cpu(p[i]) != want[i])
			return false;
	return true;
}
static inline bool renoir_graph_u32(const struct device_node *np, const char *prop, u32 x)
{
	return renoir_graph_u32s(np, prop, &x, 1);
}
static inline bool renoir_graph_phandle(const char *path, u32 *out)
{
	struct device_node *np = of_find_node_by_path(path);
	/* This helper examines identity only. Required *active* providers
	 * are checked separately. Skipped DP/secondary/PHY1 may be disabled
	 * by the bootloader without changing their stock phandles.
	 */
	bool ok = np && np->phandle;

	if (ok)
		*out = np->phandle;
	of_node_put(np);
	return ok || renoir_graph_bad(path, "phandle");
}
static inline bool renoir_graph_routes(const struct device_node *np, const char *prop,
			       const char * const *paths, size_t n)
{
	u32 expect[ARRAY_SIZE(renoir_graph_connectors)];
	size_t i;

	if (n > ARRAY_SIZE(expect))
		return false;
	for (i = 0; i < n; i++)
		if (!renoir_graph_phandle(paths[i], &expect[i]))
			return false;
	return renoir_graph_u32s(np, prop, expect, n);
}
static inline bool renoir_display_connector_keep(unsigned int idx)
{
	/* Preserve order, including secure and nonsecure IOMMU clients. */
	return idx < ARRAY_SIZE(renoir_graph_connectors) && idx != 2 && idx != 5;
}
static inline int renoir_display_panel_validate(const struct device_node *np)
{
	unsigned int i;

	if (!np) {
		renoir_graph_bad(RENOIR_GRAPH_MDP, "selected K9 node missing");
		return -ENODEV;
	}
	for (i = 0; i < ARRAY_SIZE(renoir_graph_panels); i++) {
		const char *name = renoir_graph_panel_names[i];
		const char *path = renoir_graph_panels[i];

		if (!renoir_display_node_is(np, path))
			continue;
		if (!of_device_is_available(np)) {
			renoir_graph_bad(path, "status");
			return -ENODEV;
		}
		if (!renoir_graph_bytes(np, "qcom,mdss-dsi-panel-name", name, strlen(name)+1)) {
			renoir_graph_bad(path, "qcom,mdss-dsi-panel-name");
			return -EINVAL;
		}
		if (!RENOIR_GRAPH_STRING(np, "qcom,mdss-dsi-panel-type", "dsi_cmd_mode")) {
			renoir_graph_bad(path, "qcom,mdss-dsi-panel-type");
			return -EINVAL;
		}
		if (!RENOIR_GRAPH_STRING(np, "qcom,dsi-select-clocks", "pll_byte_clk0\0pll_dsi_clk0")) {
			renoir_graph_bad(path, "qcom,dsi-select-clocks");
			return -EINVAL;
		}
		if (!renoir_graph_u32(np, "qcom,dsi-ctrl-num", 0)) {
			renoir_graph_bad(path, "qcom,dsi-ctrl-num");
			return -EINVAL;
		}
		if (!renoir_graph_u32(np, "qcom,dsi-phy-num", 0)) {
			renoir_graph_bad(path, "qcom,dsi-phy-num");
			return -EINVAL;
		}
		return 0;
	}
	renoir_graph_bad(RENOIR_GRAPH_MDP, "selected panel is not an exact Renoir K9 node");
	return -ENODEV;
}
static inline bool renoir_graph_root_validate(const struct device_node *np)
{
	static const u32 soc[] = {450, 0x10000}, base[] = {0, 0},
		board[] = {34, 0}, xiaomi[] = {6, 0};

	/* V3 handset model and exact MSM ID were actually observed.
	 * Runtime overlay selector metadata is not a binding contract: it
	 * may retain base IDs, selected board IDs, or be removed. A present
	 * ID must still agree with the known Renoir base/overlay. Mandatory
	 * model, SoC, selected K9 and full live resource graph prove identity
	 * together; never accept a generic Shima model on its own.
	 */
	if (!np || !RENOIR_GRAPH_STRING(np, "model", RENOIR_GRAPH_MODEL))
		return renoir_graph_bad("/", "model");
	if (!renoir_graph_u32s(np, "qcom,msm-id", soc, ARRAY_SIZE(soc)))
		return renoir_graph_bad("/", "qcom,msm-id");
	if (!of_device_is_compatible(np, "qcom,shima"))
		return renoir_graph_bad("/", "compatible");
	if (of_find_property(np, "qcom,board-id", NULL) &&
	    !renoir_graph_u32s(np, "qcom,board-id", base, ARRAY_SIZE(base)) &&
	    !renoir_graph_u32s(np, "qcom,board-id", board, ARRAY_SIZE(board)))
		return renoir_graph_bad("/", "qcom,board-id");
	if (of_find_property(np, "xiaomi,board-id", NULL) &&
	    !renoir_graph_u32s(np, "xiaomi,board-id", xiaomi, ARRAY_SIZE(xiaomi)))
		return renoir_graph_bad("/", "xiaomi,board-id");
	return true;
}
static inline bool renoir_graph_required_node(const char *path, const char *compat,
				      int index, bool active)
{
	struct device_node *np = of_find_node_by_path(path);
	bool ok = true;

	if (!np || !of_device_is_compatible(np, compat))
		ok = renoir_graph_bad(path, "compatible");
	else if (active && !of_device_is_available(np))
		ok = renoir_graph_bad(path, "status");
	else if (index >= 0 && !renoir_graph_u32(np, "cell-index", index))
		ok = renoir_graph_bad(path, "cell-index");
	of_node_put(np);
	return ok;
}
static inline bool renoir_graph_dsi_graph(void)
{
	static const char * const ctrls[] = {RENOIR_GRAPH_CTRL0, RENOIR_GRAPH_CTRL1};
	static const char * const phys[] = {RENOIR_GRAPH_PHY0, RENOIR_GRAPH_PHY1};
	static const char clknames[] = "pll_byte_clk0\0pll_dsi_clk0\0"
		"pll_byte_clk1\0pll_dsi_clk1\0mdp_core_clk";
	struct device_node *np = of_find_node_by_path(RENOIR_GRAPH_PRIMARY);
	u32 p0, p1, cc, tlmm, clocks[10], te[3];
	bool ok = false;

	if (!np || !of_device_is_available(np)) {
		renoir_graph_bad(RENOIR_GRAPH_PRIMARY, "status");
		goto out;
	}
	if (!of_device_is_compatible(np, "qcom,dsi-display")) {
		renoir_graph_bad(RENOIR_GRAPH_PRIMARY, "compatible");
		goto out;
	}
	if (!RENOIR_GRAPH_STRING(np, "label", "primary")) {
		renoir_graph_bad(RENOIR_GRAPH_PRIMARY, "label");
		goto out;
	}
	if (!renoir_graph_routes(np, "qcom,dsi-ctrl", ctrls, ARRAY_SIZE(ctrls))) {
		renoir_graph_bad(RENOIR_GRAPH_PRIMARY, "qcom,dsi-ctrl");
		goto out;
	}
	if (!renoir_graph_routes(np, "qcom,dsi-phy", phys, ARRAY_SIZE(phys))) {
		renoir_graph_bad(RENOIR_GRAPH_PRIMARY, "qcom,dsi-phy");
		goto out;
	}
	if (!renoir_graph_bytes(np, "clock-names", clknames, sizeof(clknames))) {
		renoir_graph_bad(RENOIR_GRAPH_PRIMARY, "clock-names");
		goto out;
	}
	if (!renoir_graph_phandle(RENOIR_GRAPH_PHY0, &p0) ||
	    !renoir_graph_phandle(RENOIR_GRAPH_PHY1, &p1) ||
	    !renoir_graph_phandle(RENOIR_GRAPH_DISPCC, &cc) ||
	    !renoir_graph_phandle(RENOIR_GRAPH_TLMM, &tlmm))
		goto out;
	clocks[0] = p0; clocks[1] = 0;
	clocks[2] = p0; clocks[3] = 1;
	clocks[4] = p1; clocks[5] = 2;
	clocks[6] = p1; clocks[7] = 3;
	clocks[8] = cc; clocks[9] = 25;
	te[0] = tlmm; te[1] = 82; te[2] = 0;
	if (!renoir_graph_u32s(np, "clocks", clocks, ARRAY_SIZE(clocks))) {
		renoir_graph_bad(RENOIR_GRAPH_PRIMARY, "clocks");
		goto out;
	}
	if (!renoir_graph_u32s(np, "qcom,platform-te-gpio", te, ARRAY_SIZE(te))) {
		renoir_graph_bad(RENOIR_GRAPH_PRIMARY, "qcom,platform-te-gpio");
		goto out;
	}
	if (!renoir_graph_u32(np, "qcom,panel-te-source", 0)) {
		renoir_graph_bad(RENOIR_GRAPH_PRIMARY, "qcom,panel-te-source");
		goto out;
	}
	/* Default panel is not used: an explicit bootloader K9 is required
	 * and checked at init + at actual bind. Secondary is not initialized
	 * by the display driver; its separate route properties are unused.
	 */
	ok = true;
out:
	of_node_put(np);
	return ok;
}
static inline bool renoir_graph_smmu_graph(void)
{
	struct device_node *ns = of_find_node_by_path(RENOIR_GRAPH_NS);
	struct device_node *sec = of_find_node_by_path(RENOIR_GRAPH_SEC);
	u32 smmu, n[3], s[6];
	bool ok = false;

	if (!ns || !sec || !renoir_graph_phandle(RENOIR_GRAPH_SMMU, &smmu))
		goto out;
	n[0] = smmu; n[1] = 0x800; n[2] = 0x402;
	s[0] = smmu; s[1] = 0x801; s[2] = 0;
	s[3] = smmu; s[4] = 0xc01; s[5] = 0;
	if (!renoir_graph_u32s(ns, "iommus", n, ARRAY_SIZE(n)))
		renoir_graph_bad(RENOIR_GRAPH_NS, "iommus");
	else if (!of_find_property(ns, "qcom,iommu-earlymap", NULL))
		renoir_graph_bad(RENOIR_GRAPH_NS, "qcom,iommu-earlymap");
	else if (!renoir_graph_u32s(sec, "iommus", s, ARRAY_SIZE(s)))
		renoir_graph_bad(RENOIR_GRAPH_SEC, "iommus");
	else if (!renoir_graph_u32(sec, "qcom,iommu-vmid", 10))
		renoir_graph_bad(RENOIR_GRAPH_SEC, "qcom,iommu-vmid");
	else
		ok = true;
out:
	of_node_put(ns);
	of_node_put(sec);
	return ok;
}
static inline int renoir_display_graph_validate(const struct device_node *selected)
{
	struct device_node *root = of_find_node_by_path("/");
	struct device_node *mdp = of_find_node_by_path(RENOIR_GRAPH_MDP);
	int ret = -ENODEV;

	if (!renoir_graph_root_validate(root))
		goto out;
	ret = -EINVAL;
	if (!mdp || !of_device_is_available(mdp)) {
		renoir_graph_bad(RENOIR_GRAPH_MDP, "status");
		goto out;
	}
	if (!of_device_is_compatible(mdp, "qcom,sde-kms")) {
		renoir_graph_bad(RENOIR_GRAPH_MDP, "compatible");
		goto out;
	}
	if (!renoir_graph_routes(mdp, "connectors", renoir_graph_connectors,
			 ARRAY_SIZE(renoir_graph_connectors))) {
		renoir_graph_bad(RENOIR_GRAPH_MDP, "connectors");
		goto out;
	}
	if (!renoir_graph_required_node(RENOIR_GRAPH_NS, "qcom,smmu_sde_unsec", -1, true) ||
	    !renoir_graph_required_node(RENOIR_GRAPH_SEC, "qcom,smmu_sde_sec", -1, true) ||
	    !renoir_graph_required_node(RENOIR_GRAPH_WB, "qcom,wb-display", 0, true) ||
	    !renoir_graph_required_node(RENOIR_GRAPH_DP, "qcom,dp-display", 0, false) ||
	    !renoir_graph_required_node(RENOIR_GRAPH_SECOND, "qcom,dsi-display", -1, false) ||
	    !renoir_graph_required_node(RENOIR_GRAPH_RSCC, "qcom,sde-rsc", 0, true) ||
	    !renoir_graph_required_node(RENOIR_GRAPH_RPMH, "qcom,sde-rsc-rpmh", 0, true) ||
	    !renoir_graph_required_node(RENOIR_GRAPH_CTRL0, "qcom,dsi-ctrl-hw-v2.4", 0, true) ||
	    !renoir_graph_required_node(RENOIR_GRAPH_CTRL1, "qcom,dsi-ctrl-hw-v2.4", 1, false) ||
	    !renoir_graph_required_node(RENOIR_GRAPH_PHY0, "qcom,dsi-phy-v4.2", 0, true) ||
	    !renoir_graph_required_node(RENOIR_GRAPH_PHY1, "qcom,dsi-phy-v4.2", 1, false) ||
	    !renoir_graph_required_node(RENOIR_GRAPH_DISPCC, "qcom,shima-dispcc", -1, true) ||
	    !renoir_graph_required_node(RENOIR_GRAPH_TLMM, "qcom,shima-pinctrl", -1, true) ||
	    !renoir_graph_required_node(RENOIR_GRAPH_SMMU, "qcom,qsmmu-v500", -1, true) ||
	    !renoir_graph_dsi_graph() || !renoir_graph_smmu_graph())
		goto out;
	ret = renoir_display_panel_validate(selected);
out:
	of_node_put(root);
	of_node_put(mdp);
	return ret;
}

#endif
