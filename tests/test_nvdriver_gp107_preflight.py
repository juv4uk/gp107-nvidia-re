from __future__ import annotations

import unittest

from scripts.check_nvdriver_gp107_preflight import analyze_source


READ_ONLY_HELPER = r"""
/// Diagnostic only; read-only.
fn log_register_inventory(lease: &GpuLease) -> Result<(), i32> {
    let mut guard = unsafe { lease.lock_register_io() }?;
    for &(first, count) in INVENTORY.iter() {
        for index in 0..count {
            let offset = first + index * 4;
            let value = guard.read(offset)?;
            unsafe { nv_rs_hardware_inventory_log(guard.pci_token(), offset, value) };
        }
    }
    Ok(())
}
fn log_inventory(lease: &GpuLease) -> Result<(), i32> {
    log_register_inventory(lease)?;
    Ok(())
}
"""

GSP_ONLY = READ_ONLY_HELPER + r"""
if is_gsp_rm_arch(&boot_id) {
    if nv_rs_hardware_inventory() {
        log_register_inventory(&lease)?;
    }
    return boot_gsp_rm(&lease, boot_id, level);
}
if let Some(legacy_profile) =
    nv_rs_core::gpu::legacy_hal::chip::profile_for_pmc_boot(boot.boot0, boot.boot42)
{
    open_trace_note(lease.pci_token(), 0x05);
    let (runtime, level) = resolve_bringup_mode();
    return boot_maxwell_pascal_pre_gsp(&lease, legacy_profile, level, runtime);
}
"""

LEGACY_FIXED = READ_ONLY_HELPER + r"""
if is_gsp_rm_arch(&boot_id) {
    if nv_rs_hardware_inventory() {
        log_register_inventory(&lease)?;
    }
    return boot_gsp_rm(&lease, boot_id, level);
}
if let Some(legacy_profile) =
    nv_rs_core::gpu::legacy_hal::chip::profile_for_pmc_boot(boot.boot0, boot.boot42)
{
    open_trace_note(lease.pci_token(), 0x05);
    if nv_rs_hardware_inventory() {
        log_register_inventory(&lease)?;
    }
    let (runtime, level) = resolve_bringup_mode();
    return boot_maxwell_pascal_pre_gsp(&lease, legacy_profile, level, runtime);
}
"""

class NvdriverGp107PreflightTests(unittest.TestCase):
    def test_legacy_pre_gsp_inventory_path_passes(self) -> None:
        report = analyze_source(LEGACY_FIXED)
        self.assertEqual(report["result"], "PASS")
        self.assertTrue(all(report["checks"].values()))
        self.assertEqual(report["target_pci_id"], "10de:1c82")
        self.assertEqual(report["hardware_access"], "NONE")

    def test_gsp_only_inventory_is_blocked(self) -> None:
        report = analyze_source(GSP_ONLY)
        self.assertEqual(report["result"], "BLOCKED")
        self.assertFalse(report["checks"]["inventory_called_on_legacy_path"])
        self.assertIn(
            "the legacy pre-GSP branch does not call the inventory helper "
            "after its trace marker and before returning to the boot path",
            report["reasons"],
        )

    def test_inventory_after_bringup_resolution_is_blocked(self) -> None:
        source = LEGACY_FIXED.replace(
            "    if nv_rs_hardware_inventory() {\n"
            "        log_register_inventory(&lease)?;\n"
            "    }\n"
            "    let (runtime, level) = resolve_bringup_mode();",
            "    let (runtime, level) = resolve_bringup_mode();\n"
            "    if nv_rs_hardware_inventory() {\n"
            "        log_register_inventory(&lease)?;\n"
            "    }",
            1,
        )
        report = analyze_source(source)
        self.assertEqual(report["result"], "BLOCKED")
        self.assertFalse(report["checks"]["inventory_precedes_bringup_resolution"])

    def test_helper_must_not_write_registers(self) -> None:
        source = LEGACY_FIXED.replace(
            "let value = guard.read(offset)?;",
            "guard.write(offset, 0)?;\n            let value = guard.read(offset)?;",
            1,
        )
        report = analyze_source(source)
        self.assertEqual(report["result"], "BLOCKED")
        self.assertFalse(report["checks"]["inventory_helper_is_read_only"])

    def test_comment_does_not_satisfy_legacy_call(self) -> None:
        source = GSP_ONLY.replace(
            "    let (runtime, level) = resolve_bringup_mode();",
            "    // if nv_rs_hardware_inventory() { log_register_inventory(&lease)?; }\n"
            "    let (runtime, level) = resolve_bringup_mode();",
            1,
        )
        report = analyze_source(source)
        self.assertEqual(report["result"], "BLOCKED")
        self.assertFalse(report["checks"]["inventory_called_on_legacy_path"])


if __name__ == "__main__":
    unittest.main()
