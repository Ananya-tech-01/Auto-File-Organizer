from pathlib import Path
import shutil
import json
from datetime import datetime

CATEGORY_MAP = {
    "Images": {".jpg", ".jpeg", ".png", ".gif", ".bmp", ".tiff", ".webp", ".svg"},
    "Documents": {".pdf", ".doc", ".docx", ".txt", ".ppt", ".pptx", ".xls", ".xlsx", ".odt"},
    "Videos": {".mp4", ".mkv", ".mov", ".avi", ".wmv", ".flv", ".webm"},
    "Audio": {".mp3", ".wav", ".aac", ".flac", ".m4a", ".ogg"},
    "Archives": {".zip", ".rar", ".7z", ".tar", ".gz"},
    "Code": {".py", ".js", ".html", ".css", ".c", ".cpp", ".java", ".json", ".xml"},
}

# Path to the undo log file (stored in the same directory as this script)
UNDO_LOG = Path(__file__).parent / "undo_log.json"


def get_category(file_path: Path) -> str:
    ext = file_path.suffix.lower()
    for category, extensions in CATEGORY_MAP.items():
        if ext in extensions:
            return category
    return "Others"


def unique_destination(dest_dir: Path, filename: str) -> Path:
    target = dest_dir / filename
    if not target.exists():
        return target
    stem = Path(filename).stem
    suffix = Path(filename).suffix
    counter = 1
    while True:
        new_name = f"{stem}_{counter}{suffix}"
        target = dest_dir / new_name
        if not target.exists():
            return target
        counter += 1


# ─── NEW: collect files recursively or flat ───────────────────────────────────
def collect_files(source_dir: Path, recursive: bool):
    """Return all non-hidden files from source_dir.
    If recursive=True, also descend into subdirectories
    (but skip the category folders we create ourselves).
    """
    category_folder_names = set(CATEGORY_MAP.keys()) | {"Others"}
    files = []
    if recursive:
        for item in source_dir.rglob("*"):
            if not item.is_file():
                continue
            if item.name.startswith("."):
                continue
            # Skip files already inside a category folder
            if item.parent.name in category_folder_names and item.parent.parent == source_dir:
                continue
            files.append(item)
    else:
        for item in source_dir.iterdir():
            if item.is_file() and not item.name.startswith("."):
                files.append(item)
    return files


# ─── NEW: save a session's moves to undo_log.json ─────────────────────────────
def save_undo_log(session: dict):
    log = []
    if UNDO_LOG.exists():
        try:
            log = json.loads(UNDO_LOG.read_text(encoding="utf-8"))
        except Exception:
            log = []
    log.append(session)
    UNDO_LOG.write_text(json.dumps(log, indent=2), encoding="utf-8")


# ─── NEW: load undo log ────────────────────────────────────────────────────────
def load_undo_log():
    if not UNDO_LOG.exists():
        return []
    try:
        return json.loads(UNDO_LOG.read_text(encoding="utf-8"))
    except Exception:
        return []


# ─── NEW: undo last session ───────────────────────────────────────────────────
def undo_last(folder_path: str):
    log = load_undo_log()
    if not log:
        return {"success": False, "message": "No actions to undo."}

    # Find the last session for this folder
    last = None
    last_index = -1
    for i, session in enumerate(log):
        if session.get("folder") == str(Path(folder_path).expanduser().resolve()):
            last = session
            last_index = i

    if last is None:
        return {"success": False, "message": "No undo history found for this folder."}

    restored = []
    errors = []
    for move in last.get("moves", []):
        src = Path(move["destination"])
        dst = Path(move["source"])
        try:
            if src.exists():
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.move(str(src), str(dst))
                restored.append(dst.name)
            else:
                errors.append(f"{src.name} not found")
        except Exception as e:
            errors.append(str(e))

    # Remove the used session from log
    log.pop(last_index)
    UNDO_LOG.write_text(json.dumps(log, indent=2), encoding="utf-8")

    msg = f"Restored {len(restored)} file(s)."
    if errors:
        msg += f" Errors: {', '.join(errors)}"
    return {"success": True, "message": msg, "restored": restored}


# ─── MODIFIED: organize_folder now accepts recursive flag ─────────────────────
def organize_folder(folder_path: str, recursive: bool = False):
    source_dir = Path(folder_path).expanduser().resolve()

    if not source_dir.exists() or not source_dir.is_dir():
        return {
            "success": False,
            "message": "Selected path is not a valid folder.",
            "moved": [],
            "created_folders": [],
        }

    moved_files = []
    created_folders = set()
    session_moves = []  # for undo log

    for item in collect_files(source_dir, recursive):
        category = get_category(item)
        destination_dir = source_dir / category
        if not destination_dir.exists():
            destination_dir.mkdir(parents=True, exist_ok=True)
            created_folders.add(category)

        destination_file = unique_destination(destination_dir, item.name)
        shutil.move(str(item), str(destination_file))
        moved_files.append((item.name, category, destination_file.name))

        # Record for undo
        session_moves.append({
            "source": str(item),
            "destination": str(destination_file),
        })

    # Save undo log
    if session_moves:
        save_undo_log({
            "timestamp": datetime.now().isoformat(),
            "folder": str(source_dir),
            "moves": session_moves,
        })

    return {
        "success": True,
        "message": f"Organized {len(moved_files)} file(s) successfully.",
        "moved": moved_files,
        "created_folders": sorted(list(created_folders)),
    }


# ─── MODIFIED: preview_items now accepts recursive flag ───────────────────────
def preview_items(folder_path: str, recursive: bool = False):
    source_dir = Path(folder_path).expanduser().resolve()

    if not source_dir.exists() or not source_dir.is_dir():
        return []

    files = []
    for item in collect_files(source_dir, recursive):
        files.append({
            "name": item.name,
            "size_kb": round(item.stat().st_size / 1024, 2),
            "category": get_category(item),
        })
    return files