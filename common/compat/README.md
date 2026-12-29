# Unselected compatibility source

These inherited compatibility drivers are kept for source provenance and possible future reference. The Renoir module recipe does not build or load anything in this directory.

The active Renoir Bluetooth power/SLIMbus and video sources are in `renoir/`. The retained legacy scheduler sidecars (CASS and WLT) are **not** selected; Renoir uses the kernel's native 7.3 scheduler and SCHEDUTIL.

The obsolete experimental boot-log, log-capture and block-device test-guard modules are excluded from this release branch. Historical versions remain available in the original imported Git history. Original copyright and source attribution are preserved.
