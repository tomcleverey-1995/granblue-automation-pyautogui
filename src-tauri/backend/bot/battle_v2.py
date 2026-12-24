from dataclasses import dataclass
import re
from typing import Callable, Dict, List, Optional, Set, Tuple


@dataclass
class OmenInfo:
    """Structured representation of an active Battle System V2 Omen."""

    active: bool
    raw_text: str = ""
    category: str = "none"
    required_value: Optional[int] = None
    is_cancelable: bool = True


_OMEN_NONE = OmenInfo(active=False, raw_text="", category="none", required_value=None, is_cancelable=False)

_LINE_COMMENT_RE = re.compile(r"(//|#).*$")
_ON_OMEN_HEADER_RE = re.compile(r"^onomen\s*\(([^)]*)\)\s*:\s*$", re.IGNORECASE)
_NUMBER_RE = re.compile(r"(\d[\d,\.]*)")


def _strip_comment(line: str) -> str:
    return _LINE_COMMENT_RE.sub("", line).strip()


def _extract_first_int(text: str) -> Optional[int]:
    """Extract the first meaningful integer threshold from omen text (e.g. '36 hits' -> 36, '2,000,000 DMG' -> 2000000)."""
    match = _NUMBER_RE.search(text)
    if not match:
        return None
    raw = match.group(1).replace(",", "").replace(".", "")
    try:
        return int(raw)
    except ValueError:
        return None


def classify_omen_text(lines: List[str]) -> OmenInfo:
    """Classify OCR lines from the Battle System V2 Omen area into an OmenInfo object.

    Supports common English and Japanese omen descriptions (including Revans, Hexa, and DRZ).
    """
    cleaned = [line.strip() for line in lines if line and line.strip()]
    if not cleaned:
        return OmenInfo(active=False, raw_text="", category="none", required_value=None, is_cancelable=False)

    raw_text = " ".join(cleaned)
    low = raw_text.lower()

    # Guard against short OCR noise that doesn't resemble an omen condition.
    if len(re.sub(r"[^a-z0-9\u3040-\u30ff\u4e00-\u9faf]", "", low)) < 3:
        return OmenInfo(active=False, raw_text=raw_text, category="none", required_value=None, is_cancelable=False)

    # Check uncancelable keywords first.
    if any(kw in low for kw in ("cannot cancel", "can't cancel", "uncancelable", "no cancel", "解除不可")):
        return OmenInfo(active=True, raw_text=raw_text, category="uncancelable", required_value=None, is_cancelable=False)

    # Fated Chain.
    if any(kw in low for kw in ("fated chain", "フェイテッドチェイン", "fc")):
        if re.search(r"\b(fated\s*chain|fc)\b", low) or "フェイテッドチェイン" in raw_text:
            return OmenInfo(active=True, raw_text=raw_text, category="fated_chain", required_value=1, is_cancelable=True)

    # Dispel / remove buff.
    if any(kw in low for kw in ("remove", "dispel", "buff", "強化効果", "消去")):
        if any(kw in low for kw in ("remove", "dispel", "強化効果", "消去")):
            return OmenInfo(active=True, raw_text=raw_text, category="dispel_count", required_value=_extract_first_int(raw_text), is_cancelable=True)

    # Debuff count.
    if any(kw in low for kw in ("debuff", "status effect", "弱体効果", "弱体")):
        return OmenInfo(active=True, raw_text=raw_text, category="debuff_count", required_value=_extract_first_int(raw_text), is_cancelable=True)

    # Triple Attack count.
    if any(kw in low for kw in ("triple attack", "トリプルアタック")) or re.search(r"\bta\b", low):
        return OmenInfo(active=True, raw_text=raw_text, category="triple_attack", required_value=_extract_first_int(raw_text), is_cancelable=True)

    # Charge Attack count / damage.
    has_ca = any(kw in low for kw in ("charge attack", "c.a.", "奥義")) or re.search(r"\bca\b", low) is not None
    has_dmg = any(kw in low for kw in ("dmg", "damage", "ダメージ"))
    if has_ca and has_dmg:
        return OmenInfo(active=True, raw_text=raw_text, category="ca_damage", required_value=_extract_first_int(raw_text), is_cancelable=True)
    if has_ca:
        return OmenInfo(active=True, raw_text=raw_text, category="ca_count", required_value=_extract_first_int(raw_text), is_cancelable=True)

    # Skill damage / skill count.
    has_skill = any(kw in low for kw in ("skill", "アビリティ"))
    if has_skill and has_dmg:
        return OmenInfo(active=True, raw_text=raw_text, category="skill_damage", required_value=_extract_first_int(raw_text), is_cancelable=True)
    if has_skill:
        return OmenInfo(active=True, raw_text=raw_text, category="skill_count", required_value=_extract_first_int(raw_text), is_cancelable=True)

    # Hit count.
    if any(kw in low for kw in ("hit", "hits", "times", "回ダメージ", "回攻撃", "ヒット")):
        return OmenInfo(active=True, raw_text=raw_text, category="hit_count", required_value=_extract_first_int(raw_text), is_cancelable=True)

    # Generic damage threshold.
    if has_dmg:
        return OmenInfo(active=True, raw_text=raw_text, category="damage", required_value=_extract_first_int(raw_text), is_cancelable=True)

    # Explicit "omen" / "cancel" / "special" banner text whose category could not be narrowed further.
    if any(kw in low for kw in ("omen", "cancel", "trigger", "予兆", "解除")):
        return OmenInfo(active=True, raw_text=raw_text, category="unknown", required_value=_extract_first_int(raw_text), is_cancelable=True)

    return OmenInfo(active=False, raw_text=raw_text, category="none", required_value=None, is_cancelable=False)


def _normalize_matcher(raw: str) -> str:
    cleaned = raw.strip().strip("\"'").lower()
    cleaned = re.sub(r"\s+", "_", cleaned) if cleaned in (
        "fated chain",
        "hit count",
        "skill damage",
        "ca damage",
        "ca count",
        "skill count",
        "debuff count",
        "dispel count",
        "triple attack",
    ) else cleaned
    return cleaned


def extract_omen_rules(script_lines: List[str]) -> Tuple[List[str], Dict[str, List[str]]]:
    """Extract reactive `OnOmen(<matcher>): ... end` blocks from combat script lines.

    Returns:
        (remaining_lines, omen_rules) where omen_rules maps normalized matcher -> list of lowercase commands.
    """
    remaining: List[str] = []
    omen_rules: Dict[str, List[str]] = {}
    in_omen_block = False
    current_matcher: Optional[str] = None
    current_commands: List[str] = []

    for original_line in script_lines:
        stripped = _strip_comment(original_line)
        lowered = stripped.lower()

        if not in_omen_block:
            header_match = _ON_OMEN_HEADER_RE.match(stripped)
            if header_match:
                in_omen_block = True
                current_matcher = _normalize_matcher(header_match.group(1))
                current_commands = []
            else:
                remaining.append(original_line)
        else:
            if lowered == "end":
                if current_matcher:
                    omen_rules[current_matcher] = current_commands
                in_omen_block = False
                current_matcher = None
                current_commands = []
            elif lowered:
                current_commands.append(lowered)

    # Flush unclosed block safely.
    if in_omen_block and current_matcher:
        omen_rules[current_matcher] = current_commands

    return remaining, omen_rules


def match_omen_rule(omen: OmenInfo, omen_rules: Dict[str, List[str]]) -> Optional[Tuple[str, List[str]]]:
    """Match an active OmenInfo against script omen_rules with deterministic priority.

    Priority:
        1. Exact omen category match.
        2. Custom keyword match contained in omen.raw_text (case-insensitive).
        3. Wildcard "any" fallback rule.
    """
    if not omen.active or not omen_rules:
        return None

    # 1. Exact category match.
    if omen.category in omen_rules:
        return omen.category, omen_rules[omen.category]

    # 2. Custom keyword substring match.
    raw_lower = omen.raw_text.lower()
    for key, commands in omen_rules.items():
        if key in ("any", omen.category):
            continue
        if key in raw_lower or key.replace("_", " ") in raw_lower:
            return key, commands

    # 3. Fallback wildcard rule.
    if "any" in omen_rules:
        return "any", omen_rules["any"]

    return None


def parse_guard_targets(command: str) -> List[int]:
    """Parse Guard command variants into a sorted list of 1-indexed character positions.

    Examples:
        "guardall" -> [1, 2, 3, 4]
        "guard(all)" -> [1, 2, 3, 4]
        "guard(1,3)" -> [1, 3]
        "character2.guard" -> [2]
    """
    cmd = command.strip().lower()
    if cmd in ("guardall", "guard(all)"):
        return [1, 2, 3, 4]

    char_match = re.match(r"^character([1-4])\.guard$", cmd)
    if char_match:
        return [int(char_match.group(1))]

    list_match = re.match(r"^guard\(([^)]+)\)$", cmd)
    if list_match:
        inner = list_match.group(1).strip()
        if inner == "all":
            return [1, 2, 3, 4]
        targets: List[int] = []
        for token in inner.split(","):
            token = token.strip()
            if token.isdigit():
                val = int(token)
                if 1 <= val <= 4 and val not in targets:
                    targets.append(val)
        return sorted(targets)

    return []


class BattleV2:
    """Smart Battle System V2 helper providing Guard, Fated Chain, Auto Guard, and Omen detection."""

    _guarding_characters: Set[int] = set()

    @staticmethod
    def reset_turn_state():
        """Reset per-turn Guard state tracking."""
        BattleV2._guarding_characters.clear()

    @staticmethod
    def is_guarding(character_number: int) -> bool:
        """Return True if the specified character (1-4) is currently marked as guarding this turn."""
        return character_number in BattleV2._guarding_characters

    @staticmethod
    def get_guard_button_coords(character_number: int, attack_location: Tuple[int, int]) -> Tuple[int, int]:
        """Compute screen coordinates for a character's Guard toggle button relative to the Attack button."""
        from utils.settings import Settings

        if character_number not in (1, 2, 3, 4):
            raise ValueError(f"character_number must be in 1..4, got {character_number}")

        if Settings.use_first_notch is False:
            x_offset = 320
            x_inc = 80
            y_offset = 185
        else:
            x_offset = 215
            x_inc = 55
            y_offset = 130

        x = attack_location[0] - x_offset + (x_inc * (character_number - 1))
        y = attack_location[1] + y_offset
        return int(x), int(y)

    @staticmethod
    def guard_character(character_number: int, attack_location: Tuple[int, int]) -> bool:
        """Toggle Guard ON for a single character if not already guarding this turn."""
        from utils.message_log import MessageLog
        from utils.mouse_utils import MouseUtils

        if attack_location is None:
            MessageLog.print_message("[BATTLE_V2] Cannot guard: Attack button location is unknown.")
            return False

        if character_number in BattleV2._guarding_characters:
            MessageLog.print_message(f"[BATTLE_V2] Character {character_number} is already guarding this turn.")
            return True

        x, y = BattleV2.get_guard_button_coords(character_number, attack_location)
        MouseUtils.move_and_click_point(x, y, "template_guard", custom_wait = 0.25)
        BattleV2._guarding_characters.add(character_number)
        MessageLog.print_message(f"[BATTLE_V2] Character {character_number} set to GUARD at ({x}, {y}).")
        return True

    @staticmethod
    def guard_all(attack_location: Tuple[int, int]) -> bool:
        """Activate Guard All using optional template button or native press-and-hold on Character 1's Guard button."""
        from bot.game import Game
        from utils.image_utils import ImageUtils
        from utils.message_log import MessageLog
        from utils.mouse_utils import MouseUtils

        if ImageUtils.has_button_template("guard_all"):
            if Game.find_and_click_button("guard_all", tries = 2, suppress_error = True):
                BattleV2._guarding_characters.update((1, 2, 3, 4))
                MessageLog.print_message("[BATTLE_V2] Activated GUARD ALL via button template.")
                return True

        if attack_location is None:
            MessageLog.print_message("[BATTLE_V2] Cannot Guard All: Attack button location is unknown.")
            return False

        x, y = BattleV2.get_guard_button_coords(1, attack_location)
        MouseUtils.move_and_hold_point(x, y, hold_seconds = 0.75)
        BattleV2._guarding_characters.update((1, 2, 3, 4))
        MessageLog.print_message(f"[BATTLE_V2] Activated GUARD ALL via press-and-hold at ({x}, {y}).")
        return True

    @staticmethod
    def activate_fated_chain(attack_location: Optional[Tuple[int, int]] = None) -> bool:
        """Attempt to activate Fated Chain when gauge is at 100%+."""
        from bot.game import Game
        from utils.image_utils import ImageUtils
        from utils.message_log import MessageLog
        from utils.mouse_utils import MouseUtils
        from utils.settings import Settings

        if ImageUtils.has_button_template("fated_chain_ready"):
            if Game.find_and_click_button("fated_chain_ready", tries = 2, suppress_error = True):
                Game.wait(0.4)
                Game.find_and_click_button("ok", tries = 2, suppress_error = True)
                MessageLog.print_message("[BATTLE_V2] Activated Fated Chain via template.")
                return True

        if attack_location is None:
            MessageLog.print_message("[BATTLE_V2] Fated Chain skipped: Attack button location is unknown.")
            return False

        # Scan the Fated Chain gauge region on the lower-left/above-character bar.
        if Settings.use_first_notch is False:
            fc_region = (max(0, attack_location[0] - 420), max(0, attack_location[1] - 40), 170, 90)
            default_fc_x = attack_location[0] - 335
            default_fc_y = attack_location[1] + 5
        else:
            fc_region = (max(0, attack_location[0] - 290), max(0, attack_location[1] - 30), 120, 65)
            default_fc_x = attack_location[0] - 230
            default_fc_y = attack_location[1] + 5

        ocr_entries = ImageUtils.read_text_in_region(fc_region)
        for coords, text, conf in ocr_entries:
            low = text.lower()
            if conf >= 0.3 and ("100" in low or "200" in low or "ready" in low or "fated" in low):
                MouseUtils.move_and_click_point(coords[0], coords[1], "template_fated_chain", custom_wait = 0.4)
                Game.find_and_click_button("ok", tries = 2, suppress_error = True)
                MessageLog.print_message(f"[BATTLE_V2] Activated Fated Chain via OCR match '{text}' at {coords}.")
                return True

        if Settings.debug_mode:
            MessageLog.print_message(f"[DEBUG] Fated Chain gauge did not appear ready (default pos: {default_fc_x}, {default_fc_y}; ocr={ocr_entries}).")
        return False

    @staticmethod
    def enable_in_game_auto_guard() -> bool:
        """Toggle GBF's built-in Auto Guard button on while using Semi/Full Auto."""
        from bot.game import Game
        from utils.image_utils import ImageUtils
        from utils.message_log import MessageLog
        from utils.mouse_utils import MouseUtils
        from utils.settings import Settings

        if ImageUtils.has_button_template("auto_guard_enabled"):
            if ImageUtils.find_button("auto_guard_enabled", tries = 1, suppress_error = True) is not None:
                MessageLog.print_message("[BATTLE_V2] In-game Auto Guard is already enabled.")
                return True

        if ImageUtils.has_button_template("auto_guard"):
            if Game.find_and_click_button("auto_guard", tries = 2, suppress_error = True):
                MessageLog.print_message("[BATTLE_V2] Enabled in-game Auto Guard via template.")
                return True

        # Fallback: scan bottom combat control strip for the "GUARD" label via OCR.
        ocr_region: Optional[Tuple[int, int, int, int]] = None
        if Settings.window_left is not None and Settings.window_top is not None and Settings.window_width is not None and Settings.window_height is not None:
            ocr_region = (
                Settings.window_left,
                Settings.window_top + int(Settings.window_height * 0.55),
                Settings.window_width,
                int(Settings.window_height * 0.45),
            )

        for coords, text, conf in ImageUtils.read_text_in_region(ocr_region):
            if conf >= 0.4 and "guard" in text.lower():
                MouseUtils.move_and_click_point(coords[0], coords[1], "template_guard", custom_wait = 0.25)
                MessageLog.print_message(f"[BATTLE_V2] Clicked Auto Guard via OCR match '{text}' at {coords}.")
                return True

        MessageLog.print_message("[BATTLE_V2] Could not locate in-game Auto Guard toggle.")
        return False

    @staticmethod
    def detect_omen(attack_location: Optional[Tuple[int, int]]) -> OmenInfo:
        """Detect and classify any currently displayed Omen above the boss."""
        from utils.image_utils import ImageUtils
        from utils.message_log import MessageLog
        from utils.settings import Settings

        if attack_location is None:
            return _OMEN_NONE

        if ImageUtils.has_button_template("omen_indicator"):
            if ImageUtils.find_button("omen_indicator", tries = 1, suppress_error = True) is None:
                return _OMEN_NONE

        if Settings.use_first_notch is False:
            region = (max(0, attack_location[0] - 430), max(0, attack_location[1] - 400), 460, 175)
        else:
            region = (max(0, attack_location[0] - 300), max(0, attack_location[1] - 280), 330, 125)

        ocr_entries = ImageUtils.read_text_in_region(region)
        lines = [text for _, text, conf in ocr_entries if conf >= 0.25]
        omen = classify_omen_text(lines)

        if omen.active:
            MessageLog.print_message(
                f"[BATTLE_V2] Detected Omen: category={omen.category}, value={omen.required_value}, cancelable={omen.is_cancelable}, text='{omen.raw_text}'"
            )
        elif Settings.debug_mode and lines:
            MessageLog.print_message(f"[DEBUG] Omen region OCR (no active omen): {lines}")

        return omen

    @staticmethod
    def handle_turn_omen(
        attack_location: Optional[Tuple[int, int]],
        omen_rules: Dict[str, List[str]],
        execute_command_fn: Callable[[str], None],
    ) -> OmenInfo:
        """Inspect the active turn for an Omen, execute matching OnOmen/FC logic, and fall back to Guard All."""
        from utils.message_log import MessageLog
        from utils.settings import Settings

        omen = BattleV2.detect_omen(attack_location)
        if not omen.active:
            if Settings.enable_auto_fated_chain and not Settings.save_fated_chain_for_omen:
                BattleV2.activate_fated_chain(attack_location)
            return omen

        attempted_cancel = False
        matched = match_omen_rule(omen, omen_rules)
        if matched is not None:
            matched_key, commands = matched
            MessageLog.print_message(f"[BATTLE_V2] Executing OnOmen({matched_key}) rule ({len(commands)} command(s)).")
            attempted_cancel = True
            for cmd in commands:
                execute_command_fn(cmd)
        elif omen.category == "fated_chain" and Settings.enable_auto_fated_chain:
            attempted_cancel = BattleV2.activate_fated_chain(attack_location)

        if Settings.enable_auto_guard_on_omen and not BattleV2._guarding_characters:
            if attempted_cancel:
                still_active = BattleV2.detect_omen(attack_location)
                if still_active.active:
                    MessageLog.print_message("[BATTLE_V2] Omen is still active after cancel attempt; activating Guard All.")
                    BattleV2.guard_all(attack_location)
                return still_active
            else:
                MessageLog.print_message("[BATTLE_V2] No cancel rule matched active Omen; activating Guard All.")
                BattleV2.guard_all(attack_location)

        return omen
