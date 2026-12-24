import json
import os
import sys
import types
import unittest
from unittest.mock import MagicMock, patch

BACKEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
REPO_ROOT = os.path.abspath(os.path.join(BACKEND_DIR, "..", ".."))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)


def _install_headless_stubs():
    """Install lightweight module stubs so backend modules import cleanly without display/GPU deps."""
    if "pyautogui" not in sys.modules:
        pya = types.ModuleType("pyautogui")
        pya.screenshot = MagicMock()
        pya.mouseDown = MagicMock()
        pya.mouseUp = MagicMock()
        pya.click = MagicMock()
        pya.moveTo = MagicMock()
        pya.scroll = MagicMock()
        pya.hold = MagicMock()
        pya.press = MagicMock()
        pya.size = MagicMock(return_value=(1920, 1080))
        pya.position = MagicMock(return_value=(0, 0))
        pya.easeInOutQuad = None
        sys.modules["pyautogui"] = pya

    for mod_name in ("cv2", "easyocr", "numpy", "pyclick", "pyperclip", "dictor", "discord", "playsound3", "playsound", "PIL", "PIL.Image"):
        if mod_name not in sys.modules:
            stub = types.ModuleType(mod_name)
            if mod_name == "cv2":
                stub.TM_CCOEFF_NORMED = 5
            elif mod_name == "pyclick":
                stub.HumanClicker = MagicMock
                stub.HumanCurve = MagicMock
            elif mod_name == "dictor":
                def _dictor(data, path, default=None, checknone=False):
                    cur = data
                    for part in path.split("."):
                        if isinstance(cur, dict) and part in cur:
                            cur = cur[part]
                        else:
                            return default
                    return default if (checknone and cur is None) else cur
                stub.dictor = _dictor
            elif mod_name == "easyocr":
                stub.Reader = MagicMock
            elif mod_name == "PIL.Image":
                stub.Image = object
            elif mod_name == "pyperclip":
                stub.paste = MagicMock(return_value="")
                stub.copy = MagicMock()
            elif mod_name == "numpy":
                stub.ndarray = object
            sys.modules[mod_name] = stub

    # Provide minimal utils.settings stub if settings.json does not exist on disk.
    if "utils.settings" not in sys.modules:
        settings_mod = types.ModuleType("utils.settings")

        class _Settings:
            debug_mode = False
            use_first_notch = False
            confidence = 0.8
            confidence_all = 0.8
            custom_scale = 1.0
            farming_mode = "Raid"
            mission_name = "Lvl 200 Tiamat Aura Omega"
            item_amount_to_farm = 1
            enable_auto_exit_raid = False
            enable_no_timeout = False
            raid_use_existing_filters = False
            raid_enable_ocr_match = True
            enable_smart_battle_v2 = True
            enable_auto_guard_on_omen = True
            enable_auto_fated_chain = True
            save_fated_chain_for_omen = True
            enable_in_game_auto_guard = False
            enable_bezier_curve_mouse_movement = False
            custom_mouse_speed = 0.1
            mouse_smoothness = 2.0
            window_left = None
            window_top = None
            window_width = None
            window_height = None
            additional_calibration_required = False
            home_button_location = (100, 100)

        settings_mod.Settings = _Settings
        sys.modules["utils.settings"] = settings_mod


_install_headless_stubs()

from bot.battle_v2 import (  # noqa: E402
    BattleV2,
    OmenInfo,
    classify_omen_text,
    extract_omen_rules,
    match_omen_rule,
    parse_guard_targets,
)
from bot.game_modes.raid import Raid  # noqa: E402
from utils.parser import Parser  # noqa: E402
from utils.settings import Settings  # noqa: E402


class TestRaidFinder2026(unittest.TestCase):
    def test_2026_raids_present_in_backend_and_frontend_data(self):
        with open(os.path.join(REPO_ROOT, "src", "data", "data.json"), encoding="utf-8") as fh:
            frontend_raids = json.load(fh)["Raid"]

        expected_new_raids = [
            "Lvl 150 Legion Void",
            "Lvl 200 Tiamat Aura Omega",
            "Lvl 200 Colossus Ira Omega",
            "Lvl 200 Leviathan Mare Omega",
            "Lvl 200 Yggdrasil Arbos Omega",
            "Lvl 200 Luminiera Credo Omega",
            "Lvl 200 Celeste Ater Omega",
            "Prosperity Verboten: Belmervolk",
            "Mortality Verboten: Nihuyvintae",
            "Desire Verboten: Narophirmidas",
            "Liberation Verboten: Macutanmacar",
            "Knowledge Verboten: Papahlukruva",
            "Sanctity Verboten: Zamalvoch",
            "Lvl 250 Lucilius",
            "Lvl 250 The World",
            "Lvl 275 Mugen",
            "Lvl 275 Diaspora",
            "Lvl 275 Siegfried",
            "Lvl 275 Seofon",
            "Lvl 275 Cosmos",
            "Lvl 275 Agastia",
            "Martial Mastery Trial",
            "Esoteric Mastery Trial",
            "Virtuosic Mastery Trial",
            "Prosperity Verboten: Belmervolk (Hard)",
            "Mortality Verboten: Nihuyvintae (Hard)",
            "Knowledge Verboten: Papahlukruva (Hard)",
            "Sanctity Verboten: Zamalvoch (Hard)",
            "Lvl 300 Super Ultimate Bahamut",
            "Lvl 325 Hexachromatic Hierarch",
            "Lvl 325 Dark Rapture Zero",
            "Destruction Incarnate",
        ]

        for name in expected_new_raids:
            self.assertIn(name, Raid._list_of_raids, f"Missing in Raid._list_of_raids: {name}")
            self.assertIn(name, frontend_raids, f"Missing in src/data/data.json: {name}")
            parts = Raid._list_of_raids[name].split(",")
            self.assertEqual(len(parts), 3, f"Bad coordinate format for {name}")
            tab, grid, lst = [int(p) for p in parts]
            self.assertIn(tab, (1, 2))
            self.assertGreaterEqual(grid, 1)
            self.assertLessEqual(grid, 18)
            self.assertGreaterEqual(lst, 1)

    def test_compute_grid_cell_wraps_three_columns(self):
        self.assertEqual(Raid.compute_grid_cell(1), (0, 0))
        self.assertEqual(Raid.compute_grid_cell(2), (0, 1))
        self.assertEqual(Raid.compute_grid_cell(3), (0, 2))
        self.assertEqual(Raid.compute_grid_cell(4), (1, 0))
        self.assertEqual(Raid.compute_grid_cell(6), (1, 2))
        self.assertEqual(Raid.compute_grid_cell(11), (3, 1))
        self.assertEqual(Raid.compute_grid_cell(15), (4, 2))
        self.assertEqual(Raid.compute_grid_cell(16), (5, 0))
        self.assertEqual(Raid.compute_grid_cell(18), (5, 2))
        with self.assertRaises(ValueError):
            Raid.compute_grid_cell(0)

    def test_match_raid_ocr_entry_matches_noisy_labels(self):
        entries = [
            ((120, 180), "Lvl 200 Tiamat Aura Omega", 0.91),
            ((120, 240), "Lvl 200 Colossus Ira Omega", 0.89),
            ((120, 300), "Lvl 325 Hexachromatic Hierarch", 0.84),
            ((120, 360), "Lvl 325 Dark Rapture Zero", 0.88),
            ((120, 420), "Prosperity Verboten: Belmervolk", 0.86),
            ((120, 480), "Prosperity Verboten: Belmervolk (Hard)", 0.85),
            ((120, 540), "Destruction Incarnate", 0.90),
        ]
        self.assertEqual(Raid.match_raid_ocr_entry("Lvl 200 Tiamat Aura Omega", entries), (120, 180))
        self.assertEqual(Raid.match_raid_ocr_entry("Lvl 200 Colossus Ira Omega", entries), (120, 240))
        self.assertEqual(Raid.match_raid_ocr_entry("Lvl 325 Hexachromatic Hierarch", entries), (120, 300))
        self.assertEqual(Raid.match_raid_ocr_entry("Lvl 325 Dark Rapture Zero", entries), (120, 360))
        self.assertEqual(Raid.match_raid_ocr_entry("Prosperity Verboten: Belmervolk", entries), (120, 420))
        self.assertEqual(Raid.match_raid_ocr_entry("Prosperity Verboten: Belmervolk (Hard)", entries), (120, 480))
        self.assertEqual(Raid.match_raid_ocr_entry("Destruction Incarnate", entries), (120, 540))
        self.assertIsNone(Raid.match_raid_ocr_entry("Lvl 275 Agastia", entries))


class TestSmartBattleV2(unittest.TestCase):
    def setUp(self):
        BattleV2.reset_turn_state()
        Settings.enable_auto_guard_on_omen = True
        Settings.enable_auto_fated_chain = True
        Settings.save_fated_chain_for_omen = True

    def test_classify_omen_text_categories_and_values(self):
        self.assertEqual(classify_omen_text([]).active, False)

        fc = classify_omen_text(["Activate Fated Chain"])
        self.assertTrue(fc.active)
        self.assertEqual(fc.category, "fated_chain")

        fc_jp = classify_omen_text(["フェイテッドチェインを発動"])
        self.assertEqual(fc_jp.category, "fated_chain")

        hits = classify_omen_text(["Deal damage 36 hits"])
        self.assertEqual(hits.category, "hit_count")
        self.assertEqual(hits.required_value, 36)

        skill_dmg = classify_omen_text(["Deal 15,000,000 skill DMG"])
        self.assertEqual(skill_dmg.category, "skill_damage")
        self.assertEqual(skill_dmg.required_value, 15000000)

        ca_dmg = classify_omen_text(["Deal 10,000,000 charge attack damage"])
        self.assertEqual(ca_dmg.category, "ca_damage")
        self.assertEqual(ca_dmg.required_value, 10000000)

        ca_cnt = classify_omen_text(["Use Charge Attack 5 times"])
        self.assertEqual(ca_cnt.category, "ca_count")
        self.assertEqual(ca_cnt.required_value, 5)

        skill_cnt = classify_omen_text(["Use 5 skills"])
        self.assertEqual(skill_cnt.category, "skill_count")
        self.assertEqual(skill_cnt.required_value, 5)

        debuff = classify_omen_text(["Inflict 10 debuffs"])
        self.assertEqual(debuff.category, "debuff_count")
        self.assertEqual(debuff.required_value, 10)

        dispel = classify_omen_text(["Remove 2 buffs"])
        self.assertEqual(dispel.category, "dispel_count")
        self.assertEqual(dispel.required_value, 2)

        ta = classify_omen_text(["Triple Attack 4 times"])
        self.assertEqual(ta.category, "triple_attack")
        self.assertEqual(ta.required_value, 4)

        dmg = classify_omen_text(["Deal 2,000,000 DMG"])
        self.assertEqual(dmg.category, "damage")
        self.assertEqual(dmg.required_value, 2000000)

        uncancelable = classify_omen_text(["Cannot cancel this special attack"])
        self.assertTrue(uncancelable.active)
        self.assertEqual(uncancelable.category, "uncancelable")
        self.assertFalse(uncancelable.is_cancelable)

    def test_extract_and_match_omen_rules(self):
        script = [
            "// Header comment",
            "OnOmen(fated chain):",
            "    fatedchain",
            "end",
            "OnOmen(hit_count):",
            "    character1.useSkill(2) // inline comment",
            "end",
            "OnOmen(vivid fire):",
            "    summon(1)",
            "end",
            "OnOmen(any):",
            "    guardall",
            "end",
            "Turn 1:",
            "    character1.useSkill(1)",
            "end",
        ]
        remaining, rules = extract_omen_rules(script)
        self.assertIn("Turn 1:", remaining)
        self.assertIn("fated_chain", rules)
        self.assertEqual(rules["hit_count"], ["character1.useskill(2)"])
        self.assertEqual(rules["vivid fire"], ["summon(1)"])
        self.assertEqual(rules["any"], ["guardall"])

        omen_fc = OmenInfo(active=True, raw_text="Fated Chain", category="fated_chain", required_value=1, is_cancelable=True)
        self.assertEqual(match_omen_rule(omen_fc, rules), ("fated_chain", ["fatedchain"]))

        omen_kw = OmenInfo(active=True, raw_text="Vivid Fire special", category="unknown", required_value=None, is_cancelable=True)
        self.assertEqual(match_omen_rule(omen_kw, rules), ("vivid fire", ["summon(1)"]))

        omen_other = OmenInfo(active=True, raw_text="Remove 3 buffs", category="dispel_count", required_value=3, is_cancelable=True)
        self.assertEqual(match_omen_rule(omen_other, rules), ("any", ["guardall"]))

    def test_parse_guard_targets(self):
        self.assertEqual(parse_guard_targets("guardall"), [1, 2, 3, 4])
        self.assertEqual(parse_guard_targets("guard(all)"), [1, 2, 3, 4])
        self.assertEqual(parse_guard_targets("guard(3, 1, 3)"), [1, 3])
        self.assertEqual(parse_guard_targets("character2.guard"), [2])
        self.assertEqual(parse_guard_targets("attack"), [])

    def test_handle_turn_omen_decision_paths(self):
        executed = []
        atk = (800, 500)

        # 1. Custom OnOmen rule cancels omen -> no Guard All fallback.
        omen_active = OmenInfo(active=True, raw_text="Deal 36 hits", category="hit_count", required_value=36, is_cancelable=True)
        omen_cleared = OmenInfo(active=False, raw_text="", category="none", required_value=None, is_cancelable=False)
        with patch.object(BattleV2, "detect_omen", side_effect=[omen_active, omen_cleared]), \
             patch.object(BattleV2, "guard_all") as mock_guard_all:
            res = BattleV2.handle_turn_omen(atk, {"hit_count": ["character1.useskill(2)"]}, executed.append)
            self.assertEqual(executed, ["character1.useskill(2)"])
            mock_guard_all.assert_not_called()
            self.assertFalse(res.active)

        # 2. Custom rule fails to clear omen -> falls back to Guard All.
        executed.clear()
        with patch.object(BattleV2, "detect_omen", side_effect=[omen_active, omen_active]), \
             patch.object(BattleV2, "guard_all") as mock_guard_all:
            BattleV2.handle_turn_omen(atk, {"hit_count": ["character1.useskill(2)"]}, executed.append)
            mock_guard_all.assert_called_once_with(atk)

        # 3. Fated Chain omen with auto FC enabled calls activate_fated_chain.
        omen_fc = OmenInfo(active=True, raw_text="Activate Fated Chain", category="fated_chain", required_value=1, is_cancelable=True)
        with patch.object(BattleV2, "detect_omen", side_effect=[omen_fc, omen_cleared]), \
             patch.object(BattleV2, "activate_fated_chain", return_value=True) as mock_fc, \
             patch.object(BattleV2, "guard_all") as mock_guard_all:
            BattleV2.handle_turn_omen(atk, {}, executed.append)
            mock_fc.assert_called_once_with(atk)
            mock_guard_all.assert_not_called()

        # 4. Unmatched omen triggers Guard All directly.
        with patch.object(BattleV2, "detect_omen", return_value=omen_active), \
             patch.object(BattleV2, "guard_all") as mock_guard_all:
            BattleV2.handle_turn_omen(atk, {}, executed.append)
            mock_guard_all.assert_called_once_with(atk)

    def test_parser_supports_v2_commands_and_strips_onomen(self):
        script = [
            "OnOmen(fated_chain):",
            "    fatedchain",
            "end",
            "https://game.granbluefantasy.jp/#quest/supporter/305231/1/0/45",
            "supportSummon:celeste_omega",
            "repeat:1",
            "character1.guard",
            "guard(2,4)",
            "guardall",
            "fatedchain",
            "enableautoguard",
            "smartv2",
        ]
        parsed = Parser.parse_battles(script)
        self.assertEqual(len(parsed), 1)
        actions = [name for name, _ in parsed[0][1]]
        self.assertEqual(actions, ["guard", "guard", "guardall", "fatedchain", "enableautoguard", "smartv2"])
        self.assertEqual(parsed[0][1][0][1], {"targets": [1]})
        self.assertEqual(parsed[0][1][1][1], {"targets": [2, 4]})


if __name__ == "__main__":
    unittest.main()
