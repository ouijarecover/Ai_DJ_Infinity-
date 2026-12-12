"""Install and launch single-file PyDJ tools."""
import ast
import sqlite3
import tkinter as tk
from contextlib import closing
from pathlib import Path
from tkinter import filedialog, messagebox

from skin_panel import open_panel


DATABASE = Path(__file__).with_name("extensions.sqlite3")


def open_extensions(app):
    body = open_panel(app, "Extensions")
    try:
        with closing(sqlite3.connect(DATABASE)) as db:
            db.execute("CREATE TABLE IF NOT EXISTS tools (name TEXT PRIMARY KEY COLLATE NOCASE, source TEXT NOT NULL)")

    except sqlite3.Error as error:
        tk.Label(body, text=f"Cannot open extension library: {error}").pack()
        return

    status = tk.StringVar(value="Choose a Python file to install.")
    folder = Path(__file__).resolve().parent
    controls = tk.Frame(body)
    controls.pack(fill="x", padx=12, pady=4)
    tk.Label(body, textvariable=status, wraplength=420).pack(fill="x")
    tools = tk.LabelFrame(body, text="Python extensions")
    tools.pack(fill="x", padx=12, pady=4)

    def choose_file():
        path = filedialog.askopenfilename(parent=body, initialdir=folder, title="Install a trusted PyDJ extension",
                                          filetypes=[("PyDJ Python extension", "*.py")])
        if path:
            install(path)

    def install(path):
        try:
            file = Path(path)
            source = file.read_text(encoding="utf-8-sig")
            tree = ast.parse(source, filename=file.name)
            compile(tree, file.name, "exec")
            if not any(isinstance(node, ast.FunctionDef) and node.name == "open_extension"
                       for node in tree.body):
                raise ValueError("The file must define open_extension(app).")
            with closing(sqlite3.connect(DATABASE)) as db, db:
                db.execute("INSERT INTO tools VALUES (?, ?)", (file.stem, source))
        except sqlite3.IntegrityError:
            status.set("Already installed. Remove the existing copy before installing a replacement.")
            return
        except (OSError, ValueError, SyntaxError, sqlite3.Error) as error:
            status.set(f"Installation failed: {error}")
            return
        refresh()
        status.set(f"Installed {file.stem}.")

    def launch(name):
        try:
            with closing(sqlite3.connect(DATABASE)) as db:
                row = db.execute("SELECT source FROM tools WHERE name = ?", (name,)).fetchone()
            if row is None:
                raise ValueError("This extension has been removed.")
            namespace = {"__name__": "pydj_extension"}
            exec(compile(row[0], name + ".py", "exec"), namespace)
            namespace["open_extension"](app)
        except Exception as error:
            status.set(f"Could not open {name}: {error}")

    def remove(name):
        if not messagebox.askyesno("Remove extension", f"Remove {name} from PyDJ?", parent=body):
            return
        try:
            with closing(sqlite3.connect(DATABASE)) as db, db:
                db.execute("DELETE FROM tools WHERE name = ?", (name,))
        except sqlite3.Error as error:
            status.set(f"Removal failed: {error}")
            return
        refresh()
        status.set(f"Removed {name}.")

    def refresh():
        try:
            with closing(sqlite3.connect(DATABASE)) as db:
                installed = [name for name, in db.execute("SELECT name FROM tools ORDER BY name COLLATE NOCASE")]
        except (OSError, sqlite3.Error) as error:
            status.set(f"Cannot read extensions: {error}")
            return
        for widget in tools.winfo_children():
            widget.destroy()
        if not installed:
            tk.Label(tools, text="No extensions installed.").pack(pady=6)
        for name in installed:
            row = tk.Frame(tools)
            row.pack(fill="x")
            tk.Label(row, text=name).pack(side="left")
            tk.Button(row, text="Remove", command=lambda n=name: remove(n)).pack(side="right")
            tk.Button(row, text="Open", command=lambda n=name: launch(n)).pack(side="right")

    tk.Button(controls, text="Install from file...", command=choose_file).pack(side="left")
    tk.Button(controls, text="Refresh", command=refresh).pack(side="right")
    refresh()
    return body
