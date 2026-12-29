# Renoir camera

The Shima camera target builds a single `camera.ko`. The vendor build
compiles Synx first and supplies its exported symbols to the camera build.

The driver uses the Renoir sensor, PHY, flash, ISP and secure-buffer
interfaces defined by the matching kernel and device tree.

## Validation

The camera validation utility checks ARM64 UAPI layouts, selected
device tree endpoints and required object imports. Run it in a prepared
workspace with the corresponding toolchain, generated device tree,
comparison fixtures and camera build output:

```sh
python3 camera-kernel/tests/renoir/verify.py /path/to/vendor-out/camera-kernel
```

This is an offline interface check, not a camera firmware or physical
sensor test.
