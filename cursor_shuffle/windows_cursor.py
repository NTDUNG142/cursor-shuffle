"""Import Windows cursor packs (.cur / .ani) by delegating conversion to win2xcur.

Cursor Shuffle intentionally does NOT ship its own .cur/.ani -> Xcursor
binary converter: hand-rolled parsers are exactly where hotspot drift,
lost .ani frames/delays and broken PNG frames creep in. Instead:

* conversion is performed by the external ``win2xcur`` tool (the maintained
  community converter; it preserves hotspots and animation delays), located
  via :func:`find_win2xcur` — ``shutil.which`` first, then the well-known
  install locations, because a GNOME-launched AppImage often does not
  inherit the terminal ``$PATH``;
* this module keeps only the theme-level logic around it: reading
  ``install.inf``, mapping the 15 canonical Xcursor roles, generating the
  alias symlinks and ``index.theme``, and installing the theme atomically;
* every produced file is validated as a real Xcursor header before install
  (win2xcur exits 0 even when an individual file fails, so the exit code
  alone is never trusted).
"""

from __future__ import annotations

import os
import re
import shutil
import struct
import subprocess
import tempfile
import zipfile
from dataclasses import dataclass, field
from pathlib import Path

from .i18n import tr
from .randomizer import CANONICAL_ROLES

__all__ = [
    "CANONICAL_ROLES",
    "SYMLINK_ALIASES",
    "WIN2XCUR_DISTRO_IDS",
    "WIN2XCUR_SETUP_COMMANDS",
    "Win2xcurConversionError",
    "Win2xcurNotFoundError",
    "WindowsImportCancelled",
    "WindowsImportResult",
    "build_windows_theme",
    "convert_windows_pack",
    "convert_with_win2xcur",
    "find_win2xcur",
    "map_windows_filename",
    "parse_install_inf",
    "win2xcur_search_paths",
]

ProgressCallback = object  # callable(int, str) | None — kept loose for typing ease


class WindowsImportCancelled(Exception):
    """Raised via the progress callback when the user cancels an import."""


@dataclass
class WindowsImportResult:
    theme_id: str
    theme_path: Path
    display_name: str
    roles_found: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    converted_files: int = 0


# Standard Xcursor alias symlinks per canonical anchor (relative targets).
SYMLINK_ALIASES: dict[str, tuple[str, ...]] = {
    "default": (
        "left_ptr arrow alias copy link context-menu grab openhand dnd-copy "
        "dnd-link dotbox dot_box_mask icon target zoom-in zoom-out pirate "
        "center_ptr color-picker down-arrow left-arrow right-arrow draft_large "
        "draft_small draped_box ll_angle lr_angle ul_angle ur_angle "
        "top_left_arrow right_ptr top_left_corner top_right_corner top_side "
        "bottom_side left_side right_side top_tee bottom_tee left_tee right_tee "
        "sb_down_arrow sb_left_arrow sb_right_arrow vertical-text wayland-cursor "
        "x-cursor X_cursor 1081e37283d90000800003c07f3ef6bf "
        "3085a0e285430894940527032f8b26df 6407b0e94181790501fd1e167b474872 "
        "640fb0e74195791501fd1ed57b41487f a2a266d0498c3104214a47bd64ab0fc8 "
        "b66166c04f8c3109214a4fbd64a50fc8"
    ).split(),
    "pointer": "hand hand1 hand2 pointing_hand 9d800788f1b08800ae810202380a0822 e29285e634086352946a0e7090d73106".split(),
    "wait": ["watch"],
    "progress": "left_ptr_watch half-busy 00000000000000020006000e7e9ffc3f 08e8e1c95fe2fc01f976f1e063a24ccd 3ecb610c1bf2410f44200f48c40d3599".split(),
    "help": "question_arrow whats_this left_ptr_help 5c6cd98b3f3ebcb1f9c7f1c204630408 d9ce0ab605698f320427677b458ad60b".split(),
    "crosshair": "cross plus cell tcross cross_reverse diamond_cross".split(),
    "text": "xterm ibeam".split(),
    "pencil": ["draft"],
    "not-allowed": "forbidden no-drop dnd-no-drop circle crossed_circle 03b6e0fcb3499374a867c041f52298f0".split(),
    "size_ver": "ns-resize n-resize s-resize row-resize split_v v_double_arrow double_arrow sb_v_double_arrow size-ver 2870a09082c103050810ffdffffe0204 00008160000006810000408080010102".split(),
    "size_hor": "ew-resize e-resize w-resize col-resize split_h h_double_arrow sb_h_double_arrow size-hor 028006030e0e7ebffc7f7070c0600140 14fef782d02440884392942c11205230".split(),
    "size_fdiag": "nwse-resize nw-resize se-resize bd_double_arrow size-fdiag c7088f0f3e6c8088236ef8e1e3e70000".split(),
    "size_bdiag": "nesw-resize ne-resize sw-resize fd_double_arrow size-bdiag fcf1c3c7cd4491d801f1e1c78f100000".split(),
    "fleur": "move size_all grabbing closedhand dnd-move dnd-none dnd-ask all-scroll fcf21c00b30f7e3f83fe0dfd12e71cff 4498f0e0c1937ffe01fd06f973665830 9081237383d90e509aa00f00170e968f".split(),
    "up-arrow": ["sb_up_arrow"],
}

# Normalised Windows role / file-stem names -> canonical Xcursor role.
_WINDOWS_ROLE_MAP: dict[str, str] = {
    "arrow": "default",
    "normal": "default",
    "default": "default",
    "select": "default",
    "help": "help",
    "appstarting": "progress",
    "working": "progress",
    "progress": "progress",
    "wait": "wait",
    "busy": "wait",
    "crosshair": "crosshair",
    "cross": "crosshair",
    "precision": "crosshair",
    "ibeam": "text",
    "text": "text",
    "nwpen": "pencil",
    "pen": "pencil",
    "handwriting": "pencil",
    "pencil": "pencil",
    "no": "not-allowed",
    "unavailable": "not-allowed",
    "unavailiable": "not-allowed",
    "notallowed": "not-allowed",
    "sizens": "size_ver",
    "vert": "size_ver",
    "vertical": "size_ver",
    "sizevertical": "size_ver",
    "sizewe": "size_hor",
    "horz": "size_hor",
    "horizontal": "size_hor",
    "sizehorizontal": "size_hor",
    "sizensw": "size_fdiag",
    "dgn1": "size_fdiag",
    "sizendiag": "size_fdiag",
    "sizenesw": "size_bdiag",
    "dgn2": "size_bdiag",
    "move": "fleur",
    "uparrow": "up-arrow",
    "alternate": "up-arrow",
    "up": "up-arrow",
    "hand": "pointer",
    "link": "pointer",
    "hyperlink": "pointer",
    "pointer": "pointer",
}

# Ordered substring heuristics for stems like "Arrow (Working)" or
# "Busy Animated Cursor". Checked only after exact normalised matches.
_SUBSTRING_RULES: tuple[tuple[str, str], ...] = (
    ("appstarting", "progress"),
    ("unavail", "not-allowed"),
    ("sizens", "size_ver"),
    ("sizewe", "size_hor"),
    ("sizenwse", "size_fdiag"),
    ("sizene", "size_bdiag"),
    ("crosshair", "crosshair"),
    ("ibeam", "text"),
    ("arrow", "default"),
    ("help", "help"),
    ("wait", "wait"),
    ("busy", "wait"),
    ("working", "progress"),
    ("move", "fleur"),
    ("uparrow", "up-arrow"),
    ("hand", "pointer"),
    ("link", "pointer"),
    ("pen", "pencil"),
    ("text", "text"),
    ("vert", "size_ver"),
    ("horz", "size_hor"),
)


def _normalise_key(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", text.lower())


def map_windows_filename(filename: str) -> str | None:
    """Map a Windows cursor file/role name to a canonical Xcursor role."""
    stem = Path(filename).stem
    key = _normalise_key(stem)
    if key in _WINDOWS_ROLE_MAP:
        return _WINDOWS_ROLE_MAP[key]
    # Strip common decorative verbs stuck to the real role name.
    for prefix in ("normal", "default", "the"):
        if key.startswith(prefix) and len(key) > len(prefix):
            rest = key[len(prefix):]
            if rest in _WINDOWS_ROLE_MAP:
                return _WINDOWS_ROLE_MAP[rest]
    for needle, role in _SUBSTRING_RULES:
        if needle in key:
            return role
    return None


# ---------------------------------------------------------------------------
# install.inf parsing
# ---------------------------------------------------------------------------

def parse_install_inf(inf_path: Path) -> tuple[str | None, dict[str, str]]:
    """Return ``(display_name, role -> filename)`` parsed from a Windows .inf."""
    try:
        raw = inf_path.read_bytes()
    except OSError:
        return None, {}
    text = raw.decode("utf-8-sig", errors="replace")
    if "\ufffd" in text:
        text = raw.decode("cp1252", errors="replace")

    # Pass 1: split into (section, line) pairs and collect [Strings].
    entries: list[tuple[str, str]] = []
    strings: dict[str, str] = {}
    section = ""
    for raw_line in text.splitlines():
        line = raw_line.strip().rstrip(";")
        if not line or line.startswith(";"):
            continue
        if line.startswith("[") and "]" in line:
            section = line[1:line.index("]")].strip().lower()
            continue
        entries.append((section, line))
        if section == "strings" and "=" in line:
            key, value = line.split("=", 1)
            strings[key.strip().upper()] = value.strip().strip('"')

    def substitute(value: str) -> str:
        def _rep(m: re.Match) -> str:
            return strings.get(m.group(1).upper(), m.group(0))
        return re.sub(r"%([^%]+)%", _rep, value)

    # Pass 2: resolve registry entries / simple assignments with full strings.
    role_files: dict[str, str] = {}
    display_name: str | None = None
    for entry_section, line in entries:
        if entry_section == "strings":
            continue
        quoted = re.findall(r'"([^"]*)"', line)
        if quoted and any("cursors" in q.lower() and "schemes" in q.lower() for q in quoted):
            # Registry entry: HKLM,"...\\Cursors\\Schemes","<Role>",flags,"%VAR%"
            if len(quoted) >= 4:
                role = quoted[2]
                filename = substitute(quoted[3])
                if role and filename:
                    role_files[role] = filename
        elif "=" in line and not line.startswith("["):
            # Simple Role=file.cur
            role, filename = line.split("=", 1)
            role = role.strip()
            filename = substitute(filename.strip().strip('"'))
            if role and filename:
                role_files[role] = filename
        elif entry_section == "default" and "=" in line:
            # Sometimes display name is in [Default]
            key, value = line.split("=", 1)
            if key.strip().lower() in ("name", "displayname", "description"):
                display_name = substitute(value.strip().strip('"'))

    return display_name, role_files


# ---------------------------------------------------------------------------
# win2xcur location & conversion
# ---------------------------------------------------------------------------

WIN2XCUR_DISTRO_IDS: dict[str, str] = {
    "ubuntu": "ubuntu",
    "debian": "debian",
    "kali": "debian",
    "mint": "ubuntu",
    "pop": "ubuntu",
    "elementary": "ubuntu",
    "zorin": "ubuntu",
    "fedora": "fedora",
    "rhel": "fedora",
    "rocky": "fedora",
    "almalinux": "fedora",
    "centos": "fedora",
    "arch": "arch",
    "manjaro": "arch",
    "endeavouros": "arch",
    "opensuse": "opensuse",
    "opensuse-tumbleweed": "opensuse",
    "opensuse-leap": "opensuse",
    "alpine": "alpine",
    "void": "void",
    "nixos": "nixos",
    "gentoo": "gentoo",
}

WIN2XCUR_SETUP_COMMANDS: dict[str, tuple[str, ...]] = {
    "ubuntu": (
        "sudo apt update && sudo apt install -y pipx imagemagick",
        "pipx install win2xcur",
    ),
    "debian": (
        "sudo apt update && sudo apt install -y pipx imagemagick",
        "pipx install win2xcur",
    ),
    "fedora": (
        "sudo dnf install -y pipx ImageMagick ImageMagick-libs",
        "pipx install win2xcur",
    ),
    "arch": (
        "sudo pacman -S --needed pipx imagemagick",
        "pipx install win2xcur",
    ),
    "opensuse": (
        "sudo zypper install -y pipx ImageMagick",
        "pipx install win2xcur",
    ),
    "alpine": (
        "sudo apk add pipx imagemagick imagemagick-jpeg",
        "pipx install win2xcur",
    ),
    "generic": (
        "# Install ImageMagick (libMagickWand) and pipx for your distro",
        "pipx install win2xcur",
    ),
}


def win2xcur_search_paths() -> list[Path]:
    return [
        Path.home() / ".local" / "bin" / "win2xcur",
        Path("/usr/local/bin/win2xcur"),
        Path("/usr/bin/win2xcur"),
    ]


def find_win2xcur() -> Path | None:
    if (exe := shutil.which("win2xcur")):
        return Path(exe)
    for p in win2xcur_search_paths():
        if p.is_file() and os.access(p, os.X_OK):
            return p
    return None


class Win2xcurNotFoundError(Exception):
    def __init__(self, searched: list[str]) -> None:
        self.searched = searched
        super().__init__("win2xcur not found in: " + ", ".join(searched))


class Win2xcurConversionError(Exception):
    def __init__(self, file: Path, message: str) -> None:
        self.file = file
        self.message = message
        super().__init__(f"win2xcur failed for {file}: {message}")


def validate_xcursor_header(path: Path) -> bool:
    try:
        with path.open("rb") as f:
            magic = f.read(4)
            return magic == b"Xcur"
    except OSError:
        return False


def convert_with_win2xcur(src: Path, dest: Path, win2xcur_path: Path | None = None) -> None:
    exe = Path(win2xcur_path).expanduser() if win2xcur_path else find_win2xcur()
    if exe is None:
        raise Win2xcurNotFoundError(["$PATH (shutil.which)", *[str(p) for p in win2xcur_search_paths()]])

    # win2xcur output goes to a directory; we want a specific output file.
    # Use a temp dir and then move the generated file.
    with tempfile.TemporaryDirectory(prefix="cursor-shuffle-win2xcur-") as tmp:
        tmp_path = Path(tmp)
        cmd = [str(exe), str(src), "-o", str(tmp_path)]
        try:
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
        except subprocess.TimeoutExpired:
            raise Win2xcurConversionError(src, "timeout")
        except OSError as e:
            raise Win2xcurConversionError(src, f"failed to execute: {e}")

        if result.returncode != 0:
            raise Win2xcurConversionError(src, result.stderr.strip() or result.stdout.strip())

        # Find the generated cursor file (should be named after the role)
        generated = list(tmp_path.glob("*.cursor")) + list(tmp_path.glob("*"))
        if not generated:
            raise Win2xcurConversionError(src, "no output file produced")

        # Use the first valid Xcursor file
        for gen in generated:
            if validate_xcursor_header(gen):
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.move(str(gen), str(dest))
                return

        raise Win2xcurConversionError(src, "no valid Xcursor output")


def _safe_extract_zip(zip_path: Path, dest: Path) -> None:
    dest.mkdir(parents=True, exist_ok=True)
    dest_resolved = dest.resolve()
    with zipfile.ZipFile(zip_path) as archive:
        for member in archive.infolist():
            target = (dest / member.filename).resolve()
            if not target.is_relative_to(dest_resolved):
                raise ValueError(tr("zip_unsafe_path"))
        archive.extractall(dest)


def _find_pack_group(root: Path) -> tuple[Path, list[Path], Path | None]:
    groups: dict[Path, list[Path]] = {}
    inf_candidates: list[Path] = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if not d.startswith(".")]
        current = Path(dirpath)
        cursor_files = [current / f for f in filenames if f.lower().endswith((".cur", ".ani"))]
        if cursor_files:
            groups[current] = sorted(cursor_files, key=lambda p: p.name.lower())
        for f in filenames:
            if f.lower() == "install.inf":
                inf_candidates.append(current / f)

    if not groups:
        raise ValueError(tr("win_pack_no_cursors"))

    def score(item: tuple[Path, list[Path]]) -> tuple:
        folder, files = item
        has_inf = any(inf.parent == folder for inf in inf_candidates)
        depth = len(folder.relative_to(root).parts) if folder != root else 0
        return (0 if has_inf else 1, 0 if "cursor" in folder.name.lower() else 1, depth, -len(files))

    group_dir, files = min(groups.items(), key=score)
    inf_path = next((inf for inf in inf_candidates if inf.parent == group_dir), None)
    if inf_path is None and inf_candidates:
        inf_path = min(inf_candidates, key=lambda p: len(p.parts))
    return group_dir, files, inf_path


def _sanitise_dir_name(name: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "-", name.strip()).strip("-._")
    return cleaned or "Windows-Cursor-Theme"


def _unique_theme_dirname(install_root: Path, base: str) -> str:
    if not (install_root / base).exists():
        return base
    for i in range(2, 1000):
        candidate = f"{base}-{i}"
        if not (install_root / candidate).exists():
            return candidate
    raise ValueError(tr("win_pack_no_dirname", base=repr(base)))


def build_windows_theme(
    source: Path,
    install_root: Path,
    *,
    progress=None,
    theme_name: str | None = None,
    win2xcur_path: Path | None = None,
) -> WindowsImportResult:
    """Convert a Windows cursor pack (zip / folder / single file) into an
    Xcursor theme installed under ``install_root``."""
    def report(pct: int, message: str) -> None:
        if progress is not None:
            progress(pct, message)

    warnings: list[str] = []

    with tempfile.TemporaryDirectory(prefix="cursor-shuffle-win-import-") as tmp:
        tmp_path = Path(tmp)
        staging: Path | None = None
        source = Path(source).expanduser().resolve()
        if not source.exists():
            raise ValueError(tr("import_source_missing", path=source))

        win2xcur_exe = Path(win2xcur_path).expanduser() if win2xcur_path else find_win2xcur()
        if win2xcur_exe is None:
            raise Win2xcurNotFoundError(
                ["$PATH (shutil.which)", *[str(p) for p in win2xcur_search_paths()]]
            )
        report(2, tr("win_import_using", path=win2xcur_exe))

        report(3, tr("win_import_reading"))
        if source.is_file() and source.suffix.lower() == ".zip":
            staging = tmp_path / "src"
            _safe_extract_zip(source, staging)
            search_root = staging
            default_base = source.stem
        elif source.is_dir():
            search_root = source
            default_base = source.name
        elif source.is_file():
            search_root = source.parent
            default_base = source.stem
        else:
            raise ValueError(tr("win_import_bad_source"))

        if source.is_file() and source.suffix.lower() in (".cur", ".ani"):
            group_files = [source]
            inf_path = next(
                (p for p in search_root.iterdir() if p.is_file() and p.name.lower() == "install.inf"),
                None,
            )
        else:
            _group_dir, group_files, inf_path = _find_pack_group(search_root)

        inf_display: str | None = None
        inf_roles: dict[str, str] = {}
        if inf_path is not None:
            inf_display, inf_roles = parse_install_inf(inf_path)

        by_basename = {f.name.lower(): f for f in group_files}
        role_to_file: dict[str, Path] = {}
        for role, filename in inf_roles.items():
            found = by_basename.get(Path(filename).name.lower())
            if found is not None and role not in role_to_file:
                role_to_file[role] = found

        for cursor_file in group_files:
            if cursor_file in role_to_file.values():
                continue
            role = map_windows_filename(cursor_file.name)
            if role and role not in role_to_file:
                role_to_file[role] = cursor_file

        # Numeric files (01.cur .. 15.cur) in scheme order, as a last resort.
        missing = [r for r in CANONICAL_ROLES if r not in role_to_file]
        if missing and len(group_files) >= len(missing):
            numeric = []
            for f in group_files:
                m = re.fullmatch(r"(\d+)", _normalise_key(f.stem))
                if m:
                    numeric.append((int(m.group(1)), f))
            if numeric and len(numeric) == len(group_files):
                numeric.sort(key=lambda item: item[0])
                order = ["default", "help", "progress", "wait", "crosshair", "text",
                         "pencil", "not-allowed", "size_ver", "size_hor", "size_fdiag",
                         "size_bdiag", "fleur", "up-arrow", "pointer"]
                for _num, f in numeric:
                    idx = _num - 1
                    if 0 <= idx < len(order) and order[idx] not in role_to_file:
                        role_to_file[order[idx]] = f

        if not role_to_file:
            raise ValueError(tr("win_import_unmapped"))

        display_name = (theme_name or inf_display or default_base.replace("-", " ").strip()
                        or "Windows Cursor Theme")
        dir_base = _sanitise_dir_name(theme_name or inf_display or default_base)

        install_root.mkdir(parents=True, exist_ok=True)
        theme_id = _unique_theme_dirname(install_root, dir_base)
        staging_theme = Path(tempfile.mkdtemp(prefix=f".{theme_id}-", dir=install_root))
        dest_theme = install_root / theme_id
        converted = 0
        try:
            cursors_dir = staging_theme / "cursors"
            cursors_dir.mkdir()
            ordered_roles = [r for r in CANONICAL_ROLES if r in role_to_file]
            total = len(ordered_roles)
            for index, role in enumerate(ordered_roles):
                src_file = role_to_file[role]
                report(
                    5 + int(80 * index / max(1, total)),
                    tr("win_import_converting", name=src_file.name, role=role),
                )
                dest_file = cursors_dir / role
                convert_with_win2xcur(src_file, dest_file, win2xcur_path=win2xcur_exe)
                converted += 1

            # Guarantee the full 15-role set: missing anchors fall back to default.
            anchored = [r for r in CANONICAL_ROLES if (cursors_dir / r).exists()]
            if not anchored:
                raise ValueError(tr("win_import_no_cursor_created"))
            fallback = "default" if "default" in anchored else anchored[0]
            if fallback != "default":
                warnings.append(tr("win_import_missing_default", fallback=fallback))
            for role in CANONICAL_ROLES:
                if not (cursors_dir / role).exists():
                    os.symlink(fallback, cursors_dir / role)
                    warnings.append(tr("win_import_missing_role", role=role, fallback=fallback))

            for anchor, aliases in SYMLINK_ALIASES.items():
                if not (cursors_dir / anchor).exists():
                    continue
                for alias in aliases:
                    link = cursors_dir / alias
                    if link.exists() or link.is_symlink():
                        continue
                    os.symlink(anchor, link)

            report(90, tr("win_import_making_index"))
            (staging_theme / "index.theme").write_text(
                "[Icon Theme]\n"
                f"Name={display_name}\n"
                f"Comment={tr('win_import_comment')}\n",
                encoding="utf-8",
            )
            report(95, tr("win_import_installing"))
            os.replace(staging_theme, dest_theme)
        except BaseException:
            if staging_theme.exists():
                shutil.rmtree(staging_theme, ignore_errors=True)
            raise

        report(100, tr("win_import_done", name=display_name))
        return WindowsImportResult(
            theme_id=theme_id,
            theme_path=dest_theme,
            display_name=display_name,
            roles_found=[r for r in CANONICAL_ROLES if r in role_to_file],
            warnings=list(warnings),
            converted_files=converted,
        )


# Descriptive alias: the UI calls this "import", tests/callers may say "convert".
convert_windows_pack = build_windows_theme