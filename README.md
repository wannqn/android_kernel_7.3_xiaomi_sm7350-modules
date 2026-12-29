# Xiaomi Renoir 7.3 vendor modules

Linux 7.3 vendor drivers for Xiaomi Mi 11 Lite 5G (Renoir / SM7350).
This repository builds only the Renoir module target in conjunction with
the matching Renoir kernel source and configuration.

The current integration preserves the hardware behavior established by the
temporary V10 Android boot, including the K9 display, camera, QCA6490 Wi-Fi,
Bluetooth LDAC and the native 7.3 scheduler. The source cleanup itself has
not yet been rebuilt into a complete phone image.

## Source layout

- `renoir/`: Renoir-specific board, Bluetooth power/SLIMbus, video, touch, TFA audio and peripheral modules.
- `camera-kernel/`, `audio-kernel/`, `display-drivers/`, `graphics-kernel/`, `wlan/`: shared Qualcomm drivers with the selected Renoir adaptations.
- Other Qualcomm driver directories: ISP, FastRPC, cellular, NFC, secure buffers, FM, MMRM, Synx and CVP support used by the target build. Shared upstream Qualcomm platform source is retained; obsolete donor-board standalone drivers, scheduler sidecars and compatibility adapters are not in this release tree.
- `bringup/`: the single Renoir module build recipe and source/object checks. No experimental Android init replacement, USB diagnostic logger, installer, or device operations.

## Build

Use the same AArch64 LLVM toolchain, kernel release, configuration and
generated `Module.symvers` that were used to build the core kernel.
The core uses its standard GKI configuration plus the one Renoir device
configuration, `arch/arm64/configs/vendor/renoir.config`.

From a workspace with both source checkouts, build the kernel first. Specify
the kernel checkout and its real output directory explicitly:

```sh
export KERNEL=/path/to/renoir-kernel
export OUT=/path/to/build-integration/release/out
export VENDOR_OUT=/path/to/build-integration/release/vendor-out
export LLVM=/path/to/clang/bin/
export PAHOLE=/path/to/pahole
bash modules/bringup/build-renoir73.sh --list
bash modules/bringup/build-renoir73.sh
```

In the local port workspace the build environment helper may be sourced
first to select the pinned toolchain. Then explicitly select the clean
`renoir-release-kernel` checkout and its `build-integration/release/out`
output (the recipe also selects that checkout by default if present). A build outside that workspace can
provide the same variables directly.

The recipe checks the prepared output source symlink, release Git stamp and
clean kernel/vendor source commits. It binds both commits to the build
cache and manifest, then refuses a different kernel ABI, wrong architecture, stale
published output directory or unresolved symbols. A full build writes a
new `dist/manifest.json` and its unsigned vendor modules. A subset build
never claims to be a complete release. Build output is separate from the
source. The legacy DISPCC, PM8008 regulator, FSA4480 and mmhardware
providers are supplied by the matching in-tree kernel build, not duplicated
here as out-of-tree candidates.

The separate Renoir device tree target produces `shima.dtb` and the
Renoir SM7350 overlay `renoir-sm7350-overlay.dtbo`. Select only those
matching Renoir artifacts.

For hardware-specific contract tests and packaging constraints, see
[RENOIR-MODULES.md](RENOIR-MODULES.md). Building modules does not install or
modify a phone.
