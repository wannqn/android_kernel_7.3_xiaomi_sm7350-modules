# Xiaomi Renoir vendor modules

Linux 7.3 vendor modules for Xiaomi Mi 11 Lite 5G (Renoir, SM7350).

## Source layout

- `renoir/`: board, touch, Bluetooth power, TFA audio, video and peripheral drivers.
- `camera-kernel/`, `audio-kernel/`, `display-drivers/`, `graphics-kernel/` and `wlan/`: Qualcomm multimedia and wireless drivers.
- `bringup/`: the Renoir vendor module build scripts.

## Build

Build the matching kernel first using its GKI configuration and the Renoir
device configuration (`arch/arm64/configs/vendor/renoir.config`).
Use the same toolchain, generated headers, kernel release and
`Module.symvers` for the vendor modules.

From this repository's top-level directory:

```sh
export KERNEL=/path/to/renoir-kernel
export OUT=/path/to/kernel-out
export VENDOR_OUT=/path/to/vendor-out
export LLVM=/path/to/clang/bin/
export PAHOLE=/path/to/pahole

bash bringup/build-renoir73.sh --list
bash bringup/build-renoir73.sh
```

A complete build places unsigned vendor modules and their manifest in
`$VENDOR_OUT/dist/`. Keep each build's output separate, and use only
matching Renoir kernel, module and device tree artifacts.

The build does not install or modify the phone.
