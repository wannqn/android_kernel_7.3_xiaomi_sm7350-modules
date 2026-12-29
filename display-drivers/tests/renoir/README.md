# Renoir display and graphics

The K9 display uses the firmware-selected panel and matching timing data.
The display driver supports 1080 x 2400 DSC modes at 60 and 90 Hz. Do not
force an unrelated panel or bypass the thermal and brightness constraints.

The graphics driver uses the Shima GPU profile, matching firmware and
the kernel's normal DMA and IOMMU interfaces.

## Validation

Run the host validation utilities from a prepared workspace with the
matching device tree inputs and comparison fixtures:

```sh
python3 display-drivers/tests/renoir/verify_port.py /path/to/workspace
python3 display-drivers/tests/renoir/verify_state.py /path/to/workspace
```

The utilities check display timing, DSI command data, selected graphics
interfaces and display state transitions. They do not exercise physical
hardware or replace a complete vendor module build.
