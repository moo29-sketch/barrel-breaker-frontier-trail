import hashlib
import os
import re
import secrets
import sqlite3
import time
from contextlib import closing
from pathlib import Path

from flask import Flask, g, jsonify, make_response, render_template, request
from werkzeug.security import check_password_hash, generate_password_hash

SCHEMA = """
CREATE TABLE IF NOT EXISTS account (
    id INTEGER PRIMARY KEY, username TEXT NOT NULL UNIQUE,
    display TEXT NOT NULL, password_hash TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS login (
    token_hash TEXT PRIMARY KEY, owner INTEGER NOT NULL REFERENCES account,
    expires INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS result (
    id INTEGER PRIMARY KEY, owner INTEGER NOT NULL REFERENCES account,
    run_key TEXT NOT NULL, mode TEXT NOT NULL, difficulty TEXT NOT NULL,
    level INTEGER NOT NULL, score INTEGER NOT NULL, misses INTEGER NOT NULL,
    elapsed INTEGER NOT NULL, outcome TEXT NOT NULL,
    saved_at TEXT DEFAULT CURRENT_TIMESTAMP, UNIQUE(owner, run_key)
);
"""


def create_app(database=None):
    app = Flask(__name__)
    app.config.update(MAX_CONTENT_LENGTH=8192, LOGIN_SECONDS=3600,
                      SECURE_COOKIE=os.environ.get("BARREL_SECURE_COOKIE") == "1")
    path = Path(database or os.environ.get("BARREL_DATABASE", "data/barrel.sqlite3"))
    path.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(path)) as db, db:
        db.executescript(SCHEMA)

    def db_conn():
        if "db" not in g:
            g.db = sqlite3.connect(path)
            g.db.row_factory = sqlite3.Row
            g.db.execute("PRAGMA foreign_keys = ON")
        return g.db

    @app.teardown_appcontext
    def close_db(error):
        if "db" in g:
            g.db.close()

    def digest(token):
        return hashlib.sha256(token.encode()).hexdigest()

    def session_key():
        return digest(request.cookies.get("barrel_login", ""))

    def account(db):
        return db.execute(
            """SELECT account.* FROM account JOIN login ON login.owner=account.id
               WHERE token_hash=? AND expires>?""", (session_key(), int(time.time()))
        ).fetchone()

    def issue_login(db, owner):
        token = secrets.token_urlsafe(32)
        now = int(time.time())
        db.execute("DELETE FROM login WHERE expires<=? OR token_hash=?", (now, session_key()))
        db.execute("INSERT INTO login VALUES (?, ?, ?)",
                   (digest(token), owner, now + app.config["LOGIN_SECONDS"]))
        response = make_response(jsonify(ok=True))
        response.set_cookie("barrel_login", token, httponly=True, samesite="Lax",
                            secure=app.config["SECURE_COOKIE"], max_age=app.config["LOGIN_SECONDS"])
        return response

    @app.after_request
    def no_cache(response):
        if request.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"
        return response

    @app.get("/")
    def index():
        return render_template("index.html")

    @app.route("/api/<action>", methods=["GET", "POST"])
    def api(action):
        db = db_conn()
        player = account(db)
        if request.method == "GET":
            if action != "profile":
                return jsonify(error="Unknown action."), 404
            if player is None:
                return jsonify(account=None, results=[])
            results = db.execute(
                """SELECT mode,difficulty,level,score,misses,elapsed,outcome,saved_at
                   FROM result WHERE owner=? ORDER BY id DESC LIMIT 30""", (player["id"],)
            )
            return jsonify(account={"username": player["username"], "display": player["display"]},
                           results=[dict(row) for row in results])

        body = request.get_json(silent=True)
        if not isinstance(body, dict):
            return jsonify(error="Send a JSON object."), 400
        with db:
            if action in ("register", "login"):
                username = body.get("username")
                password = body.get("password")
                if not isinstance(username, str) or not isinstance(password, str):
                    return jsonify(error="Enter a username and password."), 400
                username = username.strip().lower()
                if not re.fullmatch(r"[a-z0-9_]{3,24}", username) or not 8 <= len(password) <= 128:
                    return jsonify(error="Use 3 to 24 username characters and 8 to 128 password characters."), 400
                if action == "register":
                    try:
                        owner = db.execute(
                            "INSERT INTO account(username,display,password_hash) VALUES (?,?,?)",
                            (username, username, generate_password_hash(password)),
                        ).lastrowid
                    except sqlite3.IntegrityError:
                        return jsonify(error="That username is taken."), 409
                else:
                    row = db.execute("SELECT * FROM account WHERE username=?", (username,)).fetchone()
                    if row is None or not check_password_hash(row["password_hash"], password):
                        return jsonify(error="Username or password is incorrect."), 401
                    owner = row["id"]
                return issue_login(db, owner)
            if action == "logout":
                db.execute("DELETE FROM login WHERE token_hash=?", (session_key(),))
                response = make_response(jsonify(ok=True))
                response.delete_cookie("barrel_login", secure=app.config["SECURE_COOKIE"],
                                       httponly=True, samesite="Lax")
                return response
            if player is None:
                return jsonify(error="Sign in to continue."), 401
            if action == "name":
                name = body.get("display")
                if not isinstance(name, str) or not 1 <= len(name.strip()) <= 32:
                    return jsonify(error="Enter a display name from 1 to 32 characters."), 400
                db.execute("UPDATE account SET display=? WHERE id=?", (name.strip(), player["id"]))
                return jsonify(ok=True)
            if action == "password":
                old, new = body.get("current"), body.get("replacement")
                if not isinstance(old, str) or len(old) > 128 or not check_password_hash(player["password_hash"], old):
                    return jsonify(error="Current password is incorrect."), 401
                if not isinstance(new, str) or not 8 <= len(new) <= 128:
                    return jsonify(error="Use 8 to 128 characters for the new password."), 400
                db.execute("UPDATE account SET password_hash=? WHERE id=?",
                           (generate_password_hash(new), player["id"]))
                db.execute("DELETE FROM login WHERE owner=?", (player["id"],))
                return issue_login(db, player["id"])
            if action == "save":
                key = body.get("key")
                allowed = {"mode": ("story", "arcade", "timed"),
                           "difficulty": ("easy", "medium", "hard", "impossible"),
                           "outcome": ("cleared", "lost")}
                limits = {"level": (1, 20), "score": (0, 1_000_000),
                          "misses": (0, 1_000_000), "elapsed": (0, 86_400_000)}
                if (not isinstance(key, str) or not re.fullmatch(r"[0-9a-f-]{36}", key)
                        or any(body.get(field) not in values for field, values in allowed.items())
                        or any(type(body.get(field)) is not int or not low <= body[field] <= high
                               for field, (low, high) in limits.items())):
                    return jsonify(error="Invalid stage result."), 400
                if body.get("username") != player["username"]:
                    return jsonify(error="Sign in as the player who started this stage."), 409
                db.execute(
                    """INSERT INTO result(owner,run_key,mode,difficulty,level,score,misses,elapsed,outcome)
                       VALUES (?,?,?,?,?,?,?,?,?) ON CONFLICT(owner,run_key) DO NOTHING""",
                    (player["id"], key, body["mode"], body["difficulty"], body["level"],
                     body["score"], body["misses"], body["elapsed"], body["outcome"]),
                )
                return jsonify(ok=True)
            return jsonify(error="Unknown action."), 404


    return app


if __name__ == "__main__":
    create_app().run()
