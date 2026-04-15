from flask import Flask, render_template, request, redirect, url_for, flash
from organizer import organize_folder, preview_items, undo_last, load_undo_log
from pathlib import Path

app = Flask(__name__)
app.secret_key = "file-organizer-secret-key"


@app.route("/", methods=["GET", "POST"])
def index():
    result = None
    files = []
    folder_path = ""
    recursive = False

    if request.method == "POST":
        folder_path = request.form.get("folder_path", "").strip()
        # NEW: read the recursive checkbox
        recursive = request.form.get("recursive") == "on"

        if not folder_path:
            flash("Please enter a folder path.", "error")
            return redirect(url_for("index"))

        files = preview_items(folder_path, recursive)
        result = organize_folder(folder_path, recursive)

        if result["success"]:
            flash(result["message"], "success")
        else:
            flash(result["message"], "error")

    return render_template("index.html", result=result, files=files,
                           folder_path=folder_path, recursive=recursive)


@app.route("/preview", methods=["POST"])
def preview():
    folder_path = request.form.get("folder_path", "").strip()
    # NEW: read the recursive checkbox
    recursive = request.form.get("recursive") == "on"
    files = preview_items(folder_path, recursive)
    return render_template("index.html", result=None, files=files,
                           folder_path=folder_path, recursive=recursive)


# ─── NEW: Undo route ──────────────────────────────────────────────────────────
@app.route("/undo", methods=["POST"])
def undo():
    folder_path = request.form.get("folder_path", "").strip()
    if not folder_path:
        flash("Enter a folder path to undo.", "error")
        return redirect(url_for("index"))

    result = undo_last(folder_path)
    if result["success"]:
        flash(result["message"], "success")
    else:
        flash(result["message"], "error")

    return redirect(url_for("index"))


if __name__ == "__main__":
    app.run(debug=True)