"""Synthetic coverage for unit-specific switch timing and MATERIAL passthrough."""
from __future__ import annotations
import copy
import unittest
from emso_input_checker import check_input
from test_input_checker import minimal_input

ROOT = "17_Field_Source[0].NETWORK.data[0]"
PLAY = "16_Material_Properties.16_1_3D_Element_Properties[0].MagneticProperty.HYSTERESIS.Play_Model.MATERIAL"

def switch_input(entry):
    data = minimal_input()
    data["17_Field_Source"] = [{"NETWORK": {"REGION_FACTOR": 1, "data": [{"type": "SWITCH", "ID": 1, "START": 1, "END": 2, "ON_RES": 0.01, "OFF_RES": 1000, **entry}]}}]
    return data

def time_pair():
    return {"CYCLE": 0.02, "ON_TIME": [0.01], "OFF_TIME": [0.015]}

def phase_pair():
    return {"CYCLE": 0.02, "ON_PHASE": [180], "OFF_PHASE": [270]}

def play_input(value=None, *, omit=False):
    data = minimal_input()
    data["2_Analysis_Type"]["NON_LINEAR"] = 1
    model = {"PLAY_ID": 1, "DB_FACTOR": 0, "B_MIN_LOSS_CORRECTION": 0}
    if not omit:
        model["MATERIAL"] = value
    data["16_Material_Properties"]["16_1_3D_Element_Properties"] = [{
        "MAT_ID": 1, "MagneticProperty": {"MU": 1, "HYSTERESIS": {
            "COORD_ID": 0, "MU_Z": 1, "DB_CAL": 0.01, "Play_Model": model}}}]
    return data

class SwitchTimingDraftTests(unittest.TestCase):
    def errors(self, entry):
        data = switch_input(entry)
        before = copy.deepcopy(data)
        report = check_input(data)
        self.assertEqual(data, before)
        self.assertTrue(any(d.severity == "incomplete" and d.code == "SOURCE_DETAIL" for d in report.diagnostics))
        return [d for d in report.diagnostics if d.severity == "error" and d.path.startswith(ROOT)]

    def test_new_time_and_phase(self):
        self.assertFalse(self.errors(time_pair()))
        self.assertFalse(self.errors(phase_pair()))

    def test_legacy_time_and_angle(self):
        for option in (0, 1, 0.0, 1.0):
            with self.subTest(option=option):
                entry = time_pair()
                entry["PHASE_OP"] = option
                self.assertFalse(self.errors(entry))

    def test_missing_cycle_allowed_for_time(self):
        entry = time_pair()
        del entry["CYCLE"]
        self.assertFalse(self.errors(entry))

    def test_phase_requires_positive_cycle(self):
        for cycle in (0, -1, None, "missing"):
            with self.subTest(cycle=cycle):
                entry = phase_pair()
                if cycle == "missing":
                    del entry["CYCLE"]
                else:
                    entry["CYCLE"] = cycle
                self.assertTrue(self.errors(entry))

    def test_legacy_phase_requires_positive_cycle(self):
        entry = time_pair()
        entry.update(PHASE_OP=1, CYCLE=0)
        self.assertTrue(self.errors(entry))

    def test_multiple_intervals_and_numeric_expressions(self):
        entry = {"CYCLE": "1/50", "ON_PHASE": ["30", "90*2"], "OFF_PHASE": [60, "90*3"]}
        self.assertFalse(self.errors(entry))

    def test_degree_range_not_invented(self):
        for on, off in ((-20, -10), (400, 500)):
            with self.subTest(on=on):
                self.assertFalse(self.errors({"CYCLE": 0.02, "ON_PHASE": [on], "OFF_PHASE": [off]}))

    def test_mixed_units_rejected(self):
        for key in ("ON_TIME", "OFF_TIME"):
            with self.subTest(key=key):
                entry = phase_pair()
                entry[key] = [0.01]
                self.assertTrue(self.errors(entry))

    def test_phase_keys_and_legacy_flag_rejected(self):
        for option in (0, 1):
            entry = phase_pair()
            entry["PHASE_OP"] = option
            self.assertTrue(self.errors(entry))

    def test_pair_members_required(self):
        for entry in (time_pair(), phase_pair()):
            for key in tuple(k for k in entry if k.startswith(("ON_", "OFF_"))):
                with self.subTest(key=key):
                    invalid = copy.deepcopy(entry)
                    del invalid[key]
                    self.assertTrue(self.errors(invalid))

    def test_empty_unequal_or_wrong_shape(self):
        for key in ("ON_TIME", "OFF_TIME", "ON_PHASE", "OFF_PHASE"):
            for value in ([], [1, 2], None, True, 1, {}):
                with self.subTest(key=key, value=value):
                    entry = phase_pair() if "PHASE" in key else time_pair()
                    entry[key] = value
                    self.assertTrue(self.errors(entry))

    def test_invalid_array_values(self):
        for value in (True, None, {}, []):
            with self.subTest(value=value):
                entry = phase_pair()
                entry["ON_PHASE"] = [value]
                self.assertTrue(self.errors(entry))

    def test_interval_order(self):
        for on, off in (([1], [1]), ([2], [1]), ([1, 2], [2, 3]), ([1, 1.5], [2, 3])):
            with self.subTest(on=on):
                self.assertTrue(self.errors({"CYCLE": 0.02, "ON_TIME": on, "OFF_TIME": off}))

    def test_invalid_integer_flags(self):
        for key in ("PHASE_OP", "TIME_ID"):
            for value in (True, None, "1", 0.5, -1, 2**31):
                with self.subTest(key=key, value=value):
                    entry = time_pair()
                    entry[key] = value
                    self.assertTrue(self.errors(entry))
        entry = time_pair()
        entry["PHASE_OP"] = 2
        self.assertTrue(self.errors(entry))

    def test_time_id_keeps_nonnegative_reader_integer_domain(self):
        for value in (0, 1, 1.0, 2**31 - 1):
            entry = time_pair()
            entry["TIME_ID"] = value
            data = switch_input(entry)
            if value:
                data["18_Time_Function"] = [{"TIME_ID": int(value), "OPTION": 0, "C0": 1, "TEXP": 0}]
            report = check_input(data)
            self.assertFalse([d for d in report.diagnostics if d.severity == "error" and d.path.startswith(ROOT)])

    def test_unknown_expression_stays_incomplete(self):
        entry = phase_pair()
        entry["ON_PHASE"] = ["theta"]
        report = check_input(switch_input(entry))
        self.assertFalse([d for d in report.diagnostics if d.severity == "error" and d.path.startswith(ROOT)])
        self.assertTrue(any(d.severity == "incomplete" and d.code == "EXPRESSION" and d.path.startswith(ROOT) for d in report.diagnostics))

    def test_source_missing_array_is_reported(self):
        data = switch_input(time_pair())
        del data["17_Field_Source"][0]["NETWORK"]["data"]
        self.assertTrue(any(d.severity == "error" and d.path == "17_Field_Source[0].NETWORK.data" for d in check_input(data).diagnostics))

    def test_other_network_element_keeps_unverified_detail(self):
        data = switch_input(time_pair())
        data["17_Field_Source"][0]["NETWORK"]["data"] = [{"type": "R", "ID": 1, "START": 1, "END": 2, "RESISTANCE": 1}]
        report = check_input(data)
        self.assertFalse(any(d.severity == "error" and d.path.startswith(ROOT) for d in report.diagnostics))
        self.assertTrue(any(d.code == "SOURCE_DETAIL" for d in report.diagnostics))

class PlayMaterialDraftTests(unittest.TestCase):
    def errors(self, value=None, *, omit=False):
        data = play_input(value, omit=omit)
        before = copy.deepcopy(data)
        report = check_input(data)
        self.assertEqual(data, before)
        self.assertTrue(any(d.code == "MATERIAL_DETAIL" for d in report.diagnostics))
        return [d for d in report.diagnostics if d.severity == "error" and d.path == PLAY]

    def test_omitted_defaults_zero_without_modifying_document(self):
        self.assertFalse(self.errors(omit=True))

    def test_signed_integer_domain_not_restricted_to_boolean(self):
        for value in (-(2**31), -3, 0, 1, 42, 2**31 - 1, 0.0, 1.0):
            with self.subTest(value=value):
                self.assertFalse(self.errors(value))

    def test_invalid_material_types_and_overflow(self):
        for value in (True, None, "1", 0.5, {}, [], -(2**31) - 1, 2**31):
            with self.subTest(value=value):
                self.assertTrue(self.errors(value))

    def test_linear_analysis_does_not_read_play_material(self):
        data = play_input("unused")
        data["2_Analysis_Type"]["NON_LINEAR"] = 0
        self.assertFalse(any(d.path == PLAY for d in check_input(data).diagnostics))

    def test_higher_priority_material_ignores_play_field(self):
        for key in ("BH_CURVE_XYZ", "TEMP_DEPEND_BH_CURVE_ID", "ANISOTROPY2D"):
            with self.subTest(key=key):
                data = play_input("unused")
                data["16_Material_Properties"]["16_1_3D_Element_Properties"][0]["MagneticProperty"][key] = {}
                self.assertFalse(any(d.path == PLAY for d in check_input(data).diagnostics))

    def test_ja_priority_ignores_play_field(self):
        data = play_input("unused")
        data["16_Material_Properties"]["16_1_3D_Element_Properties"][0]["MagneticProperty"]["HYSTERESIS"]["J_A_Model"] = {}
        self.assertFalse(any(d.path == PLAY for d in check_input(data).diagnostics))


class MaterialArrayShapeTest(unittest.TestCase):
    def test_empty_arrays_and_null_follow_draft_reader(self):
        for key in ("16_1_3D_Element_Properties", "16_2_2D_Element_Properties"):
            for value in ([], None):
                with self.subTest(key=key, value=value):
                    data = minimal_input()
                    data["16_Material_Properties"][key] = value
                    before = copy.deepcopy(data)
                    errors = [d for d in check_input(data).diagnostics if d.severity == "error" and d.path == "16_Material_Properties." + key]
                    self.assertEqual(bool(errors), value is None)
                    self.assertEqual(data, before)

if __name__ == "__main__":
    unittest.main()
