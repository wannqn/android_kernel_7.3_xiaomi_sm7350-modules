#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-2.0-only
# Renoir-only. No packaging, phone operations, installs, adb or fastboot.
set -euo pipefail
src="$(cd "$(dirname "$0")/.." && pwd -P)"
exec python3 "$src/bringup/build_renoir.py" "$@"
