#!/usr/bin/env python3
"""
Death Stranding 2: On The Beach — macOS/CrossOver Compatibility Patch
=====================================================================

Applies hex patches to DS2.exe (v1.0.49.0) to bypass D3D12 feature
checks that fail on Apple's D3DMetal translation layer, allowing the
game to boot and run via CrossOver on Apple Silicon Macs.

Patches:
  1. DXGI_FEATURE_PRESENT_ALLOW_TEARING bypass       [REQUIRED]
  2. D3D12_OPTIONS2.DepthBoundsTestSupported bypass   [OPTIONAL — required for M1-M4, skip for M5+]
  3. Force HDR detection                              [OPTIONAL]
  4. Network polling CPU fix                          [OPTIONAL]

Tested on:
  - macOS 26.4 (Tahoe), M2 Max Mac Studio, CrossOver 26, D3DMetal 3.0
  - DS2 v1.0.49.0 (Steam)

Usage:
  python3 patch_ds2.py [path_to_DS2.exe]

Author: Said (github.com/davidakh)
"""

import sys
import os
import shutil

# ── Required patches (game won't boot without these) ────────────────────

REQUIRED_PATCHES = [
    {
        "name": "DXGI_FEATURE_PRESENT_ALLOW_TEARING bypass",
        "desc": (
            "D3DMetal returns allow_tearing=0 (macOS handles vsync natively).\n"
            "  DS2 treats this as fatal with no fallback.\n"
            "  Patch: NOP the conditional jump so init continues regardless."
        ),
        "search":  bytes.fromhex("44397C243C0F84F8000000"),
        "replace": bytes.fromhex("44397C243C909090909090"),
    },
]

# ── Optional patches (user chooses) ─────────────────────────────────────

OPTIONAL_PATCHES = [
    {
        "name": "D3D12_OPTIONS2.DepthBoundsTestSupported bypass",
        "desc": (
            "D3DMetal only supports depth bounds test on M5+ GPUs.\n"
            "  On M1-M4, this feature is unavailable and DS2 treats it as fatal.\n"
            "  NOTE: M5+ users do NOT need this patch — skip it to keep\n"
            "  native depth bounds test support for better rendering."
        ),
        "prompt": "Bypass depth bounds test check? (REQUIRED for M1-M4, skip for M5+) [Y/n]: ",
        "default_yes": True,
        "search":  bytes.fromhex("44397C2440750D"),
        "replace": bytes.fromhex("44397C2440EB0D"),
    },
    {
        "name": "Force HDR detection",
        "desc": (
            "D3DMetal returns SDR color space to DS2 despite the monitor\n"
            "  supporting HDR. This patches the color space lookup table\n"
            "  to mark the SDR entry as HDR-capable.\n"
            "  NOTE: Only useful if your display supports HDR."
        ),
        "prompt": "Enable HDR detection fix? (only if your display supports HDR) [Y/n]: ",
        "search":  bytes.fromhex("C645E000C745E801000000"),
        "replace": bytes.fromhex("C645E001C745E801000000"),
    },
    {
        "name": "Network polling CPU fix",
        "desc": (
            "DS2 aggressively polls network connectivity thousands of times\n"
            "  per second via a self-rescheduling job, burning ~40% extra CPU.\n"
            "  This patch stops the job from re-queuing itself.\n"
            "  The initial connectivity check still runs at startup.\n"
            "  Trade-off: If your connection drops mid-session, the game won't\n"
            "  detect it until you restart. Online features still work."
        ),
        "prompt": "Apply network polling CPU fix? (reduces CPU ~40%, online status won't update mid-session) [Y/n]: ",
        "default_yes": True,
        "search":  bytes.fromhex("E88F0FFDFF"),
        "replace": bytes.fromhex("9090909090"),
    },
]

DEFAULT_PATHS = [
    os.path.expanduser(
        "~/Library/Application Support/CrossOver/Bottles/Steam/drive_c/"
        "Program Files (x86)/Steam/steamapps/common/"
        "DEATH STRANDING 2 - ON THE BEACH/ds2.exe"
    ),
    os.path.expanduser(
        "~/Library/Application Support/CrossOver/Bottles/Steam/drive_c/"
        "Program Files (x86)/Steam/steamapps/common/"
        "DEATH STRANDING 2 - ON THE BEACH/DS2.exe"
    ),
]


def find_exe(user_path=None):
    if user_path:
        if os.path.isfile(user_path):
            return user_path
        print(f"Error: File not found: {user_path}")
        sys.exit(1)

    for p in DEFAULT_PATHS:
        if os.path.isfile(p):
            print(f"Found DS2.exe at: {p}")
            return p

    print("Could not find DS2.exe automatically.")
    print("Please provide the path as an argument:")
    print("  python3 patch_ds2.py /path/to/DS2.exe")
    sys.exit(1)


def backup(path):
    backup_path = path + ".backup"
    if os.path.exists(backup_path):
        print(f"Backup already exists: {backup_path}")
        return backup_path
    print(f"Creating backup: {backup_path}")
    shutil.copy2(path, backup_path)
    return backup_path


def apply_patch(result, data, patch):
    """Apply a single patch. Returns True if patch was applied, False otherwise."""
    name = patch["name"]
    search = patch["search"]
    replace = patch["replace"]

    offset = data.find(search)
    if offset == -1:
        already = data.find(replace)
        if already != -1:
            print(f"  [{name}] Already applied (offset 0x{already:X})")
            return False
        else:
            print(f"  [{name}] Pattern not found — exe version may differ")
            return False
    else:
        result[offset:offset + len(replace)] = replace
        print(f"  [{name}] Patched at offset 0x{offset:X}")
        return True


def prompt_yes_no(prompt_text, default_yes=False):
    """Ask user a yes/no question."""
    try:
        answer = input(prompt_text).strip().lower()
    except (EOFError, KeyboardInterrupt):
        print()
        return default_yes
    if answer == "":
        return default_yes
    return answer in ("y", "yes")


def main():
    print("=" * 64)
    print("  Death Stranding 2 — macOS/D3DMetal Compatibility Patch")
    print("=" * 64)
    print()

    # Parse args
    if len(sys.argv) > 1 and sys.argv[1] == "--restore":
        path = sys.argv[2] if len(sys.argv) > 2 else find_exe()
        backup_path = path + ".backup"
        if not os.path.exists(backup_path):
            print("No backup found. Cannot restore.")
            sys.exit(1)
        shutil.copy2(backup_path, path)
        print("Restored original exe from backup.")
        return

    path = sys.argv[1] if len(sys.argv) > 1 else find_exe()
    print(f"Target: {path}")
    print()

    # Backup
    backup(path)
    print()

    # Read file
    with open(path, "rb") as f:
        data = f.read()

    print(f"File size: {len(data):,} bytes")
    print()

    result = bytearray(data)
    any_patched = False

    # ── Required patches ────────────────────────────────────────────
    print("Applying required patches:")
    for patch in REQUIRED_PATCHES:
        print()
        print(f"  {patch['name']}")
        print(f"  {patch['desc']}")
        if apply_patch(result, data, patch):
            any_patched = True
    print()

    # ── Optional patches ────────────────────────────────────────────
    print("-" * 64)
    print("Optional patches:")
    print()

    for patch in OPTIONAL_PATCHES:
        print(f"  {patch['name']}")
        print(f"  {patch['desc']}")
        print()

        default_yes = patch.get("default_yes", False)
        if prompt_yes_no(f"  {patch['prompt']}", default_yes):
            if apply_patch(result, data, patch):
                any_patched = True
            print()
        else:
            print(f"  [{patch['name']}] Skipped")
            print()

    # ── Write results ───────────────────────────────────────────────
    if any_patched:
        with open(path, "wb") as f:
            f.write(result)
        print()
        print("=" * 64)
        print("  Patches applied successfully!")
        print("=" * 64)
        print()
        print("You can now launch DS2 via CrossOver.")
        print()
        print("Recommended settings:")
        print("  - Upscaler: PICO or DLSS")
        print("  - Low Latency: None")
        print("  - Frame Generation: None")
        print("  - VSync: On")
        print()
        print("To restore the original exe:")
        print(f"  python3 {sys.argv[0]} --restore [path_to_DS2.exe]")
    else:
        print()
        print("No patches were applied (all already applied or skipped).")


if __name__ == "__main__":
    main()
