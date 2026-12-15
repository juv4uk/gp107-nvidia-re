#!/usr/bin/env python3
"""Read-only source preflight for nvdriver's Pascal/GP107 first-open inventory gate.

This tool inspects a local nvdriver checkout only. It never loads a module,
opens a device node, reads PCI registers, invokes sudo, or changes bindings.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

SOURCE_RELATIVE = Path("src/nvidia/kernel/adapter_start.rs")
TARGET_PCI_ID = "10de:1c82"
NEARBY_NON_TARGET_IDS = ("10de:1c81", "10de:1cb3", "10de:1cba", "10de:1c20")
UPSTREAM_REPOSITORY = "https://github.com/nvdriver/nvdriver"
KNOWN_UPSTREAM_BLOCKER = (
    "nvdriver/nvdriver#1653: read-only inventory is missing from the "
    "Maxwell/Pascal pre-GSP first-open branch"
)


def strip_rust_comments(source: str) -> str:
    """Remove ordinary Rust line/block comments while preserving line breaks."""
    pattern = re.compile(r"/\*.*?\*/|//[^\n]*", re.DOTALL)

    def preserve_lines(match: re.Match[str]) -> str:
        return "\n" * match.group(0).count("\n")

    return pattern.sub(preserve_lines, source)


def analyze_source(source: str) -> dict[str, Any]:
    """Check that the read-only inventory reaches the legacy pre-GSP branch."""
    code = strip_rust_comments(source)
    checks: dict[str, bool] = {
        "legacy_pascal_route": False,
        "inventory_helper_is_read_only": False,
        "inventory_called_on_legacy_path": False,
        "inventory_precedes_bringup_resolution": False,
    }
    reasons: list[str] = []

    legacy_start = code.find("if let Some(legacy_profile)")
    if legacy_start < 0:
        reasons.append("legacy profile selection was not found in adapter_start.rs")
    else:
        profile_end = code.find("profile_for_pmc_boot", legacy_start, legacy_start + 1200)
        boot_return = code.find("return boot_maxwell_pascal_pre_gsp(", legacy_start)
        checks["legacy_pascal_route"] = profile_end >= 0 and boot_return >= 0
        if not checks["legacy_pascal_route"]:
            reasons.append("legacy profile does not visibly route to boot_maxwell_pascal_pre_gsp")

    helper_start = code.find("fn log_register_inventory(")
    helper_end = code.find("fn log_inventory(", helper_start + 1) if helper_start >= 0 else -1
    helper = code[helper_start:helper_end] if helper_start >= 0 and helper_end > helper_start else ""
    has_lock = "lock_register_io()" in helper
    has_read = re.search(r"\bguard\s*\.\s*read\s*\(", helper) is not None
    emits_inventory = "nv_rs_hardware_inventory_log" in helper
    has_write = re.search(
        r"\bguard\s*\.\s*(?:write|write32|write_volatile)\s*\(", helper
    ) is not None
    checks["inventory_helper_is_read_only"] = bool(
        helper and has_lock and has_read and emits_inventory and not has_write
    )
    if not checks["inventory_helper_is_read_only"]:
        reasons.append(
            "log_register_inventory is absent or no longer matches the read-only "
            "lock/read/log contract"
        )

    if legacy_start >= 0:
        route_end = code.find("return boot_maxwell_pascal_pre_gsp(", legacy_start)
        route = code[legacy_start:route_end] if route_end > legacy_start else ""
        trace_at = route.find("open_trace_note(lease.pci_token(), 0x05)")
        inventory_at = route.find("log_register_inventory(&lease)")
        resolve_at = route.find("resolve_bringup_mode()")
        checks["inventory_called_on_legacy_path"] = (
            trace_at >= 0 and inventory_at >= 0 and resolve_at >= 0
        )
        checks["inventory_precedes_bringup_resolution"] = (
            inventory_at >= 0 and resolve_at >= 0 and inventory_at < resolve_at
        )
        if not checks["inventory_called_on_legacy_path"]:
            reasons.append(
                "the legacy pre-GSP branch does not call the inventory helper "
                "after its trace marker and before returning to the boot path"
            )
        elif not checks["inventory_precedes_bringup_resolution"]:
            reasons.append(
                "the inventory call must run before resolve_bringup_mode()"
            )

    passed = all(checks.values())
    return {
        "result": "PASS" if passed else "BLOCKED",
        "target_pci_id": TARGET_PCI_ID,
        "nearby_ids_not_equivalent": list(NEARBY_NON_TARGET_IDS),
        "checks": checks,
        "reasons": reasons,
        "upstream_reference": UPSTREAM_REPOSITORY,
        "known_upstream_blocker": (
            KNOWN_UPSTREAM_BLOCKER
            if not checks["inventory_called_on_legacy_path"] else None
        ),
        "hardware_access": "NONE",
    }


def git_metadata(source_root: Path) -> dict[str, str | None]:
    """Return non-sensitive local Git metadata; never print remotes or credentials."""
    metadata: dict[str, str | None] = {"commit": None, "worktree": "UNKNOWN"}
    try:
        commit = subprocess.run(
            ["git", "-C", str(source_root), "rev-parse", "--verify", "HEAD"],
            check=True, capture_output=True, text=True, timeout=5,
        ).stdout.strip()
        dirty = subprocess.run(
            ["git", "-C", str(source_root), "status", "--porcelain", "--untracked-files=no"],
            check=True, capture_output=True, text=True, timeout=5,
        ).stdout
        if re.fullmatch(r"[0-9a-f]{40}", commit):
            metadata["commit"] = commit
        metadata["worktree"] = "DIRTY" if dirty.strip() else "CLEAN"
    except (OSError, subprocess.SubprocessError):
        pass
    return metadata


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--source", required=True, type=Path,
        help="path to a local nvdriver checkout (no clone or network access is performed)",
    )
    parser.add_argument("--json", action="store_true", help="print machine-readable JSON")
    args = parser.parse_args(argv)

    source_root = args.source.expanduser().resolve()
    source_file = source_root / SOURCE_RELATIVE
    if not source_root.is_dir() or not source_file.is_file():
        message = f"source checkout or required file not found: {source_file}"
        print(json.dumps({"result": "NOT_FOUND", "reason": message}) if args.json else message,
              file=sys.stderr)
        return 2

    report = analyze_source(source_file.read_text(encoding="utf-8", errors="replace"))
    metadata = git_metadata(source_root)
    report["source_commit"] = metadata["commit"]
    report["source_worktree"] = metadata["worktree"]

    if args.json:
        print(json.dumps(report, indent=2, sort_keys=True))
    else:
        print(f"NVDRIVER-GP107-PREFLIGHT-{report['result']}")
        print(f"target={report['target_pci_id']}")
        print(f"source_commit={report['source_commit'] or 'UNKNOWN'}")
        print(f"source_worktree={report['source_worktree']}")
        for name, passed in report["checks"].items():
            print(f"{name}={'PASS' if passed else 'FAIL'}")
        for reason in report["reasons"]:
            print(f"BLOCKER: {reason}")
        print(f"hardware_access={report['hardware_access']}")

    return 0 if report["result"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
