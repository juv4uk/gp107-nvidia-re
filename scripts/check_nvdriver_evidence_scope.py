#!/usr/bin/env python3
"""Fail-closed validator for exact-device nvdriver evidence attribution.

This tool validates a JSON ledger only. It never discovers a GPU, loads a
driver, opens a device, reads registers, uses sudo, or performs network access.
A PASS for another Pascal card can never satisfy a GTX 1050 Ti target stage.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_LEDGER = ROOT / "evidence" / "nvdriver-target-stage-ledger.json"
PCI_ID_RE = re.compile(r"^10de:[0-9a-f]{4}$")
COMMIT_RE = re.compile(r"^[0-9a-f]{40}$")
TARGET_STAGES = ("level_0_offline", "level_1_first_open", "level_2_runtime")
STAGE_STATUSES = {"NOT_RUN", "BLOCKED", "PASS", "FAIL", "UNPROVEN"}
SOURCE_STATUSES = {"NOT_RUN", "BLOCKED", "PASS"}
WITNESS_STATUSES = {"PASS", "FAIL", "UNPROVEN"}


def _is_http_url(value: Any) -> bool:
    return isinstance(value, str) and value.startswith("https://")


def validate_ledger(data: Any) -> list[str]:
    """Return every schema or evidence-scope violation; an empty list means PASS."""
    problems: list[str] = []
    if not isinstance(data, dict):
        return ["ledger root must be a JSON object"]
    if data.get("schema_version") != 1:
        problems.append("schema_version must be 1")

    target = data.get("target")
    if not isinstance(target, dict):
        return problems + ["target must be an object"]
    target_id = target.get("pci_id")
    if target_id != "10de:1c82":
        problems.append("target.pci_id must be exactly 10de:1c82")
    if not isinstance(target.get("model"), str) or not target["model"].strip():
        problems.append("target.model must be a non-empty string")
    if not isinstance(target.get("architecture"), str) or not target["architecture"].strip():
        problems.append("target.architecture must be a non-empty string")

    stages = data.get("target_stages")
    if not isinstance(stages, list):
        problems.append("target_stages must be an array")
        stages = []
    names: list[str] = []
    for index, stage in enumerate(stages):
        prefix = f"target_stages[{index}]"
        if not isinstance(stage, dict):
            problems.append(f"{prefix} must be an object")
            continue
        name = stage.get("name")
        if not isinstance(name, str) or not name:
            problems.append(f"{prefix}.name must be a non-empty string")
        else:
            names.append(name)
        if stage.get("pci_id") != target_id:
            problems.append(f"{prefix}.pci_id must match exact target {target_id}")

        status = stage.get("status")
        if not isinstance(status, str) or status not in STAGE_STATUSES:
            problems.append(f"{prefix}.status is not a supported stage status")
            continue
        evidence = stage.get("evidence")
        if status == "NOT_RUN":
            if evidence is not None:
                problems.append(f"{prefix}: NOT_RUN must not carry evidence")
        elif status in {"PASS", "FAIL", "UNPROVEN"}:
            if not isinstance(evidence, dict):
                problems.append(f"{prefix}: {status} requires an evidence object")
            else:
                expected_kind = "offline-target" if name == "level_0_offline" else "physical-target"
                if evidence.get("kind") != expected_kind:
                    problems.append(f"{prefix}: {status} requires kind={expected_kind}")
                if evidence.get("pci_id") != target_id:
                    problems.append(f"{prefix}: evidence PCI ID must equal {target_id}")
                if not _is_http_url(evidence.get("url")):
                    problems.append(f"{prefix}: evidence.url must be an https URL")
                if not isinstance(evidence.get("scope"), str) or not evidence["scope"].strip():
                    problems.append(f"{prefix}: evidence.scope must define the limited claim")
        elif status == "BLOCKED":
            blocker = stage.get("blocker")
            if not isinstance(blocker, str) or not blocker.strip():
                problems.append(f"{prefix}: BLOCKED requires a non-empty blocker")

    if len(names) != len(set(names)):
        problems.append("target_stages contains duplicate stage names")
    missing = sorted(set(TARGET_STAGES) - set(names))
    extra = sorted(set(names) - set(TARGET_STAGES))
    if missing:
        problems.append("target_stages is missing: " + ", ".join(missing))
    if extra:
        problems.append("target_stages has unknown stages: " + ", ".join(extra))

    source = data.get("source_preflight")
    if not isinstance(source, dict):
        problems.append("source_preflight must be an object")
    else:
        source_result = source.get("result")
        if not isinstance(source_result, str) or source_result not in SOURCE_STATUSES:
            problems.append("source_preflight.result must be NOT_RUN, BLOCKED, or PASS")
        if not _is_http_url(source.get("evidence_url")):
            problems.append("source_preflight.evidence_url must be an https URL")
        observed_commit = source.get("observed_upstream_commit")
        if not isinstance(observed_commit, str) or not COMMIT_RE.fullmatch(observed_commit):
            problems.append("source_preflight.observed_upstream_commit must be a 40-digit Git SHA")
        if source_result == "BLOCKED":
            if not _is_http_url(source.get("blocker_url")):
                problems.append("blocked source_preflight requires an https blocker_url")
            if not isinstance(source.get("notes"), str) or not source["notes"].strip():
                problems.append("blocked source_preflight requires explanatory notes")

    witnesses = data.get("external_witnesses")
    if not isinstance(witnesses, list):
        problems.append("external_witnesses must be an array")
        witnesses = []
    witness_keys: set[tuple[str, str]] = set()
    for index, witness in enumerate(witnesses):
        prefix = f"external_witnesses[{index}]"
        if not isinstance(witness, dict):
            problems.append(f"{prefix} must be an object")
            continue
        pci_id = witness.get("pci_id")
        if not isinstance(pci_id, str) or not PCI_ID_RE.fullmatch(pci_id):
            problems.append(f"{prefix}.pci_id must be a vendor:device ID like 10de:1c82")
        elif pci_id == target_id:
            problems.append(f"{prefix}: external witness cannot use the exact target PCI ID")
        gpu = witness.get("gpu")
        if not isinstance(gpu, str) or not gpu.strip():
            problems.append(f"{prefix}.gpu must be a non-empty string")
        test_name = witness.get("test")
        if not isinstance(test_name, str) or not test_name.strip():
            problems.append(f"{prefix}.test must be a non-empty string")
        else:
            key = (str(pci_id), test_name)
            if key in witness_keys:
                problems.append(f"{prefix}: duplicate external witness {key}")
            witness_keys.add(key)
        witness_status = witness.get("status")
        if not isinstance(witness_status, str) or witness_status not in WITNESS_STATUSES:
            problems.append(f"{prefix}.status must be PASS, FAIL, or UNPROVEN")
        if not _is_http_url(witness.get("evidence_url")):
            problems.append(f"{prefix}.evidence_url must be an https URL")
        limitations = witness.get("limitations")
        if not isinstance(limitations, str) or not limitations.strip():
            problems.append(f"{prefix}.limitations must explain the scope boundary")
    return problems


def build_report(data: dict[str, Any]) -> dict[str, Any]:
    stages = {item["name"]: item["status"] for item in data["target_stages"]}
    return {
        "result": "PASS",
        "target_pci_id": data["target"]["pci_id"],
        "target_stages": stages,
        "external_witnesses": len(data["external_witnesses"]),
        "external_witnesses_count_toward_target": False,
        "hardware_access": "NONE",
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ledger", type=Path, default=DEFAULT_LEDGER)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    try:
        data = json.loads(args.ledger.read_text(encoding="utf-8"))
    except FileNotFoundError:
        print(f"NVDRIVER-EVIDENCE-SCOPE-NOT_FOUND: {args.ledger}", file=sys.stderr)
        return 2
    except (OSError, json.JSONDecodeError) as exc:
        print(f"NVDRIVER-EVIDENCE-SCOPE-INVALID: {exc}", file=sys.stderr)
        return 2

    problems = validate_ledger(data)
    if problems:
        if args.json:
            print(json.dumps({"result": "FAIL", "problems": problems}, indent=2))
        else:
            for problem in problems:
                print(f"NVDRIVER-EVIDENCE-SCOPE-FAIL: {problem}", file=sys.stderr)
        return 1

    report = build_report(data)
    if args.json:
        print(json.dumps(report, indent=2, sort_keys=True))
    else:
        print("NVDRIVER-EVIDENCE-SCOPE-PASS")
        print(f"target={report['target_pci_id']}")
        for name, status in report["target_stages"].items():
            print(f"{name}={status}")
        print(f"external_witnesses={report['external_witnesses']} (not counted toward target)")
        print(f"hardware_access={report['hardware_access']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
