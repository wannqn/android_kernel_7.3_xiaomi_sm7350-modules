# Renoir camera (SM7350 / K9)
Build the dedicated Shima target, not the donor Kbuild.redwood. From the port root:
```sh
. build-integration/env.sh
VENDOR_OUT="$BI/vendor-objtest/staged" modules/bringup/build-renoir73.sh --objects camera
python3 modules/camera-kernel/tests/renoir/verify.py
```
The shipping entry point compiles Synx before camera and supplies its Module.symvers; all camera code is in one camera.ko. Headers in this target use the K9 packet layout; stock binaries already implement that layout. An OIS layout is tested, not an OIS device: the actual Renoir DT wires no OIS. There is no LRME DT node; the DDK still includes the LRME component on lahaina (ianchb 0881f17d). The K9 does not qualify for the reference's CSI, actuator or regulator quirks for K9E, K11, J18, K2, K8 or K3S, so do not apply those high-speed overrides to it.

**Production adaptations.** Real Shima protected CMA allocations use CAMERA and optional CDSP ownership (ianchb ed01e6a5). Private IOVAs of cached Qualcomm system-heap buffers are snooped on the DT-designated banks (fef45046). The SMMU component now owns its own bind/unbind table and leaves DMA parameters owned by the core; the new provider registers and synchronously drains its threaded fault handler. Sensor PHY/secure SCM, flash, and the Synx external fence backend are built in the actual target, not stubs.

**Verification.** compare compiled ARM64 sizes and alignments of all 183 structures common to 17 camera UAPI headers plus selected member offsets and ioctl values. Verify four CCI/sensor/PHY links and partners by phandle in the merged DT (three physical flash endpoints, not a flash per sensor), counts for the ISP/ICP/JPEG graph, and the imported provider signatures by name in camera.o. stock-camera.json records only module metadata and sensor library names from the matching Dec23 OTA; the verification did not use prebuilt module code. The stock prebuilt references hwid because that build also includes board-specific branches for different products. These do not run on K9.

This is not a device test or a general Android HAL certification. Sensor probe/calibration, live protected frames, clock/power/thermal behaviour, ISP firmware, focus and flash have not been exercised on the handset. The final module link, CRC and external dependency closure use the shared integrated build; no image has been flashed by this task.
