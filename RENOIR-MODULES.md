# Renoir / SM7350 driver build contract

Source attribution: the imported Xiaomi SM7325 Android 7.3 base began at 2861e15295ac2d501d8beb34acaf7f6fb04d23f0. The active recipe now targets Renoir only.
Phone-specific source reference: ianchb lineage-24.0 cf92bb447eb9f2c476957cb29c76d1cc83647cfd.
The adjacent reference checkout is for comparison, not a source of binary modules.
Use only matching Renoir boot, vendor ramdisk, module lists and device-tree artifacts.

## Build contract

Use the same target config, toolchain, generated headers and Module.symvers as the kernel.
From the port workspace, use the exact core build and isolated output directories described in [README.md](README.md). Select that core checkout with KERNEL and its output with OUT. The default vendor release directory is build-integration/release/vendor-out.

For pre-link ARM64 checks, place outputs in a separate directory and select source groups:

    VENDOR_OUT="$BI/release/vendor-objtest" bash modules/bringup/build-renoir73.sh --objects board

This checks object generation, not modpost, loadability, ABI CRCs, DT binding, firmware or hardware. Normal mode fails on a missing output/symbol file, wrong machine/vermagic, or target without MODVERSIONS. It never marks an incomplete subset as a full build. Only the complete invocation publishes manifest.json and .ko files. For selectively building groups, first build prerequisites in order (display after mm; board after display; WLAN platform after board; WLAN after platform). With no arguments all groups are ordered for you. Keep VENDOR_OUT isolated per release. Nothing installs to the phone.

## Device-specific choices

- Board modules: real K9 panel-ID selected FTS3658U/GT9897T, Xiaomi touch class, HWID, FPC1020, thermal, IR, Renoir ION and subsystem loader. The touchscreen drivers subscribe to real display events. FPC preserves the shipping Renoir IRQ/sysfs wake interface and its existing DRM-workaround mode; it does not issue a synthetic display-unblank request. QCOM protected buffers still use the kernel's real allocator. No warm-reset, partition, or security changes.
- Networking: discrete QCA6490 uses PCIe/CNSS2 with its own QMI services and qca_cld3_qca6490.ko; not an onboard WCN6750/ICNSS2 WLAN. Firmware BDF selection honors the DT override followed by the K9 global/Japan/default calibration logic for board-id 0xff. The ordinary SMMU translation stays on; the synchronized owner-checked threaded fault callback comes from the target kernel. No speculative hard-IRQ diagnostic doorbell is registered; ianchb's Linux 6.12 code also excludes this optional callback at that version.
- Use the Renoir legacy FastRPC vendor ABI with the new kernel's real protected-memory APIs. Bring in MMRM resource manager, Synx, and CVP from ianchb where the Redmi base lacked them. Synx uses a 7.3 inline DMA fence lock, IRQ-safe checked signalling, deferred (RCU) free, and an all-fences array. No WALT, CASS or legacy scheduler sidecars are selected.
- The accepted temporary V10 Android boot established display, camera, Wi-Fi and LDAC operation. The shipping Renoir vendor uses TFA98xx. A successful source-cleanup build still requires hardware requalification; the source branch itself is not a certified permanent image.
- Package only against the Dec23 Renoir ROM's functional module lists and verified symbols/dependencies. Never satisfy a missing 7.3 module with a 6.12 .ko or a similarly named foreign target binary. Confirm partition placement, CRCs and signing separately.

- The Dec23 network stack requests rmnet_mem/core/ctl + offload and SHS, not the other generic RMNET extensions. SHS uses the 7.3 hrtimer API; its vendor OOM callback no longer touches foreign CPUs' private core-network backlog queues. RTC6226 FM is built from Renoir source. Stock does not request the unrelated SMMU proxy.
