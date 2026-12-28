# Renoir: offline display/GPU validation

Target: Xiaomi Renoir/K9, SM7350 (Shima). This is the Redwood 7.3 Qualcomm display/KGSL driver, not a 6.12 binary or a substitute driver from another SoC. Reference: ianchb modules cf92bb447e. Renoir-specific changes follow the hardware/ABI adaptations in 5078c82b, 788bc853, 681930d3, 9ddeccbd, 6a579795 and 17be2b05; the interfaces being called are the 7.3 ones.

* Let the firmware-selected K9 panel choose its command sets and timing. All five assemblies have 1080×2400 DSC 1080×12, 60/90 Hz. Doze, HBM (default off), FPS/DPMS events, the backlight notification and mi_display sysfs are implemented in the same msm_drm module. HDR-HBM is refused without a thermal clearance or sufficient brightness. Do not add a second HyperOS mi_disp module. Do not force a panel model on the command line.
* Select the existing Shima SDE 6.7, DSI host 2.4/PHY 4.2 and qcom,adreno-gpu-a660-shima KGSL profile (0x06060010, not A642L). The firmware must provide the matching A660 SQE/GMU/microcode. The 7.3 display MMU path already maps the actual splash before enabling stage 1 when qcom,iommu-earlymap is present. Neither a global SMMU reset nor a bypass of secure domains was introduced.
* The 32-bit KGSL legacy ABI repair only normalizes the *exact* total byte count for a list with more than one command; it does not relax the native ABI or arbitrary sizes. Shima linear Venus NV12 stride and luma rows align to 512; chroma rows align to 256.

Run from the port project after building the target and 6.12 reference DTBs with the DT integration utility:

    python3 modules/display-drivers/tests/renoir/verify_port.py .
    python3 modules/display-drivers/tests/renoir/verify_state.py .

The first check reads both *binary merged* DTBs, compares real K9 timing/control properties and command bytes, decodes every DSI packet, verifies the MDSS nonsecure SID/mask and GPU chip ID, and compiles/runs both native Venus headers. The second compiles the actual changed driver functions with instrumented synthetic operations for doze, HBM, brightness and KGSL legacy size handling. Neither test exercises physical hardware.

Build exactly once against the same kernel headers, config and Module.symvers as Image, including the exported display notifier for GT9897T, Focaltech3658U, FPC1020 and thermal modules. Standalone .o checks do not replace a complete vendor modpost, matching firmware/DLKM packaging, or a real Android boot.
