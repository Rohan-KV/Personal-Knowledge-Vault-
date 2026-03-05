import sqlite3
import os
from datetime import datetime
from functools import wraps

from flask import Flask, abort, flash, g, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

from db_setup import setup_db


app = Flask(__name__)
app.config["SECRET_KEY"] = os.getenv("VAULT_SECRET_KEY", "dev-secret-change-me")
app.config["DATABASE"] = "db/vault.db"


def now_iso() -> str:
    return datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")


def get_db() -> sqlite3.Connection:
    if "db" not in g:
        g.db = sqlite3.connect(app.config["DATABASE"])
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


@app.teardown_appcontext
def close_db(_exception):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def login_required(view_func):
    @wraps(view_func)
    def wrapped_view(*args, **kwargs):
        if session.get("user_id") is None:
            return redirect(url_for("login"))
        return view_func(*args, **kwargs)

    return wrapped_view


def parse_tags(raw_tags: str) -> list[str]:
    unique = []
    seen = set()
    for item in raw_tags.split(","):
        tag = item.strip().lower()
        if not tag or tag in seen:
            continue
        seen.add(tag)
        unique.append(tag)
    return unique


def update_note_tags(db: sqlite3.Connection, note_id: int, raw_tags: str):
    tags = parse_tags(raw_tags)
    db.execute("DELETE FROM note_tags WHERE note_id = ?", (note_id,))
    for tag_name in tags:
        db.execute("INSERT OR IGNORE INTO tags(name) VALUES (?)", (tag_name,))
        tag_row = db.execute("SELECT id FROM tags WHERE name = ?", (tag_name,)).fetchone()
        db.execute(
            "INSERT OR IGNORE INTO note_tags(note_id, tag_id) VALUES (?, ?)",
            (note_id, tag_row["id"]),
        )


def note_by_owner(db: sqlite3.Connection, note_id: int, user_id: int):
    row = db.execute(
        "SELECT * FROM notes WHERE id = ? AND user_id = ?",
        (note_id, user_id),
    ).fetchone()
    if row is None:
        abort(404)
    return row


@app.route("/")
def home():
    if session.get("user_id"):
        return redirect(url_for("notes"))
    return redirect(url_for("login"))


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        if not username or not password:
            flash("Username and password are required.", "error")
            return render_template("register.html")

        db = get_db()
        try:
            db.execute(
                "INSERT INTO users(username, password_hash, created_at) VALUES (?, ?, ?)",
                (username, generate_password_hash(password), now_iso()),
            )
            db.commit()
        except sqlite3.IntegrityError:
            flash("Username already exists.", "error")
            return render_template("register.html")

        flash("Account created. You can now sign in.", "success")
        return redirect(url_for("login"))

    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        db = get_db()
        user = db.execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()
        if user is None or not check_password_hash(user["password_hash"], password):
            flash("Invalid username or password.", "error")
            return render_template("login.html")

        session.clear()
        session["user_id"] = user["id"]
        session["username"] = user["username"]
        return redirect(url_for("notes"))

    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


@app.route("/notes")
@login_required
def notes():
    user_id = session["user_id"]
    search = request.args.get("q", "").strip()
    important_only = request.args.get("important") == "1"
    archived_mode = request.args.get("archived", "0")
    tag_filter = request.args.get("tag", "").strip().lower()

    conditions = ["n.user_id = ?"]
    params = [user_id]

    if search:
        conditions.append("(n.title LIKE ? OR n.content LIKE ?)")
        like = f"%{search}%"
        params.extend([like, like])
    if important_only:
        conditions.append("n.important = 1")
    if archived_mode == "1":
        conditions.append("n.archived = 1")
    elif archived_mode == "0":
        conditions.append("n.archived = 0")
    if tag_filter:
        conditions.append(
            """EXISTS (
                SELECT 1 FROM note_tags ntf
                JOIN tags tf ON tf.id = ntf.tag_id
                WHERE ntf.note_id = n.id AND tf.name = ?
            )"""
        )
        params.append(tag_filter)

    where_clause = " AND ".join(conditions)

    db = get_db()
    rows = db.execute(
        f"""
        SELECT
            n.*,
            COALESCE(GROUP_CONCAT(t.name, ', '), '') AS tags
        FROM notes n
        LEFT JOIN note_tags nt ON nt.note_id = n.id
        LEFT JOIN tags t ON t.id = nt.tag_id
        WHERE {where_clause}
        GROUP BY n.id
        ORDER BY n.updated_at DESC, n.id DESC
        """,
        params,
    ).fetchall()

    all_tags = db.execute(
        """
        SELECT DISTINCT t.name
        FROM tags t
        JOIN note_tags nt ON nt.tag_id = t.id
        JOIN notes n ON n.id = nt.note_id
        WHERE n.user_id = ?
        ORDER BY t.name ASC
        """,
        (user_id,),
    ).fetchall()

    return render_template(
        "notes.html",
        notes=rows,
        all_tags=all_tags,
        q=search,
        important=important_only,
        archived=archived_mode,
        tag=tag_filter,
    )


@app.route("/notes/create", methods=["GET", "POST"])
@login_required
def create_note():
    if request.method == "GET":
        return render_template("create_note.html")

    title = request.form.get("title", "").strip()
    content = request.form.get("content", "").strip()
    raw_tags = request.form.get("tags", "")
    important = 1 if request.form.get("important") == "1" else 0

    if not title or not content:
        flash("Title and content are required.", "error")
        return render_template("create_note.html")

    db = get_db()
    cur = db.execute(
        """
        INSERT INTO notes(user_id, title, content, important, archived, created_at, updated_at)
        VALUES (?, ?, ?, ?, 0, ?, ?)
        """,
        (session["user_id"], title, content, important, now_iso(), now_iso()),
    )
    update_note_tags(db, cur.lastrowid, raw_tags)
    db.commit()
    flash("Note created.", "success")
    return redirect(url_for("notes"))


@app.route("/notes/<int:note_id>/edit", methods=["GET", "POST"])
@login_required
def edit_note(note_id: int):
    db = get_db()
    note = note_by_owner(db, note_id, session["user_id"])
    tag_rows = db.execute(
        """
        SELECT t.name
        FROM tags t
        JOIN note_tags nt ON nt.tag_id = t.id
        WHERE nt.note_id = ?
        ORDER BY t.name ASC
        """,
        (note_id,),
    ).fetchall()
    tag_text = ", ".join([row["name"] for row in tag_rows])

    if request.method == "POST":
        title = request.form.get("title", "").strip()
        content = request.form.get("content", "").strip()
        raw_tags = request.form.get("tags", "")
        important = 1 if request.form.get("important") == "1" else 0
        archived = 1 if request.form.get("archived") == "1" else 0

        if not title or not content:
            flash("Title and content are required.", "error")
            return render_template("edit_note.html", note=note, tag_text=tag_text)

        db.execute(
            """
            UPDATE notes
            SET title = ?, content = ?, important = ?, archived = ?, updated_at = ?
            WHERE id = ? AND user_id = ?
            """,
            (title, content, important, archived, now_iso(), note_id, session["user_id"]),
        )
        update_note_tags(db, note_id, raw_tags)
        db.commit()
        flash("Note updated.", "success")
        return redirect(url_for("notes"))

    return render_template("edit_note.html", note=note, tag_text=tag_text)


@app.route("/notes/<int:note_id>/delete", methods=["POST"])
@login_required
def delete_note(note_id: int):
    db = get_db()
    note_by_owner(db, note_id, session["user_id"])
    db.execute("DELETE FROM note_tags WHERE note_id = ?", (note_id,))
    db.execute("DELETE FROM notes WHERE id = ? AND user_id = ?", (note_id, session["user_id"]))
    db.commit()
    flash("Note deleted.", "success")
    return redirect(url_for("notes"))


@app.route("/notes/<int:note_id>/toggle-important", methods=["POST"])
@login_required
def toggle_important(note_id: int):
    db = get_db()
    note = note_by_owner(db, note_id, session["user_id"])
    new_value = 0 if note["important"] else 1
    db.execute(
        "UPDATE notes SET important = ?, updated_at = ? WHERE id = ? AND user_id = ?",
        (new_value, now_iso(), note_id, session["user_id"]),
    )
    db.commit()
    return redirect(url_for("notes"))


@app.route("/notes/<int:note_id>/toggle-archived", methods=["POST"])
@login_required
def toggle_archived(note_id: int):
    db = get_db()
    note = note_by_owner(db, note_id, session["user_id"])
    new_value = 0 if note["archived"] else 1
    db.execute(
        "UPDATE notes SET archived = ?, updated_at = ? WHERE id = ? AND user_id = ?",
        (new_value, now_iso(), note_id, session["user_id"]),
    )
    db.commit()
    return redirect(url_for("notes"))


setup_db()


if __name__ == "__main__":
    app.run(debug=True)
