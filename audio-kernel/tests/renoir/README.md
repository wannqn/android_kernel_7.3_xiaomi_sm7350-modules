# Renoir audio

The audio configuration uses stereo TFA98xx speakers and the WCD938x
SoundWire codec. The speaker endpoints are on tertiary MI2S, and the codec
supplies headset detection. The Elliptic proximity interface uses its own
DSP command and data path.

Firmware and calibration data must be supplied by the matching device
software.

## Validation

With a prepared workspace, target device tree inputs and compiled audio
and TFA objects:

```sh
python3 audio-kernel/tests/renoir/audio_contract.py /path/to/workspace /path/to/vendor-out
```

The utility checks ARM64 module objects, sound routing and required
module symbols. It requires external comparison fixtures that are not
included in this repository. It does not validate firmware behavior or
physical sound output.
