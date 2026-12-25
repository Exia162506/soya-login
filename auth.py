import secrets
import time
from functools import wraps
from urllib.parse import urlencode, urlsplit

import requests
from flask import (Blueprint, abort, current_app, g, redirect, render_template, request,
                   session, url_for)

bp = Blueprint("auth", __name__)

AUTHORIZE_URL = "https://discord.com/oauth2/authorize"
API = "https://discord.com/api/v10"
SESSION_SECONDS = 8 * 60 * 60

AFTER_LOGIN = "admin"
AFTER_LOGOUT = "auth.login"


class DiscordError(Exception):
    pass


def missing_config():
    keys = ("DISCORD_CLIENT_ID", "DISCORD_CLIENT_SECRET", "DISCORD_GUILD_ID",
            "DISCORD_ADMIN_ROLE_ID")
    return [key for key in keys if not current_app.config[key]]


def current_admin():
    user = session.get("user")
    role = current_app.config["DISCORD_ADMIN_ROLE_ID"]
    if not user or not role or user.get("role") != role:
        return None
    return user if time.time() - user.get("at", 0) < SESSION_SECONDS else None


def admin_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        g.admin = current_admin()
        if g.admin is None:
            return redirect(url_for("auth.login"))
        return view(*args, **kwargs)
    return wrapped


def fetch_user(code):
    cfg = current_app.config
    try:
        token = requests.post(f"{API}/oauth2/token", timeout=10, data={
            "grant_type": "authorization_code", "code": code,
            "redirect_uri": cfg["DISCORD_REDIRECT_URI"],
        }, auth=(cfg["DISCORD_CLIENT_ID"], cfg["DISCORD_CLIENT_SECRET"]))
        token.raise_for_status()
        headers = {"Authorization": f"Bearer {token.json()['access_token']}"}
        reply = requests.get(f"{API}/users/@me", timeout=10, headers=headers)
        reply.raise_for_status()
        data = reply.json()
        member = requests.get(f"{API}/users/@me/guilds/{cfg['DISCORD_GUILD_ID']}/member",
                              timeout=10, headers=headers)
        if member.status_code == 404:
            roles = []
        else:
            member.raise_for_status()
            roles = member.json()["roles"]
        return {"id": data["id"], "name": data.get("global_name") or data["username"],
                "roles": roles}
    except (requests.RequestException, KeyError, ValueError) as error:
        current_app.logger.warning("Discord login failed: %s", error)
        raise DiscordError from error


@bp.get("/login")
def login():
    if current_admin():
        return redirect(url_for(AFTER_LOGIN))
    return render_template("login.html", missing=missing_config())


@bp.get("/auth/discord")
def start():
    if missing_config():
        return redirect(url_for("auth.login"))
    callback = current_app.config["DISCORD_REDIRECT_URI"]
    target = urlsplit(callback)
    if request.host != target.netloc:
        return redirect(f"{target.scheme}://{target.netloc}{url_for('auth.start')}")
    session["oauth_state"] = secrets.token_urlsafe(32)
    return redirect(AUTHORIZE_URL + "?" + urlencode({
        "response_type": "code", "client_id": current_app.config["DISCORD_CLIENT_ID"],
        "scope": "identify guilds.members.read", "redirect_uri": callback,
        "state": session["oauth_state"],
    }))


@bp.get("/auth/discord/callback")
def callback():
    expected = session.pop("oauth_state", None)
    if request.args.get("error"):
        abort(400, "ยกเลิกการเข้าสู่ระบบแล้ว")
    code, state = request.args.get("code"), request.args.get("state", "")
    if not code or not expected or not secrets.compare_digest(expected.encode(), state.encode()):
        abort(400, "ลิงก์เข้าสู่ระบบหมดอายุ กรุณาลองใหม่")
    try:
        user = fetch_user(code)
    except DiscordError:
        return render_template("login.html", missing=[], failed=True), 502
    role = current_app.config["DISCORD_ADMIN_ROLE_ID"]
    if not role or role not in user["roles"]:
        return render_template("login.html", missing=[], refused=user), 403
    session.clear()
    session["user"] = {"id": user["id"], "name": user["name"], "role": role, "at": time.time()}
    return redirect(url_for(AFTER_LOGIN))


@bp.post("/logout")
def logout():
    session.clear()
    return redirect(url_for(AFTER_LOGOUT))
