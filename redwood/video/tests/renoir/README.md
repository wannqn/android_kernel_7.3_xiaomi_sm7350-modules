# Renoir encoder ABI

The Dec23 vendor_dlkm:/lib/modules/msm-vidc.ko (SHA256 404dc78bc31c3bcb8c6f2e7eeca5b210b387828bb6bff0d549e2cfd873779299, 213 symbol-version entries) contains both the encoder-complexity and input-crop enable messages. DT selects qcom,shima-vidc, vpu20_2v and a five-MiB Venus carveout. This change uses the existing Redwood 7.3 Shima/HFI implementation, not an old module binary.

* Expose the exact Renoir public UAPI. Both headers match ianchb qcom/opensource/video-driver/legacy byte-for-byte.
* Selecting the input-crop bit enables the second input plane. Reserve its header and complete indexed crop payload in the page-aligned allocation even when combined with ROI/HDR10+; send the existing firmware indexed-extradata property at session setup and propagate errors. Firmware crop notification parsing already exists. The four public event indices do not imply that the driver synthesizes crop events.
* For the 0…100 complexity control, non-real-time zero selects Venus power-save mode. Otherwise the existing per-session performance choice is preserved. This is not a linear quality scale.

From the port root in WSL, with a prepared kernel:

    source build-integration/env.sh
    export VENDOR_OUT="$BI/vendor-objtest/vidc-restore"
    modules/bringup/build-renoir73.sh --objects video
    python3 modules/redwood/video/tests/renoir/verify.py --object "$VENDOR_OUT/video/msm-vidc.o"

The test compares actual arm32/arm64 UAPI fixture bytes, executes production crop/complexity policy and HFI packetizer on a recording transport, and checks the aggregate ELF. It does not load a module, emulate firmware or validate playback/capture. Final module linking, symbol CRCs and packaging belong to the shared integrated build.

The runtime service pass restores three stock contracts absent in the donor:
imported buffers are classified from mem-buf VM permissions, and a secure
context bank must have a matching usable VMID grant before attachment. Cache
maintenance asks the actual DMA-BUF for non-secure buffers, not its exporter
name. The secure pool request uses real VMIDs, allocates and releases the
selected heaps for prefetch, and calls their drain service. Venus validates the
ELF32 MDT and carveout size before loading, brackets MDT and PAS9 authentication
with the platform PM API, and retains the existing unload-cookie interface.
The service fixture exercises these calls with host doubles; neither protected
playback, wakeup-source activation on hardware nor real firmware boot is proven.
