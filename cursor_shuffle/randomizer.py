"""Shuffle engine & atomic JSON settings persistence for Cursor Shuffle.

ONE random mechanism, MANY trigger situations
---------------------------------------------
Cursor Shuffle 2.0 used to offer 7 selectable "shuffle modes" (pure random,
cycle, weighted, ...). That was the wrong axis. There is exactly **one**
random mechanism — the non-repeating **Shuffle Bag**: every pool theme is
drawn once per cycle before the bag is reshuffled, and the active theme is
never drawn back-to-back. What the user chooses instead is *which situations
(trigger events) fire that single mechanism*:

``timer``     Periodic: fire every ``interval_minutes`` minutes.
``clicks``    After every N manual Shuffle presses (button / hotkey /
              ``--random``). Wayland forbids sniffing system-wide clicks,
              so the counter is fed by explicit shuffle requests.
``startup``   Once, shortly after the app starts.
``schedule``  At fixed clock times of day (``schedule_times``, "08:00,18:30").
``per_role``  On every activation, each of the 15 canonical cursor roles is
              drawn independently (its own bag) and materialised as a
              generated mixed theme.
``idle``      After ``idle_minutes`` without mouse/keyboard activity
              (needs ``xprintidle``; X11 only — the trigger is disabled
              where idle time cannot be read).

Multiple triggers may be enabled at once. ``detect_conflicts`` flags the
combinations that can fight each other (see its docstring); an automatic
cooldown (``AUTO_TRIGGER_COOLDOWN_SECONDS``) additionally prevents two auto
triggers from rotating twice within seconds of each other. Manual presses
always bypass the cooldown.

Pinned roles (``pinned_roles``: role -> theme_id) fix a single cursor
function to one specific pack: whenever a rotation happens, that role is
always taken from the pinned pack, whatever the bag drew.

Legacy ``shuffle_mode`` settings migrate once into the trigger list
(``per_click`` -> clicks trigger, ``per_role`` -> per-role trigger, the rest
-> timer trigger when ``random_enabled`` was on, plus ``random_on_start`` ->
startup trigger).
"""
from __future__ import annotations

import json
import os
import random
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

from . import LEGACY_CONFIG_DIRS

HOME = Path.home()
XDG_CONFIG_HOME = Path(os.environ.get("XDG_CONFIG_HOME", HOME / ".config"))
XDG_CACHE_HOME = Path(os.environ.get("XDG_CACHE_HOME", HOME / ".cache"))
CONFIG_DIR = XDG_CONFIG_HOME / "cursor-shuffle"
CONFIG_FILE = CONFIG_DIR / "settings.json"
CACHE_DIR = XDG_CACHE_HOME / "cursor-shuffle"

# Canonical Xcursor roles, in the order used by the classic 15-role schemes.
CANONICAL_ROLES: tuple[str, ...] = (
    "default",
    "help",
    "progress",
    "wait",
    "crosshair",
    "text",
    "pencil",
    "not-allowed",
    "size_ver",
    "size_hor",
    "size_fdiag",
    "size_bdiag",
    "fleur",
    "up-arrow",
    "pointer",
)

# --- Trigger situations ------------------------------------------------------
TRIGGER_IDS: tuple[str, ...] = (
    "timer",
    "clicks",
    "startup",
    "schedule",
    "per_role",
    "idle",
)
AUTO_TRIGGER_IDS: tuple[str, ...] = tuple(t for t in TRIGGER_IDS if t not in ("clicks", "manual"))
DEFAULT_TRIGGERS: tuple[str, ...] = ()

# Default minimum seconds between two *automatic* rotations (manual presses
# bypass). Users can tune it via settings["auto_cooldown_seconds"] (0-600).
AUTO_TRIGGER_COOLDOWN_SECONDS = 20.0


def get_auto_cooldown(settings: dict) -> float:
    """Effective auto-trigger cooldown in seconds, clamped to a safe range."""
    try:
        value = float(settings.get("auto_cooldown_seconds", AUTO_TRIGGER_COOLDOWN_SECONDS))
    except (TypeError, ValueError):
        value = AUTO_TRIGGER_COOLDOWN_SECONDS
    return max(0.0, min(600.0, value))

# Legacy 2.0 shuffle modes -> trigger migration map.
LEGACY_MODE_TO_TRIGGERS: dict[str, tuple[str, ...]] = {
    "theme_bag": ("timer",),
    "theme_random": ("timer",),
    "theme_cycle": ("timer",),
    "theme_weighted": ("timer",),
    "theme_no_repeat": ("timer",),
    "per_click": ("timer", "clicks"),
    "per_role": ("timer", "per_role"),
}


def default_settings() -> dict:
    return {
        "active_theme": "",
        "size": 24,
        "interval_minutes": 30,
        "random_enabled": False,  # legacy mirror of ("timer" in triggers); kept in sync
        "random_pool_mode": "selected",  # "selected" | "user_only" | "all"
        "random_included": [],
        "random_included_initialized": False,
        "shuffle_bag": [],
        "last_random_at": 0.0,
        "reset_timer_on_manual": True,
        "hotkey": "Ctrl+Alt+R",
        "gnome_shortcut": "<Primary><Alt>r",
        "random_on_start": False,  # legacy mirror of the "startup" trigger
        "close_behavior": "auto",  # "auto" | "tray" | "minimize" | "quit"
        "preview_inherit_parent": True,
        "instant_size_apply": True,
        "cursor_mappings": {},
        "custom_cursor_base_id": "",
        "language": "auto",  # "auto" | "vi" | "en"
        # --- Shuffle triggers (2.1) ---
        "shuffle_triggers": [],            # enabled trigger ids (TRIGGER_IDS)
        "triggers_migrated": False,        # legacy shuffle_mode migration done
        "clicks_per_shuffle": 5,           # clicks trigger: rotations every N presses (1-100)
        "shuffle_click_counter": 0,        # accumulated manual presses (clicks trigger)
        "startup_delay_seconds": 1,        # startup trigger: wait after launch (0-60)
        "schedule_times": "08:00,12:00,18:00",  # schedule trigger: HH:MM list
        "idle_minutes": 5,                 # idle trigger: inactive minutes before firing (1-480)
        "per_role_random_percent": 100,    # per_role trigger: % of roles randomised (10-100)
        "per_role_avoid_last": True,       # per_role: never reuse last mix's source per role
        "auto_cooldown_seconds": 20,       # min gap between automatic rotations (0-600)
        "pinned_roles": {},                # role -> theme_id fixed forever
        "role_bags": {},                   # per_role trigger: role -> remaining bag
        "per_role_last_assignments": {},   # role -> source theme_id of the last mix
        "blz_guide_seen": False,           # first-run BLZ download guide dismissed
        # --- Legacy 2.0 keys (migrated on load; kept only for compat reads) ---
        "shuffle_mode": "theme_bag",
        "shuffle_avoid_repeat": True,
        "shuffle_recent_exclude": 3,
        "shuffle_history": [],
        "shuffle_stats": {},
    }


# ---------------------------------------------------------------------------
# Legacy config migration (Cursor Manager 1.x -> Cursor Shuffle)
# ---------------------------------------------------------------------------

def migrate_legacy_config(
    config_file: Path = CONFIG_FILE,
    legacy_dirs: tuple[str, ...] = LEGACY_CONFIG_DIRS,
    config_root: Path | None = None,
) -> bool:
    """Copy a legacy ``settings.json`` + ``cursor-originals`` into the new dir.

    Only runs when the new config file does not exist yet and a legacy one
    does. The legacy directory is left untouched (forward-compat rollback).
    Returns True when a migration happened.
    """
    if config_file.is_file():
        return False
    root = config_root or config_file.parent.parent
    for legacy_name in legacy_dirs:
        legacy_dir = root / legacy_name
        legacy_settings = legacy_dir / "settings.json"
        if not legacy_settings.is_file():
            continue
        config_file.parent.mkdir(parents=True, exist_ok=True)
        created = False
        try:
            shutil.copy2(legacy_settings, config_file)
            created = True
        except OSError:
            try:
                config_file.unlink(missing_ok=True)
            except OSError:
                pass
            return False
        originals = legacy_dir / "cursor-originals"
        target_originals = config_file.parent / "cursor-originals"
        if originals.is_dir() and not target_originals.exists():
            try:
                shutil.copytree(originals, target_originals, symlinks=False)
            except OSError:
                pass  # backups are best-effort; settings migration already succeeded
        return created
    return False


def migrate_triggers(cfg: dict) -> None:
    """One-shot migration: legacy ``shuffle_mode`` -> ``shuffle_triggers``.

    Idempotent: only runs while ``triggers_migrated`` is False. Also keeps
    the legacy mirrors (``random_enabled`` / ``random_on_start``) in sync
    with the trigger list on every load.
    """
    triggers = [t for t in cfg.get("shuffle_triggers", []) if t in TRIGGER_IDS]
    if not cfg.get("triggers_migrated"):
        mode = cfg.get("shuffle_mode", "theme_bag")
        migrated = list(LEGACY_MODE_TO_TRIGGERS.get(mode, ("timer",)))
        if not cfg.get("random_enabled"):
            migrated = [t for t in migrated if t != "timer"]
        triggers = migrated
        cfg["triggers_migrated"] = True
    if cfg.get("random_on_start") and "startup" not in triggers:
        triggers.append("startup")
    # De-duplicate, keep canonical order.
    cfg["shuffle_triggers"] = [t for t in TRIGGER_IDS if t in set(triggers)]
    cfg["random_enabled"] = "timer" in cfg["shuffle_triggers"]
    cfg["random_on_start"] = "startup" in cfg["shuffle_triggers"]


_TIME_RE = re.compile(r"^([01]?\d|2[0-3]):([0-5]\d)$")


def parse_schedule_times(raw: object) -> list[tuple[int, int]]:
    """Parse "08:00, 18:30" into sorted [(hour, minute), ...]; junk dropped."""
    text = raw if isinstance(raw, str) else ""
    out: set[tuple[int, int]] = set()
    for part in text.split(","):
        m = _TIME_RE.match(part.strip())
        if m:
            out.add((int(m.group(1)), int(m.group(2))))
    return sorted(out)


def sanitize_triggers(raw: object) -> list[str]:
    items = raw if isinstance(raw, (list, tuple)) else []
    return [t for t in TRIGGER_IDS if t in set(items)]


def sanitize_pinned_roles(raw: object) -> dict[str, str]:
    """Keep only canonical role -> non-empty theme id mappings."""
    if not isinstance(raw, dict):
        return {}
    out: dict[str, str] = {}
    for role, theme_id in raw.items():
        if role in CANONICAL_ROLES and isinstance(theme_id, str) and theme_id.strip():
            out[role] = theme_id.strip()
    return out


def load_settings_file(config_file: Path = CONFIG_FILE) -> dict:
    cfg = default_settings()
    try:
        migrate_legacy_config(config_file)
    except Exception:
        pass  # migration must never prevent the app from starting
    try:
        data = json.loads(config_file.read_text(encoding="utf-8"))
        if isinstance(data, dict):
            cfg.update(data)
    except Exception:
        pass
    # Sanitise trigger-era fields, then run the one-shot mode migration.
    cfg["shuffle_triggers"] = sanitize_triggers(cfg.get("shuffle_triggers"))
    cfg["pinned_roles"] = sanitize_pinned_roles(cfg.get("pinned_roles"))
    if not isinstance(cfg.get("role_bags"), dict):
        cfg["role_bags"] = {}
    try:
        cfg["clicks_per_shuffle"] = max(1, min(100, int(cfg.get("clicks_per_shuffle", 5))))
    except (TypeError, ValueError):
        cfg["clicks_per_shuffle"] = 5
    try:
        cfg["idle_minutes"] = max(1, min(480, int(cfg.get("idle_minutes", 5))))
    except (TypeError, ValueError):
        cfg["idle_minutes"] = 5
    try:
        cfg["startup_delay_seconds"] = max(0, min(60, int(cfg.get("startup_delay_seconds", 1))))
    except (TypeError, ValueError):
        cfg["startup_delay_seconds"] = 1
    try:
        cfg["per_role_random_percent"] = max(10, min(100, int(cfg.get("per_role_random_percent", 100))))
    except (TypeError, ValueError):
        cfg["per_role_random_percent"] = 100
    cfg["per_role_avoid_last"] = bool(cfg.get("per_role_avoid_last", True))
    cfg["blz_guide_seen"] = bool(cfg.get("blz_guide_seen", False))
    try:
        cfg["auto_cooldown_seconds"] = max(0, min(600, int(cfg.get("auto_cooldown_seconds", 20))))
    except (TypeError, ValueError):
        cfg["auto_cooldown_seconds"] = 20
    if not isinstance(cfg.get("schedule_times"), str) or not cfg["schedule_times"].strip():
        cfg["schedule_times"] = "08:00,12:00,18:00"
    migrate_triggers(cfg)
    if not isinstance(cfg.get("shuffle_history"), list):
        cfg["shuffle_history"] = []
    if not isinstance(cfg.get("shuffle_stats"), dict):
        cfg["shuffle_stats"] = {}
    if not isinstance(cfg.get("per_role_last_assignments"), dict):
        cfg["per_role_last_assignments"] = {}
    return cfg


def save_settings_file(cfg: dict, config_file: Path = CONFIG_FILE) -> None:
    """Atomically write settings JSON via temp file + fsync + os.replace."""
    parent = config_file.parent
    parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(cfg, indent=2, ensure_ascii=False)
    fd, tmp_path = tempfile.mkstemp(prefix=".settings-", suffix=".tmp", dir=str(parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(payload)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp_path, config_file)
    except Exception:
        try:
            os.unlink(tmp_path)
        except OSError:
            pass
        raise


# ---------------------------------------------------------------------------
# Pool selection (shared by all triggers; legacy behaviour preserved)
# ---------------------------------------------------------------------------

def get_shuffle_pool(themes: list[dict], settings: dict) -> list[dict]:
    """Themes eligible for shuffling, honouring pool mode + checkbox selection."""
    if not themes:
        return []
    mode = settings.get("random_pool_mode", "selected")
    included_set = set(settings.get("random_included", []))
    if mode == "selected":
        return [t for t in themes if t["id"] in included_set]
    if mode == "user_only":
        return [t for t in themes if t.get("user")] or list(themes)
    return list(themes)


# ---------------------------------------------------------------------------
# THE random mechanism: non-repeating Shuffle Bag
# ---------------------------------------------------------------------------

def bag_draw(
    pool_ids: list[str],
    bag: list[str],
    *,
    exclude_id: str = "",
    rng: random.Random | None = None,
) -> tuple[str, list[str]]:
    """Draw one id from the bag; refill + reshuffle when empty.

    Ids no longer in the pool (or equal to ``exclude_id``) are dropped from
    the bag. When the bag refills it excludes ``exclude_id`` too (unless
    that would empty it), so consecutive rotations never repeat a theme
    while the pool has more than one entry. Returns (choice, remaining).
    """
    rng = rng or random
    pool_set = set(pool_ids)
    remaining = [tid for tid in bag if tid in pool_set and tid != exclude_id]
    if not remaining:
        remaining = [tid for tid in pool_ids if tid != exclude_id]
        if not remaining:
            remaining = list(pool_ids)
        rng.shuffle(remaining)
    choice = remaining.pop(0)
    return choice, remaining


def compute_next_random(themes: list[dict], settings: dict) -> tuple[dict | None, list[str]]:
    """Legacy API: one Shuffle Bag draw. Kept for CLI/back-compat callers."""
    pool = get_shuffle_pool(themes, settings)
    if not pool:
        return None, []
    choice_id, bag = bag_draw(
        [t["id"] for t in pool],
        list(settings.get("shuffle_bag", [])),
        exclude_id=settings.get("active_theme", ""),
    )
    return next((t for t in pool if t["id"] == choice_id), pool[0]), bag


def _plan_per_role(
    pool_ids: list[str],
    all_ids: set[str],
    settings: dict,
    rng: random.Random,
    *,
    base_id: str | None = None,
) -> tuple[dict[str, str], dict[str, list[str]]]:
    """role -> source theme_id via independent per-role bags (+ pins).

    Returns (assignments, new_role_bags). Pinned roles always come from
    their pinned theme (when that theme exists at all). Of the remaining
    roles, ``per_role_random_percent`` (10-100) are randomised via their
    own bags; the rest keep ``base_id`` (the whole-theme bag draw).
    ``per_role_avoid_last`` excludes last mix's source for the same role.
    """
    pinned = {r: tid for r, tid in sanitize_pinned_roles(settings.get("pinned_roles")).items()
              if tid in all_ids}
    last = settings.get("per_role_last_assignments", {}) or {}
    try:
        percent = max(10, min(100, int(settings.get("per_role_random_percent", 100))))
    except (TypeError, ValueError):
        percent = 100
    avoid_last = bool(settings.get("per_role_avoid_last", True))
    candidates = [r for r in CANONICAL_ROLES if r not in pinned]
    if base_id is not None and percent < 100:
        k = max(1, min(len(candidates), round(len(candidates) * percent / 100)))
        randomised = set(rng.sample(candidates, k))
    else:
        randomised = set(candidates)
    bags: dict[str, list[str]] = {
        k: list(v) for k, v in (settings.get("role_bags", {}) or {}).items()
    }
    assignments: dict[str, str] = {}
    for role in CANONICAL_ROLES:
        if role in pinned:
            assignments[role] = pinned[role]
            continue
        if role not in randomised:
            assignments[role] = base_id  # type: ignore[assignment]
            continue
        choice, remaining = bag_draw(
            pool_ids, bags.get(role, []),
            exclude_id=str(last.get(role, "") or "") if avoid_last else "", rng=rng,
        )
        bags[role] = remaining
        assignments[role] = choice
    return assignments, bags


def plan_per_role_assignments(
    pool: list[dict],
    settings: dict,
    rng: random.Random | None = None,
) -> dict[str, str]:
    """role -> source theme_id for the per_role trigger (bags + pins applied)."""
    rng = rng or random
    assignments, _bags = _plan_per_role(
        [t["id"] for t in pool], {t["id"] for t in pool}, settings, rng,
    )
    return assignments


def plan_shuffle(
    themes: list[dict],
    settings: dict,
    *,
    trigger: str = "manual",
    rng: random.Random | None = None,
    now: float | None = None,
) -> dict:
    """Plan one activation of THE shuffle mechanism. Pure: no settings mutation
    (the caller persists the returned bag/counter state).

    ``trigger`` is the situation that fired: one of TRIGGER_IDS,
    ``"manual"`` for an explicit Shuffle press, or ``"force"`` (CLI
    ``--shuffle-force``) which bypasses both the clicks counter and the
    cooldown. The clicks trigger only
    *counts* manual presses — when it is enabled, a manual press rotates
    only once the counter reaches N; all other situations rotate at once
    (subject to the auto-trigger cooldown for non-manual triggers).

    Returns keys: ``triggered``, ``reason`` ("" | "counted" | "cooldown" |
    "empty_pool"), ``choice`` (theme dict or None), ``role_assignments``
    (per_role trigger or any activation while pins exist), ``shuffle_bag``,
    ``role_bags``, ``click_counter``, ``clicks_needed``, ``trigger``,
    ``pool_size``.
    """
    import time as _time

    rng = rng or random
    now = _time.time() if now is None else now
    triggers = sanitize_triggers(settings.get("shuffle_triggers"))
    pool = get_shuffle_pool(themes, settings)
    pool_ids = [t["id"] for t in pool]
    result: dict = {
        "triggered": False,
        "reason": "",
        "choice": None,
        "role_assignments": None,
        "shuffle_bag": list(settings.get("shuffle_bag", []) or []),
        "role_bags": {k: list(v) for k, v in (settings.get("role_bags", {}) or {}).items()},
        "click_counter": int(settings.get("shuffle_click_counter", 0) or 0),
        "clicks_needed": max(1, int(settings.get("clicks_per_shuffle", 5) or 5)),
        "trigger": trigger,
        "pool_size": len(pool),
    }
    if not pool:
        result["reason"] = "empty_pool"
        if trigger == "manual" and "clicks" in triggers:
            counter = result["click_counter"] + 1
            result["click_counter"] = 0 if counter >= result["clicks_needed"] else counter
        return result

    # --- clicks situation: count manual presses, rotate every Nth ---------
    # (trigger == "force" is the CLI --shuffle-force escape hatch: it skips
    # both the counter and the cooldown, like an impatient manual press.)
    if trigger == "manual" and "clicks" in triggers:
        counter = result["click_counter"] + 1
        if counter < result["clicks_needed"]:
            result["click_counter"] = counter
            result["reason"] = "counted"
            return result
        result["click_counter"] = 0
    elif trigger in ("manual", "force"):
        result["click_counter"] = 0

    # --- cooldown between automatic rotations ------------------------------
    if trigger not in ("manual", "force"):
        cooldown = get_auto_cooldown(settings)
        last = float(settings.get("last_random_at", 0.0) or 0.0)
        if cooldown > 0 and last > 0 and (now - last) < cooldown:
            result["reason"] = "cooldown"
            return result

    current_id = settings.get("active_theme", "")
    all_ids = {t["id"] for t in themes}
    pinned = {r: tid for r, tid in sanitize_pinned_roles(settings.get("pinned_roles")).items()
              if tid in all_ids}

    # --- per-role situation: independent bag per cursor function ----------
    # Fires whenever an activation happens while the per_role trigger is on
    # (manual presses included: "shuffle now" shuffles every function), or
    # when explicitly requested with trigger="per_role".
    if "per_role" in triggers or trigger == "per_role":
        try:
            percent = max(10, min(100, int(settings.get("per_role_random_percent", 100))))
        except (TypeError, ValueError):
            percent = 100
        base_id: str | None = None
        base_choice = None
        if percent < 100:
            base_id, result["shuffle_bag"] = bag_draw(
                pool_ids, result["shuffle_bag"], exclude_id=current_id, rng=rng,
            )
            base_choice = next(t for t in pool if t["id"] == base_id)
        assignments, new_bags = _plan_per_role(
            pool_ids, all_ids, settings, rng, base_id=base_id,
        )
        result.update(
            triggered=True,
            role_assignments=assignments,
            role_bags=new_bags,
            choice=base_choice,
        )
        return result

    # --- default: whole-theme bag draw (+ pins override via mix) ----------
    choice_id, bag = bag_draw(
        pool_ids, result["shuffle_bag"], exclude_id=current_id, rng=rng,
    )
    choice = next(t for t in pool if t["id"] == choice_id)
    result.update(triggered=True, choice=choice, shuffle_bag=bag)
    if pinned:
        assignments = {role: choice_id for role in CANONICAL_ROLES}
        assignments.update(pinned)
        result["role_assignments"] = assignments
    return result


def record_shuffle_outcome(settings: dict, theme_id: str) -> None:
    """Update history/stats in-place after a successful rotation to ``theme_id``."""
    if not theme_id:
        return
    history = [h for h in settings.get("shuffle_history", []) if isinstance(h, str)]
    history = [h for h in history if h != theme_id]
    history.insert(0, theme_id)
    settings["shuffle_history"] = history[:50]
    stats = settings.get("shuffle_stats", {})
    if not isinstance(stats, dict):
        stats = {}
    try:
        stats[theme_id] = int(stats.get(theme_id, 0) or 0) + 1
    except (TypeError, ValueError):
        stats[theme_id] = 1
    settings["shuffle_stats"] = stats


# ---------------------------------------------------------------------------
# Trigger conflict detection (shown as warnings in the UI)
# ---------------------------------------------------------------------------

def detect_conflicts(settings: dict) -> list[dict]:
    """Situations that can fight each other, given the current settings.

    Each entry: ``{"id", "triggers": tuple, "severity": "warn"|"info", "key"}``
    where ``key`` is the i18n string key explaining the conflict.
    """
    triggers = set(sanitize_triggers(settings.get("shuffle_triggers")))
    pinned = sanitize_pinned_roles(settings.get("pinned_roles"))
    conflicts: list[dict] = []

    if "per_role" in triggers and pinned:
        conflicts.append({
            "id": "per_role_pin",
            "triggers": ("per_role",),
            "severity": "warn",
            "key": "conflict_per_role_pin",
        })

    try:
        interval = int(settings.get("interval_minutes", 30) or 30)
    except (TypeError, ValueError):
        interval = 30
    clicks_n = max(1, int(settings.get("clicks_per_shuffle", 5) or 5))
    if "timer" in triggers and "clicks" in triggers and interval < 2 and clicks_n <= 3:
        conflicts.append({
            "id": "too_frequent",
            "triggers": ("timer", "clicks"),
            "severity": "warn",
            "key": "conflict_too_frequent",
        })

    if "idle" in triggers and "timer" in triggers:
        conflicts.append({
            "id": "idle_timer",
            "triggers": ("idle", "timer"),
            "severity": "info",
            "key": "conflict_idle_timer",
        })

    if "schedule" in triggers and "timer" in triggers:
        conflicts.append({
            "id": "schedule_timer",
            "triggers": ("schedule", "timer"),
            "severity": "info",
            "key": "conflict_schedule_timer",
        })

    if "clicks" in triggers and clicks_n == 1:
        conflicts.append({
            "id": "clicks_one",
            "triggers": ("clicks",),
            "severity": "info",
            "key": "conflict_clicks_one",
        })

    if not triggers:
        conflicts.append({
            "id": "manual_only",
            "triggers": (),
            "severity": "info",
            "key": "conflict_manual_only",
        })

    return conflicts


# ---------------------------------------------------------------------------
# Idle detection (X11 via xprintidle; unavailable on Wayland by design)
# ---------------------------------------------------------------------------

def idle_seconds() -> float | None:
    """Seconds since last input as reported by ``xprintidle``; None if unavailable."""
    exe = shutil.which("xprintidle")
    if not exe:
        return None
    try:
        out = subprocess.run([exe], capture_output=True, text=True, timeout=3)
    except (OSError, subprocess.SubprocessError):
        return None
    if out.returncode != 0:
        return None
    try:
        return max(0.0, float(out.stdout.strip()) / 1000.0)
    except ValueError:
        return None


def idle_supported() -> bool:
    """True when an idle-time source exists (xprintidle present)."""
    return shutil.which("xprintidle") is not None
