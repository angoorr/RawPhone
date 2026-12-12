from copy import deepcopy
import json
from pathlib import Path
import unittest

from rawphone_contract import (
    check_presentation, check_prompt, expected_prompt, expected_representation,
    representation_differences,
)

class RawPhoneContractTests(unittest.TestCase):
    def setUp(self):
        source = Path(__file__).resolve().parents[1]/"workflows/Original.json"
        self.original = json.loads(source.read_bytes())
        self.rendered = expected_representation(self.original)

    def test_projected_export_and_live_string_ids(self):
        self.rendered["links"].reverse()
        self.assertEqual(representation_differences(self.original,self.rendered),[])
        live = [{**node,"id":str(node["id"])} for node in self.rendered["nodes"]]
        check_presentation(self.original,live)
        next(node for node in live if node["id"] == "13")["size"] = [618,120]
        with self.assertRaisesRegex(AssertionError,"node 13"):
            check_presentation(self.original,live)

    def test_extra_metadata_named_value_and_rewired_slot_are_detected(self):
        for changed in ("unknown","named","link"):
            observed = deepcopy(self.rendered)
            if changed=="unknown":
                observed["new_undeclared_field"] = None
            elif changed=="named":
                observed["nodes"][0]["widgets_values_named"]["unet_name"] = "other.safetensors"
            else:
                observed["links"][0][4] += 1
            with self.subTest(changed=changed):
                self.assertTrue(representation_differences(self.original,observed))

    def test_compiled_prompt_preserves_model_and_link(self):
        prompt = expected_prompt(self.original)
        check_prompt(self.original,prompt)
        prompt["10"]["inputs"]["model"][1] = 1
        with self.assertRaisesRegex(AssertionError,"10.inputs.model"):
            check_prompt(self.original,prompt)

if __name__=="__main__":
    unittest.main()
