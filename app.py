import os
import sys
import threading
import time
import webbrowser
import tkinter as tk
from tkinter import filedialog
from pathlib import Path
from flask import Flask, render_template, request, redirect, url_for, flash, jsonify
from organizer import (
    organize_folder, preview_items, undo_last, undo_session,
    load_undo_log, watcher_service
)

# PyInstaller bundle path resolution for single-file EXE
if getattr(sys, 'frozen', False):
    bundle_dir = Path(sys._MEIPASS)
    app = Flask(__name__,
                template_folder=str(bundle_dir / "templates"),
                static_folder=str(bundle_dir / "static"))
else:
    app = Flask(__name__)

app.secret_key = os.environ.get("SECRET_KEY", "file-organizer-secret-key")


@app.route("/", methods=["GET", "POST"])
def index():
    result = None
    files = []
    folder_path = ""
    recursive = False
    mode = "category"

    if request.method == "POST":
        folder_path = request.form.get("folder_path", "").strip()
        recursive = request.form.get("recursive") == "on"
        mode = request.form.get("mode", "category")
        selected_files = request.form.getlist("selected_files")

        if not folder_path:
            flash("Please enter a folder path.", "error")
            return redirect(url_for("index"))

        try:
            target_path = Path(folder_path).expanduser().resolve()
            if not target_path.exists() or not target_path.is_dir():
                flash(f"Path '{folder_path}' is not a valid folder on the system.", "error")
                return render_template("index.html", result=None, files=[],
                                       folder_path=folder_path, recursive=recursive, mode=mode)
        except Exception:
            flash("Invalid folder path format.", "error")
            return redirect(url_for("index"))

        result = organize_folder(folder_path, recursive, mode, selected_files)

        if result["success"]:
            flash(result["message"], "success")
        else:
            flash(result["message"], "error")

    return render_template("index.html", result=result, files=files,
                           folder_path=folder_path, recursive=recursive, mode=mode)


@app.route("/preview", methods=["POST"])
def preview():
    folder_path = request.form.get("folder_path", "").strip()
    recursive = request.form.get("recursive") == "on"
    mode = request.form.get("mode", "category")

    if not folder_path:
        flash("Please enter a folder path to preview.", "error")
        return redirect(url_for("index"))

    try:
        target_path = Path(folder_path).expanduser().resolve()
        if not target_path.exists() or not target_path.is_dir():
            flash(f"Path '{folder_path}' is not a valid folder on the system.", "error")
            return render_template("index.html", result=None, files=[],
                                   folder_path=folder_path, recursive=recursive, mode=mode)
    except Exception:
        flash("Invalid folder path format.", "error")
        return redirect(url_for("index"))

    files = preview_items(folder_path, recursive, mode)
    if not files:
        flash("No organize-able files found in this folder.", "info")

    return render_template("index.html", result=None, files=files,
                           folder_path=folder_path, recursive=recursive, mode=mode)


@app.route("/undo", methods=["POST"])
def undo():
    folder_path = request.form.get("folder_path", "").strip()
    if not folder_path:
        flash("Please enter a folder path to undo.", "error")
        return redirect(url_for("index"))

    result = undo_last(folder_path)
    if result["success"]:
        flash(result["message"], "success")
    else:
        flash(result["message"], "error")

    return redirect(url_for("index"))


@app.route("/undo/<session_id>", methods=["POST"])
def undo_by_id(session_id):
    result = undo_session(session_id)
    if result["success"]:
        flash(result["message"], "success")
    else:
        flash(result["message"], "error")
    return redirect(url_for("index"))


@app.route("/api/select-folder", methods=["POST"])
def select_folder():
    try:
        root = tk.Tk()
        root.withdraw()
        root.attributes('-topmost', True)
        selected = filedialog.askdirectory(title="Select Folder to Organize")
        root.destroy()
        if selected:
            return jsonify({"success": True, "path": selected})
        return jsonify({"success": False, "message": "No folder selected."})
    except Exception as e:
        return jsonify({"success": False, "message": str(e)})


@app.route("/api/undo-history", methods=["GET"])
def undo_history():
    log = load_undo_log()
    return jsonify({"success": True, "history": log})


@app.route("/api/watcher/status", methods=["GET"])
def watcher_status():
    return jsonify({"success": True, "status": watcher_service.get_status()})


@app.route("/api/watcher/start", methods=["POST"])
def watcher_start():
    data = request.get_json(silent=True) or request.form
    folder = data.get("folder_path", "").strip()
    mode = data.get("mode", "category")
    recursive = data.get("recursive") in [True, "on", "true"]

    if not folder or not Path(folder).exists():
        return jsonify({"success": False, "message": "Valid folder path required."})

    watcher_service.start(folder, recursive, mode)
    return jsonify({"success": True, "status": watcher_service.get_status()})


@app.route("/api/watcher/stop", methods=["POST"])
def watcher_stop():
    watcher_service.stop()
    return jsonify({"success": True, "status": watcher_service.get_status()})


def open_browser():
    time.sleep(1.2)
    webbrowser.open("http://127.0.0.1:5000")


if __name__ == "__main__":
    if not os.environ.get("WERKZEUG_RUN_MAIN"):
        threading.Thread(target=open_browser, daemon=True).start()
    app.run(debug=True)