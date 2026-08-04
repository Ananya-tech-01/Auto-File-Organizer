from pathlib import Path
import shutil
import json
import hashlib
import uuid
import time
import threading
from datetime import datetime

CATEGORY_MAP = {
    "Images": {
        ".jpg", ".jpeg", ".png", ".gif", ".bmp", ".tiff", ".webp", ".svg",
        ".heic", ".ico", ".raw", ".psd", ".ai"
    },
    "Documents": {
        ".pdf", ".doc", ".docx", ".txt", ".ppt", ".pptx", ".xls", ".xlsx",
        ".odt", ".rtf", ".csv", ".md", ".epub", ".pages", ".key", ".numbers"
    },
    "Videos": {
        ".mp4", ".mkv", ".mov", ".avi", ".wmv", ".flv", ".webm", ".m4v",
        ".3gp", ".ts"
    },
    "Audio": {
        ".mp3", ".wav", ".aac", ".flac", ".m4a", ".ogg", ".wma", ".opus",
        ".aiff", ".mid"
    },
    "Archives": {
        ".zip", ".rar", ".7z", ".tar", ".gz", ".bz2", ".xz", ".iso", ".dmg"
    },
    "Code": {
        ".py", ".js", ".ts", ".jsx", ".tsx", ".html", ".css", ".c", ".cpp",
        ".java", ".json", ".xml", ".sh", ".bat", ".ps1", ".rs", ".go", ".php",
        ".rb", ".sql", ".yaml", ".yml"
    },
    "Executables": {
        ".exe", ".msi", ".apk", ".appimage", ".deb", ".rpm", ".pkg"
    },
}

# Path to the undo log file
UNDO_LOG = Path(__file__).parent / "undo_log.json"


def get_category(file_path: Path) -> str:
    ext = file_path.suffix.lower()
    for category, extensions in CATEGORY_MAP.items():
        if ext in extensions:
            return category
    return "Others"


def get_date_category(file_path: Path) -> str:
    try:
        mtime = file_path.stat().st_mtime
        dt = datetime.fromtimestamp(mtime)
        return dt.strftime("%Y/%Y-%m")
    except Exception:
        return "Unknown_Date"


def get_size_category(file_path: Path) -> str:
    try:
        size_bytes = file_path.stat().st_size
        mb = size_bytes / (1024 * 1024)
        if mb >= 500:
            return "Huge (Over 500MB)"
        elif mb >= 50:
            return "Large (50MB to 500MB)"
        elif mb >= 1:
            return "Medium (1MB to 50MB)"
        else:
            return "Small (Under 1MB)"
    except Exception:
        return "Unknown_Size"


def get_target_folder(file_path: Path, mode: str = "category") -> str:
    if mode == "date":
        return get_date_category(file_path)
    elif mode == "size":
        return get_size_category(file_path)
    else:
        return get_category(file_path)


def safe_stat_size(file_path: Path) -> float:
    try:
        return round(file_path.stat().st_size / 1024, 2)
    except Exception:
        return 0.0


def get_file_hash(file_path: Path, max_bytes: int = 1048576) -> str:
    """Calculate MD5 hash of first 1MB for duplicate detection."""
    try:
        size = file_path.stat().st_size
        hasher = hashlib.md5()
        hasher.update(str(size).encode("utf-8"))
        with file_path.open("rb") as f:
            chunk = f.read(max_bytes)
            hasher.update(chunk)
        return hasher.hexdigest()
    except Exception:
        return ""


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


def collect_files(source_dir: Path, recursive: bool, mode: str = "category"):
    category_folder_names = set(CATEGORY_MAP.keys()) | {
        "Others", "Unknown_Date", "Huge (Over 500MB)", "Large (50MB to 500MB)",
        "Medium (1MB to 50MB)", "Small (Under 1MB)"
    }
    files = []

    if recursive:
        try:
            for item in source_dir.rglob("*"):
                try:
                    if not item.is_file() or item.name.startswith("."):
                        continue
                    rel_parts = item.relative_to(source_dir).parts
                    if any(part in category_folder_names for part in rel_parts[:-1]):
                        continue
                    files.append(item)
                except Exception:
                    continue
        except Exception:
            pass
    else:
        try:
            for item in source_dir.iterdir():
                try:
                    if item.is_file() and not item.name.startswith("."):
                        files.append(item)
                except Exception:
                    continue
        except Exception:
            pass
    return files


def save_undo_log(session: dict):
    log = load_undo_log()
    log.append(session)
    try:
        UNDO_LOG.write_text(json.dumps(log, indent=2), encoding="utf-8")
    except Exception:
        pass


def load_undo_log():
    if not UNDO_LOG.exists():
        return []
    try:
        content = UNDO_LOG.read_text(encoding="utf-8").strip()
        if not content:
            return []
        return json.loads(content)
    except Exception:
        return []


def undo_session(session_id: str):
    log = load_undo_log()
    if not log:
        return {"success": False, "message": "No actions to undo."}

    session_index = -1
    target_session = None
    for i, sess in enumerate(log):
        if sess.get("id") == session_id:
            target_session = sess
            session_index = i
            break

    if target_session is None:
        return {"success": False, "message": "Specified undo session not found."}

    restored = []
    errors = []
    for move in target_session.get("moves", []):
        src = Path(move["destination"])
        dst = Path(move["source"])
        try:
            if src.exists():
                dst.parent.mkdir(parents=True, exist_ok=True)
                if src.resolve() != dst.resolve():
                    shutil.move(str(src), str(dst))
                restored.append(dst.name)
            else:
                errors.append(f"'{src.name}' not found")
        except Exception as e:
            errors.append(f"'{src.name}': {str(e)}")

    log.pop(session_index)
    try:
        UNDO_LOG.write_text(json.dumps(log, indent=2), encoding="utf-8")
    except Exception:
        pass

    if len(restored) == 0 and errors:
        return {"success": False, "message": f"Failed to restore files: {', '.join(errors)}", "restored": [], "errors": errors}

    msg = f"Restored {len(restored)} file(s)."
    if errors:
        msg += f" (Errors: {', '.join(errors)})"
    return {"success": True, "message": msg, "restored": restored, "errors": errors}


def undo_last(folder_path: str):
    if not folder_path or not folder_path.strip():
        return {"success": False, "message": "Please enter a folder path."}

    try:
        target_dir = Path(folder_path).expanduser().resolve()
    except Exception:
        return {"success": False, "message": "Invalid folder path specified."}

    log = load_undo_log()
    if not log:
        return {"success": False, "message": "No actions to undo."}

    last = None
    for i, session in enumerate(log):
        sess_folder = session.get("folder")
        if sess_folder:
            try:
                if Path(sess_folder).resolve() == target_dir:
                    last = session
            except Exception:
                if sess_folder.lower() == str(target_dir).lower():
                    last = session

    if last is None or not last.get("id"):
        return {"success": False, "message": f"No undo history found for '{target_dir}'."}

    return undo_session(last.get("id"))


def organize_folder(folder_path: str, recursive: bool = False, mode: str = "category", selected_files: list = None):
    if not folder_path or not folder_path.strip():
        return {
            "success": False,
            "message": "Please enter a folder path.",
            "moved": [],
            "created_folders": [],
            "errors": [],
        }

    try:
        source_dir = Path(folder_path).expanduser().resolve()
    except Exception:
        return {
            "success": False,
            "message": "Invalid folder path format.",
            "moved": [],
            "created_folders": [],
            "errors": [],
        }

    if not source_dir.exists() or not source_dir.is_dir():
        return {
            "success": False,
            "message": f"Selected path '{source_dir}' is not a valid folder.",
            "moved": [],
            "created_folders": [],
            "errors": [],
        }

    moved_files = []
    created_folders = set()
    errors = []
    session_moves = []

    files_to_process = collect_files(source_dir, recursive, mode)

    if selected_files:
        selected_set = set(selected_files)
        files_to_process = [
            f for f in files_to_process
            if f.name in selected_set or str(f.relative_to(source_dir)) in selected_set
        ]

    if not files_to_process:
        return {
            "success": True,
            "message": "No files selected or found to organize in the folder.",
            "moved": [],
            "created_folders": [],
            "errors": [],
        }

    for item in files_to_process:
        target_subfolder = get_target_folder(item, mode)
        destination_dir = source_dir / target_subfolder

        try:
            if not destination_dir.exists():
                destination_dir.mkdir(parents=True, exist_ok=True)
                created_folders.add(target_subfolder)

            destination_file = unique_destination(destination_dir, item.name)

            if item.resolve() == destination_file.resolve():
                continue

            shutil.move(str(item), str(destination_file))
            moved_files.append((item.name, target_subfolder, destination_file.name))

            session_moves.append({
                "source": str(item),
                "destination": str(destination_file),
            })
        except Exception as e:
            errors.append(f"Could not move '{item.name}': {str(e)}")

    if session_moves:
        session_id = str(uuid.uuid4())
        save_undo_log({
            "id": session_id,
            "timestamp": datetime.now().isoformat(),
            "folder": str(source_dir),
            "mode": mode,
            "moves": session_moves,
        })

    if not moved_files and errors:
        return {
            "success": False,
            "message": f"Failed to organize files. Errors: {'; '.join(errors)}",
            "moved": [],
            "created_folders": [],
            "errors": errors,
        }

    msg = f"Organized {len(moved_files)} file(s) successfully using '{mode.capitalize()}' mode."
    if errors:
        msg += f" ({len(errors)} file(s) failed: {'; '.join(errors)})"

    return {
        "success": True,
        "message": msg,
        "moved": moved_files,
        "created_folders": sorted(list(created_folders)),
        "errors": errors,
    }


def preview_items(folder_path: str, recursive: bool = False, mode: str = "category"):
    if not folder_path or not folder_path.strip():
        return []

    try:
        source_dir = Path(folder_path).expanduser().resolve()
    except Exception:
        return []

    if not source_dir.exists() or not source_dir.is_dir():
        return []

    collected = collect_files(source_dir, recursive, mode)
    if not collected:
        return []

    # Fast duplicate check: Group files by exact byte size first
    size_map = {}
    for item in collected:
        try:
            sz = item.stat().st_size
        except Exception:
            sz = -1
        size_map.setdefault(sz, []).append(item)

    # Compute MD5 hashes ONLY for files that share identical byte sizes
    hashes = {}
    for sz, items in size_map.items():
        if sz > 0 and len(items) > 1:
            for item in items:
                f_hash = get_file_hash(item)
                if f_hash:
                    hashes[item] = f_hash

    files = []
    seen_hashes = set()
    for item in collected:
        f_hash = hashes.get(item, "")
        is_dup = False
        if f_hash:
            if f_hash in seen_hashes:
                is_dup = True
            else:
                seen_hashes.add(f_hash)

        rel_path = str(item.relative_to(source_dir)) if recursive else item.name
        files.append({
            "name": item.name,
            "rel_path": rel_path,
            "size_kb": safe_stat_size(item),
            "category": get_category(item),
            "target_folder": get_target_folder(item, mode),
            "hash": f_hash,
            "is_duplicate": is_dup,
        })
    return files


# ─── Background Folder Watcher Class ──────────────────────────────────────────
class FolderWatcher:
    def __init__(self):
        self.monitored_folder = None
        self.recursive = False
        self.mode = "category"
        self.is_running = False
        self._thread = None

    def start(self, folder_path: str, recursive: bool = False, mode: str = "category"):
        self.monitored_folder = folder_path
        self.recursive = recursive
        self.mode = mode
        self.is_running = True
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def stop(self):
        self.is_running = False

    def get_status(self):
        return {
            "is_running": self.is_running,
            "folder": self.monitored_folder,
            "mode": self.mode,
            "recursive": self.recursive,
        }

    def _run(self):
        while self.is_running:
            if self.monitored_folder:
                try:
                    organize_folder(self.monitored_folder, self.recursive, self.mode)
                except Exception:
                    pass
            time.sleep(5)


watcher_service = FolderWatcher()