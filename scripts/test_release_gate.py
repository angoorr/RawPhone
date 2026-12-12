from pathlib import Path
import json
import tempfile
import unittest

from check_ci_result import check
from start_services import comfy_headers, public_comfy_enabled, render_gateway

class GatewayConfigurationTests(unittest.TestCase):
    def test_access_mode_is_explicit_and_default_is_protected(self):
        self.assertFalse(public_comfy_enabled({}))
        self.assertFalse(public_comfy_enabled({"COMFYUI_PUBLIC":"0"}))
        self.assertTrue(public_comfy_enabled({"COMFYUI_PUBLIC":"1"}))
        with self.assertRaises(RuntimeError):
            public_comfy_enabled({"COMFYUI_PUBLIC":"yes"})
        self.assertIn("basic_auth",render_gateway("$2fixture"))
        self.assertNotIn("basic_auth",render_gateway(None))
        self.assertIn("reverse_proxy 127.0.0.1:8189",render_gateway(None))
        self.assertEqual(comfy_headers(None),{})


class ReleaseGateTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        self.result = {
            "run": "current", "status": "PASS", "inputs": "a"*64,
            "gates": {f"V{i:02}":"PASS" for i in range(1,9)}
        }

    def save(self, code="0\n"):
        (self.root/"status").write_text(code)
        (self.root/"result.json").write_text(json.dumps(self.result))

    def test_current_pass(self):
        self.save()
        check(self.root, "current")

    def test_preflight_failure_names_causal_stage_and_location(self):
        self.result.update(status="FAIL", failing_stage="RawPhone: browser diagnostics", exception="AssertionError",
                           frames=[{"file":"preflight.py", "line":81}])
        self.save("1\n")
        with self.assertRaisesRegex(ValueError, r"RawPhone: browser diagnostics.*preflight.py:81"):
            check(self.root, "current")

    def test_stale_incomplete_missing_and_invalid_do_not_pass(self):
        self.save()
        with self.assertRaisesRegex(ValueError, "different run"):
            check(self.root, "other")
        self.result["gates"]["V02"] = "NOT_RUN"
        self.save()
        with self.assertRaisesRegex(ValueError, "mandatory"):
            check(self.root, "current")
        self.save("invalid\n")
        with self.assertRaisesRegex(ValueError, "Browser preflight failed"):
            check(self.root, "current")
        (self.root/"status").unlink()
        with self.assertRaises(FileNotFoundError):
            check(self.root, "current")
        (self.root/"result.json").write_text("{")
        with self.assertRaises(ValueError):
            check(self.root, "current")

if __name__=="__main__":
    unittest.main()
