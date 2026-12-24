import random
import re
from typing import List, Optional, Tuple
from utils.settings import Settings
from utils.message_log import MessageLog
from utils.image_utils import ImageUtils
from utils.mouse_utils import MouseUtils
from bot.combat_mode import CombatMode


class RaidException(Exception):
    def __init__(self, message):
        super().__init__(message)


class Raid:
    """
    Provides the navigation and any necessary utility functions to handle the Raid game mode.
    Updated for the 2026 In-Game Raid Finder roster (through 9★ Impossible and Unlimited/Versusia Genesis).
    """

    _raids_joined = 0
    _GRID_SECTIONS = [
        [1, 2, 3],
        [4, 5, 6],
        [7, 8, 9],
        [10, 11, 12],
        [13, 14, 15],
        [16, 17, 18],
    ]

    # List of supported raids in the format of "X,Y,Z":
    # X = 1 for Standard tab or 2 for Impossible tab.
    # Y = Position in the 3xN grid reading from left to right, top to bottom.
    # Z = Position in the list reading from top to bottom.
    _list_of_raids = {
        ########## Standard Tab ##########
        # 2 stars (Omega)
        "Lvl 50 Tiamat Omega": "1,2,1",
        "Lvl 70 Colossus Omega": "1,2,2",
        "Lvl 60 Leviathan Omega": "1,2,3",
        "Lvl 60 Yggdrasil Omega": "1,2,4",
        "Lvl 75 Luminiera Omega": "1,2,5",
        "Lvl 75 Celeste Omega": "1,2,6",

        # 3 stars (Tier 2 Summons)
        "Lvl 100 Athena": "1,3,1",
        "Lvl 100 Grani": "1,3,2",
        "Lvl 100 Baal": "1,3,3",
        "Lvl 100 Garuda": "1,3,4",
        "Lvl 100 Odin": "1,3,5",
        "Lvl 100 Lich": "1,3,6",

        # 4 stars
        "Lvl 100 Grand Order": "1,4,1",
        "Lvl 100 Proto Bahamut": "1,4,2",
        "Lvl 100 Huanglong": "1,4,3",
        "Lvl 100 Qilin": "1,4,4",

        # 5 stars (Primarchs)
        "Lvl 100 Michael": "1,5,1",
        "Lvl 100 Gabriel": "1,5,2",
        "Lvl 100 Uriel": "1,5,3",
        "Lvl 100 Raphael": "1,5,4",

        # 6 stars (Ultimate)
        "Lvl 150 Ultimate Bahamut": "1,6,1",

        ########## Impossible Tab (2026 Layout) ##########
        # Grid 1: 1 star (Omega HL)
        "Lvl 100 Tiamat Omega Ayr": "2,1,1",
        "Lvl 100 Colossus Omega": "2,1,2",
        "Lvl 100 Leviathan Omega": "2,1,3",
        "Lvl 100 Yggdrasil Omega": "2,1,4",
        "Lvl 100 Luminiera Omega": "2,1,5",
        "Lvl 100 Celeste Omega": "2,1,6",

        # Grid 2: 2 stars (Regalia / Omega II)
        "Lvl 120 Shiva": "2,2,1",
        "Lvl 120 Europa": "2,2,2",
        "Lvl 120 Godsworn Alexiel": "2,2,3",
        "Lvl 120 Grimnir": "2,2,4",
        "Lvl 120 Metatron": "2,2,5",
        "Lvl 120 Avatar": "2,2,6",
        "Lvl 110 Rose Queen": "2,2,7",

        # Grid 3: 2 stars (Ennead)
        "Lvl 120 Atum": "2,3,1",
        "Lvl 120 Tefnut": "2,3,2",
        "Lvl 120 Bennu": "2,3,3",
        "Lvl 120 Ra": "2,3,4",
        "Lvl 120 Horus": "2,3,5",
        "Lvl 120 Osiris": "2,3,6",

        # Grid 4: 3 stars (Malice & Menace)
        "Lvl 150 Tiamat Malice": "2,4,1",
        "Lvl 150 Leviathan Malice": "2,4,2",
        "Lvl 150 Phronesis": "2,4,3",
        "Lvl 150 Luminiera Malice": "2,4,4",
        "Lvl 150 Anima-Animus Core": "2,4,5",
        "Lvl 150 Legion Void": "2,4,6",

        # Grid 5: 4 stars
        "Huanglong & Qilin (Impossible)": "2,5,1",
        "Lvl 150 Lucilius": "2,5,2",
        "The Four Primarchs": "2,5,3",
        "Lvl 200 Lindwurm": "2,5,4",

        # Grid 6: 5 stars (Omega Rebirth / Magna 3)
        "Lvl 200 Tiamat Aura Omega": "2,6,1",
        "Lvl 200 Colossus Ira Omega": "2,6,2",
        "Lvl 200 Leviathan Mare Omega": "2,6,3",
        "Lvl 200 Yggdrasil Arbos Omega": "2,6,4",
        "Lvl 200 Luminiera Credo Omega": "2,6,5",
        "Lvl 200 Celeste Ater Omega": "2,6,6",

        # Grid 7: 5 stars (Six Dragons)
        "Lvl 200 Wilnas": "2,7,1",
        "Lvl 200 Wamdus": "2,7,2",
        "Lvl 200 Galleon": "2,7,3",
        "Lvl 200 Ewiyar": "2,7,4",
        "Lvl 200 Lu Woh": "2,7,5",
        "Lvl 200 Fediel": "2,7,6",

        # Grid 8: 6 stars (Nightmare)
        "Lvl 150 Proto Bahamut": "2,8,1",
        "Lvl 200 Akasha": "2,8,2",
        "Lvl 200 Grand Order": "2,8,3",
        "Lvl 200 Ultimate Bahamut": "2,8,4",

        # Grid 9: 6 stars (Odious)
        "Prosperity Verboten: Belmervolk": "2,9,1",
        "Mortality Verboten: Nihuyvintae": "2,9,2",
        "Desire Verboten: Narophirmidas": "2,9,3",
        "Liberation Verboten: Macutanmacar": "2,9,4",
        "Knowledge Verboten: Papahlukruva": "2,9,5",
        "Sanctity Verboten: Zamalvoch": "2,9,6",

        # Grid 10: 7 stars (Astral + The World)
        "Lvl 250 Lucilius": "2,10,1",
        "Lvl 250 Beelzebub": "2,10,2",
        "Lvl 250 Belial": "2,10,3",
        "Lvl 250 The World": "2,10,4",

        # Grid 11: 7 stars (Revans)
        "Lvl 275 Mugen": "2,11,1",
        "Lvl 275 Diaspora": "2,11,2",
        "Lvl 275 Siegfried": "2,11,3",
        "Lvl 275 Seofon": "2,11,4",
        "Lvl 275 Cosmos": "2,11,5",
        "Lvl 275 Agastia": "2,11,6",

        # Grid 12: 7 stars (Mastery Trials)
        "Martial Mastery Trial": "2,12,1",
        "Esoteric Mastery Trial": "2,12,2",
        "Virtuosic Mastery Trial": "2,12,3",

        # Grid 13: 7 stars (Odious Hard)
        "Prosperity Verboten: Belmervolk (Hard)": "2,13,1",
        "Mortality Verboten: Nihuyvintae (Hard)": "2,13,2",
        "Knowledge Verboten: Papahlukruva (Hard)": "2,13,3",
        "Sanctity Verboten: Zamalvoch (Hard)": "2,13,4",

        # Grid 14: 8 stars (Super Ultimate)
        "Lvl 300 Super Ultimate Bahamut": "2,14,1",

        # Grid 15: 9 stars (Impossible)
        "Lvl 325 Hexachromatic Hierarch": "2,15,1",
        "Lvl 325 Dark Rapture Zero": "2,15,2",

        # Grid 16: Unlimited (Versusia Genesis)
        "Destruction Incarnate": "2,16,1",

        # TODO: ROTB raids are event-specific and appear temporarily in the raid finder.
    }

    @staticmethod
    def compute_grid_cell(grid_pos: int) -> Tuple[int, int]:
        """Convert a 1-indexed raid category grid position into 0-indexed (row, col) for a 3-column grid."""
        if grid_pos < 1:
            raise ValueError(f"grid_pos must be >= 1, got {grid_pos}")
        return (grid_pos - 1) // 3, (grid_pos - 1) % 3

    @staticmethod
    def _normalize_raid_name(text: str) -> str:
        """Strip level prefixes, punctuation, and extra spaces for resilient OCR matching."""
        lowered = text.lower()
        lowered = re.sub(r"\blvl?\s*\d+\b", " ", lowered)
        lowered = re.sub(r"\(\s*impossible\s*\)", " ", lowered)
        lowered = re.sub(r"[^a-z0-9]+", " ", lowered)
        return re.sub(r"\s+", " ", lowered).strip()

    @staticmethod
    def match_raid_ocr_entry(
        mission_name: str,
        ocr_entries: List[Tuple[Tuple[int, int], str, float]],
    ) -> Optional[Tuple[int, int]]:
        """Find the best-matching OCR entry coordinates for a raid name.

        Args:
            mission_name: Target raid name from settings.
            ocr_entries: List of ((cx, cy), text, confidence) from ImageUtils.read_text_in_region.

        Returns:
            Best matching (cx, cy) coordinate, or None if no confident match is found.
        """
        target = Raid._normalize_raid_name(mission_name)
        if not target:
            return None

        target_is_hard = "hard" in target.split()
        target_tokens = [tok for tok in target.split() if len(tok) >= 3]
        if not target_tokens:
            target_tokens = target.split()
        target_token_set = set(target_tokens)

        best_score = 0.0
        best_coords: Optional[Tuple[int, int]] = None

        for coords, raw_text, conf in ocr_entries:
            candidate = Raid._normalize_raid_name(raw_text)
            if not candidate or conf < 0.25:
                continue

            # Distinguish Odious normal vs (Hard) variants carefully.
            cand_is_hard = "hard" in candidate.split()
            if target_is_hard != cand_is_hard and ("verboten" in target or "hard" in target):
                continue

            if target == candidate:
                score = 1.0
            elif target in candidate or (len(candidate) >= 6 and candidate in target):
                score = 0.85
            else:
                cand_tokens = set(candidate.split())
                overlap = len(target_token_set & cand_tokens)
                if overlap == 0:
                    continue
                score = overlap / max(len(target_token_set), 1)
                # Penalize very noisy short partial matches unless most tokens match.
                if overlap == 1 and len(target_token_set) >= 3:
                    score *= 0.45

            # Small tie-break for OCR confidence.
            total_score = score + min(conf, 1.0) * 0.05
            if score >= 0.55 and total_score > best_score:
                best_score = total_score
                best_coords = coords

        return best_coords

    @staticmethod
    def _check_for_joined_raids():
        """Check and update the number of raids currently joined.

        Returns:
            None
        """
        from bot.game import Game

        # Make the Recent tab active.
        Game.find_and_click_button("raid_tab_recent")

        # Find out the number of currently joined raids.
        joined_locations = ImageUtils.find_all("joined")

        if joined_locations is not None:
            Raid._raids_joined = len(joined_locations)
            MessageLog.print_message(f"\n[RAID] There are currently {Raid._raids_joined} raids joined.")

        return None

    @staticmethod
    def _clear_joined_raids():
        """Begin process to wait out the joined raids if there are 3 or more currently active.

        Returns:
            None
        """
        from bot.game import Game

        # If the maximum number of raids has been joined, collect any pending rewards with a interval of 30 seconds in between until the number of joined raids is below 3.
        while Raid._raids_joined >= 3:
            MessageLog.print_message(f"\n[RAID] Maximum raids of 3 has been joined. Waiting 30 seconds to see if any finish.")
            Game.wait(30)

            Game.go_back_home(confirm_location_check = True)
            Game.find_and_click_button("quest")

            if Game.check_for_pending():
                Game.find_and_click_button("quest")
                Game.wait(3.0)

            Game.find_and_click_button("raid")
            Game.wait(3.0)
            Raid._check_for_joined_raids()

        return None

    @staticmethod
    def _select_raid_checkbox_in_modal(list_pos: int):
        """Select a raid filter checkbox using OCR name matching first, falling back to list index."""
        from bot.game import Game

        anchor_pos = ImageUtils.find_button("raid_select_difficulty", tries = 3, suppress_error = True)
        modal_region: Optional[Tuple[int, int, int, int]] = None
        if anchor_pos is not None:
            modal_region = (max(0, anchor_pos[0] - 200), max(0, anchor_pos[1]), 480, 520)

        for scroll_attempt in range(3):
            checkboxes = ImageUtils.find_all("raid_filter_checkbox")

            if Settings.raid_enable_ocr_match:
                ocr_entries = ImageUtils.read_text_in_region(modal_region)
                matched_coords = Raid.match_raid_ocr_entry(Settings.mission_name, ocr_entries)
                if matched_coords is not None:
                    MessageLog.print_message(f"[RAID] OCR matched '{Settings.mission_name}' at {matched_coords}.")
                    if checkboxes:
                        closest = min(checkboxes, key = lambda cb: abs(cb[1] - matched_coords[1]))
                        if abs(closest[1] - matched_coords[1]) <= 40:
                            MouseUtils.move_and_click_point(closest[0], closest[1], "raid_filter_checkbox")
                            return True
                    # Click slightly to the row center if no checkbox template aligned.
                    MouseUtils.move_and_click_point(matched_coords[0], matched_coords[1], "raid_filter_checkbox")
                    return True

            if checkboxes and 1 <= list_pos <= len(checkboxes):
                target_cb = checkboxes[list_pos - 1]
                MessageLog.print_message(f"[RAID] Selecting raid checkbox #{list_pos} at {target_cb}.")
                MouseUtils.move_and_click_point(target_cb[0], target_cb[1], "raid_filter_checkbox")
                return True

            if scroll_attempt < 2:
                MessageLog.print_message("[RAID] Raid entry not visible yet; scrolling filter list down...")
                MouseUtils.scroll_screen_from_home_button(-400)
                Game.wait(0.75)

        raise RaidException(f"Failed to locate raid filter checkbox for '{Settings.mission_name}' (list_pos={list_pos}).")

    @staticmethod
    def _join_raid():
        """Start the process to join a raid using the in-game Raid Finder Filters."""
        from bot.game import Game

        # Current location should be at the Backup Requests screen with the 'Recent' and 'Finder' tabs.
        Game.find_and_click_button("raid_tab_finder")

        if Settings.raid_use_existing_filters:
            MessageLog.print_message("[RAID] Using existing in-game Raid Finder filters (skipping filter setup).")
        else:
            if Settings.mission_name not in Raid._list_of_raids:
                raise RaidException(
                    f"Unsupported raid '{Settings.mission_name}'. Enable 'Use Existing In-Game Raid Finder Filters' or update Raid._list_of_raids."
                )

            # Go to the 'Set Filters' popup and clear all selected filters.
            Game.find_and_click_button("raid_set_filters")
            while Game.find_and_click_button("raid_filter_clear"):
                MessageLog.print_message("[RAID] Cleared a filter from the list.")
                Game.wait(1.0)

            # Open the first filter slot.
            Game.find_and_click_button("raid_filter_1", x_offset = 100)
            tab_pos, grid_pos, list_pos = [int(v) for v in Raid._list_of_raids[Settings.mission_name].split(",")]

            # Select the difficulty tab.
            if tab_pos == 1:
                MessageLog.print_message("[RAID] Selecting Standard difficulty tab.")
                Game.find_and_click_button("raid_difficulty_standard", suppress_error = True)
            else:
                MessageLog.print_message("[RAID] Selecting Impossible difficulty tab.")
                Game.find_and_click_button("raid_difficulty_impossible", suppress_error = True)

            # Compute 3-column (row, col) coordinates and scroll modal for deeper grids (rows >= 3).
            row, col = Raid.compute_grid_cell(grid_pos)
            anchor_x_offset = 130
            anchor_y_offset = 75
            anchor_pos = ImageUtils.find_button("raid_select_difficulty")
            if anchor_pos is None:
                raise RaidException("Failed to locate the Raid Finder difficulty selector popup.")

            visible_row = row
            if row >= 3:
                scroll_steps = row - 2
                MessageLog.print_message(f"[RAID] Scrolling Raid Finder grid down for row {row + 1} ({scroll_steps} step(s)).")
                MouseUtils.scroll_screen_from_home_button(-260 * scroll_steps)
                Game.wait(0.6)
                visible_row = 2

            category_x = anchor_pos[0] - 125 + anchor_x_offset * col
            category_y = anchor_pos[1] + 195 + anchor_y_offset * (visible_row - 1)
            MouseUtils.move_and_click_point(category_x, category_y, "template_raid_category")
            Game.wait(0.5)

            # Select the raid checkbox via OCR matching (with index fallback).
            Raid._select_raid_checkbox_in_modal(list_pos)
            Game.wait(0.25)
            Game.find_and_click_button("ok")
            Game.wait(0.50)
            Game.find_and_click_button("close")
            Game.wait(0.50)

        # Join the first available raid in the Finder list (honoring enable_no_timeout).
        tries = 100
        recovery_time = 15
        while tries > 0 or Settings.enable_no_timeout:
            positions = ImageUtils.find_all("raid_time_remaining")
            if len(positions) > 0:
                MouseUtils.move_and_click_point(positions[0][0], positions[0][1], "raid_time_remaining")
                MessageLog.print_message("[RAID] Successfully joined a raid.")
                break
            else:
                if not Settings.enable_no_timeout:
                    tries -= 1
                    if tries <= 0:
                        raise RaidException(f"No raids have been found for a considerable amount of time for {Settings.mission_name}. Exiting now...")

                sleep_time = random.randint(5, recovery_time)
                remaining = "unlimited" if Settings.enable_no_timeout else str(tries)
                MessageLog.print_message(f"[RAID] No raids found in the list. Waiting {sleep_time} seconds before refreshing ({remaining} tries remaining).")
                Game.wait(sleep_time)
                Game.find_and_click_button("reload", tries = 1, suppress_error = True)
                Game.wait(1.0)

    @staticmethod
    def _navigate():
        """Navigates to the specified Raid.

        Returns:
            None
        """
        from bot.game import Game

        MessageLog.print_message(f"\n[RAID] Beginning process to navigate to the raid: {Settings.mission_name}...")

        # Head to the Home screen.
        Game.go_back_home(confirm_location_check = True)

        # Then navigate to the Quest screen.
        Game.find_and_click_button("quest")

        Game.wait(3.0)

        # Check for the "You retreated from the raid battle" popup.
        if ImageUtils.confirm_location("you_retreated_from_the_raid_battle", tries = 3):
            Game.find_and_click_button("ok")

        # Check for any Pending Battles popup.
        if Game.check_for_pending():
            Game.find_and_click_button("quest")

        # Now navigate to the Raid screen.
        Game.find_and_click_button("raid")

        if ImageUtils.confirm_location("raid"):
            # Check for any joined raids and if the max number of raids joined was reached, clear them.
            Raid._check_for_joined_raids()
            Raid._clear_joined_raids()

            Raid._join_raid()
        else:
            raise RaidException("Failed to reach the Backup Requests screen.")

    @staticmethod
    def start(first_run: bool):
        """Starts the process to complete a run for Raid Farming Mode and returns the number of items detected.

        Args:
            first_run (bool): Flag that determines whether or not to run the navigation process again. Should be False if the Farming Mode supports the "Play Again" feature for repeated runs.

        Returns:
            None
        """
        from bot.game import Game

        # Start the navigation process.
        if first_run:
            Raid._navigate()
        else:
            # Check for Pending Battles and then perform navigation again.
            Game.check_for_pending()
            Raid._navigate()

        # Check if the bot is at the Summon Selection screen.
        if ImageUtils.confirm_location("select_a_summon", tries = 30):
            summon_check = Game.select_summon(Settings.summon_list, Settings.summon_element_list)

            if summon_check:
                # Select the Party.
                if Game.find_party_and_start_mission(Settings.group_number, Settings.party_number):
                    # Handle the rare case where joining the Raid after selecting the Summon and Party led the bot to the Quest Results screen with no loot to collect.
                    if ImageUtils.confirm_location("no_loot", disable_adjustment = True):
                        MessageLog.print_message("\n[RAID] Seems that the Raid just ended. Moving back to the Home screen and joining another Raid...")
                    elif CombatMode.start_combat_mode():
                        Game.collect_loot(is_completed = True)
                else:
                    MessageLog.print_message("\n[RAID] Seems that the Raid ended before the bot was able to join. Now looking for another Raid to join...")
        else:
            raise RaidException("Failed to arrive at the Summon Selection screen.")

        return None
