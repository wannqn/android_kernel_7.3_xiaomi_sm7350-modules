# Renoir video

The Shima video driver provides the Renoir encoder ABI, including
input-crop extradata and the encoder complexity control. Secure-buffer
allocation and firmware loading use the matching kernel interfaces.

## Validation

With the prepared kernel build environment, compile the video driver
and run the host ABI checks:

```sh
bash bringup/build-renoir73.sh --objects video
python3 renoir/video/tests/renoir/verify.py --object "$VENDOR_OUT/video/msm-vidc.o"
```

The utility checks ARM32 and ARM64 interface layouts, crop and complexity
handling, and selected driver service interfaces. It does not emulate
firmware or validate physical playback and capture.
