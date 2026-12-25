"""CTF challenge: SQL injection in a login form. VULNERABLE ON PURPOSE."""

import os
import secrets
import sqlite3

from flask import Flask, render_template_string, request

FLAG = os.environ["FLAG"]
DATABASE = "/tmp/app.db"

app = Flask(__name__)

PAGE = """<!doctype html>
<title>Staff portal</title>
<style>body{font-family:sans-serif;max-width:24rem;margin:4rem auto}input{display:block;margin:.5rem 0}</style>
<h1>Staff portal</h1>
<form method="post">
  <input name="username" placeholder="Username">
  <input name="password" type="password" placeholder="Password">
  <button>Log in</button>
</form>
<p>{{ message }}</p>"""


def create_database() -> None:
    if os.path.exists(DATABASE):
        os.remove(DATABASE)
    with sqlite3.connect(DATABASE) as db:
        db.execute("CREATE TABLE users (username TEXT, password TEXT)")
        db.executemany(
            "INSERT INTO users VALUES (?, ?)",
            [("guest", "guest"), ("admin", secrets.token_hex(16))],
        )


create_database()


@app.get("/healthz")
def healthz() -> str:
    return "ok"


@app.route("/", methods=["GET", "POST"])
def login() -> str:
    message = ""
    if request.method == "POST":
        username = request.form.get("username", "")
        password = request.form.get("password", "")
        # The vulnerability: user input is pasted into the query.
        query = (
            f"SELECT username FROM users WHERE username = '{username}' AND password = '{password}'"
        )
        # Read-only, so a player cannot break their own instance.
        db = sqlite3.connect(f"file:{DATABASE}?mode=ro", uri=True)
        try:
            row = db.execute(query).fetchone()
            if row is None:
                message = "Wrong username or password."
            elif row[0] == "admin":
                message = f"Welcome admin! {FLAG}"
            else:
                message = f"Welcome {row[0]}. Only the admin can see the flag."
        except sqlite3.Error as error:
            message = f"Database error: {error}"
        finally:
            db.close()
    return render_template_string(PAGE, message=message)
