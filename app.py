import os
import secrets
from pathlib import Path

from dotenv import dotenv_values
from flask import Flask, abort, g, redirect, render_template, request, session, url_for

import auth

ROOT = Path(__file__).resolve().parent
DISCORD_KEYS = ("DISCORD_CLIENT_ID", "DISCORD_CLIENT_SECRET", "DISCORD_REDIRECT_URI",
                "DISCORD_GUILD_ID", "DISCORD_ADMIN_ROLE_ID")


def load_secret_key():
    path = ROOT / "secret_key"
    if not path.exists():
        path.write_text(secrets.token_hex(32), encoding="utf-8")
    return path.read_text(encoding="utf-8")


app = Flask(__name__)
env = {**dotenv_values(ROOT / ".env", encoding="utf-8-sig"), **os.environ}
app.config.update({key: (env.get(key) or "").strip() for key in DISCORD_KEYS})
app.config["DISCORD_REDIRECT_URI"] = (app.config["DISCORD_REDIRECT_URI"]
                                      or "http://localhost:5000/auth/discord/callback")
app.config.update(
    SECRET_KEY=load_secret_key(),
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=app.config["DISCORD_REDIRECT_URI"].startswith("https://"),
)
app.register_blueprint(auth.bp)


@app.before_request
def check_csrf():
    if request.method == "POST":
        expected, given = session.get("csrf", ""), request.form.get("csrf", "")
        if not expected or not secrets.compare_digest(expected.encode(), given.encode()):
            abort(400, "ฟอร์มหมดอายุ กรุณาโหลดหน้าใหม่แล้วลองอีกครั้ง")


@app.context_processor
def shared():
    return {"csrf_token": lambda: session.setdefault("csrf", secrets.token_urlsafe(32))}


@app.errorhandler(400)
def bad_request(error):
    return render_template("login.html", missing=auth.missing_config(), message=error.description), 400


@app.get("/")
def home():
    return redirect(url_for("auth.login"))


@app.get("/admin")
@auth.admin_required
def admin():
    return render_template("admin.html", user=g.admin)


if __name__ == "__main__":
    app.run(port=5000)
