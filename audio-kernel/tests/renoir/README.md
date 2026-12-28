# Renoir (SM7350), Redwood 7.3 audio integration

The 7.3 Lahaina techpack is retained. Hardware and user ABI were compared with
ianchb/android_kernel_xiaomi_sm7350-modules at cf92bb447eb9 (legacy Lahaina
targets; 7ee9a80d speaker calibration, e10854cb ultrasonic MI2S routes,
9f8043da headset detection order), the merged reference tree, and the Dec23
DerpFest module inventory. This is not a whole 6.12 techpack replacement.

- Stereo TFA98xx is on TERT_MI2S RX; both ASoC component/DAI names bind to the
  actual I2C devices 1-0034/1-0035. The Redmi Redwood primary-TDM AW88261 pair
  is not a Renoir machine link. The 7.3 Q6 driver supplies the TFA DSP APR
  calibration, bypass and TX APIs the external amp actually imports.
- WCD938x is SoundWire RX/TX; probe registers the codec and starts headset
  detection in card late_probe. Lahaina SoundWire slave port maps match Renoir.
- Elliptic Q6 APR command/data, controls, two hostless PCM streams, the separate
  Xiaomi IIO distance platform device and MM hardware sysfs retain the reference
  module and node naming. The Elliptic firmware ABI and Xiaomi MIUS APR are
  distinct: the donor Renoir build selects Elliptic, not the MIUS DSP parser;
  it is incorrect to invent proximity events by wiring the alternate parser.
- Android mixer paths, ACDB data, the TFA firmware container (default filename
  tfa98xx.cnt) and ADSP firmware come from the board ROM, not from Redwood.
  No replacement firmware/calibration files are provided. This source audit
  does not show that userspace loads them or that the DSP/calibration succeeds.

Run from the port workspace after building the two vendor groups on the same
ARM64 kernel out/toolchain:

    python3 modules/audio-kernel/tests/renoir/audio_contract.py . build-integration/vendor-objtest/audio-run

The script compares 32 Lahaina module names plus TFA with the stock OTA (28 in
vendor modules.load, five present in the early ramdisk), 35 sound routes and
phandle-resolved WCD/stereo TFA endpoints with ianchb's DT, and seven imported
symbols with the actual exported 7.3 ARM64 definitions. It is **not** a full
.ko/modpost/CRC gate or on-device sound/proximity test. Production .ko and
loadable dependency metadata still require the final integrated build.
