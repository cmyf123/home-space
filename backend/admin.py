"""Host-managed administrator credential and short-lived, revocable sessions."""
import asyncio
import getpass
import hashlib
import hmac
import os
import secrets
import sqlite3
import time
from collections import OrderedDict
from pathlib import Path

from aiohttp import web

DATA = Path(__file__).resolve().parents[1] / "data"
COOKIE = "home_admin"
LIFETIME = 8 * 3600
SCHEMA = """CREATE TABLE IF NOT EXISTS admin_password (
    id INTEGER PRIMARY KEY CHECK (id=1), salt BLOB NOT NULL, digest BLOB NOT NULL
)"""


def derive(password, salt):
    return hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 600_000)


def set_password(db, password):
    salt = secrets.token_bytes(16)
    with db:
        db.execute(SCHEMA)
        db.execute("INSERT OR REPLACE INTO admin_password VALUES (1,?,?)", (salt, derive(password, salt)))


class AdminAccess:
    def __init__(self, db):
        self.db = db
        db.execute(SCHEMA)
        self.password = os.getenv("HOME_ADMIN_PASSWORD", "")
        self.sessions = OrderedDict()
        self.failures = OrderedDict()
        self.lock = asyncio.Lock()

    def credential(self):
        if self.password:
            return "environment"
        row = self.db.execute("SELECT salt, digest FROM admin_password WHERE id=1").fetchone()
        return tuple(row) if row else None

    def authorized(self, request):
        token = request.cookies.get(COOKIE)
        session = self.sessions.get(token)
        if not session:
            return False
        expires, credential = session
        if expires <= time.monotonic() or credential != self.credential():
            self.sessions.pop(token, None)
            return False
        return True

    def remaining(self, request):
        session = self.sessions.get(request.cookies.get(COOKIE))
        return max(0, session[0] - time.monotonic()) if session else 0

    async def login(self, request, password):
        if not isinstance(password, str) or not 1 <= len(password) <= 512:
            return web.json_response({"error": "请输入管理员密码"}, status=400)
        client = request.headers.get("X-Home-Client", request.remote)
        async with self.lock:
            now = time.monotonic()
            attempts, until = self.failures.get(client, (0, 0))
            if now >= until:
                attempts, until = 0, now + 60
            if attempts >= 6:
                return web.json_response({"error": "尝试次数过多，请稍后重试"}, status=429)
            credential = self.credential()
            if not credential:
                return web.json_response({"error": "请先在服务器设置管理员密码"}, status=403)
            if self.password:
                valid = hmac.compare_digest(self.password.encode(), password.encode())
            else:
                salt, digest = credential
                actual = await asyncio.to_thread(derive, password, salt)
                valid = hmac.compare_digest(digest, actual)
            if not valid:
                self.failures[client] = (attempts + 1, until)
                if len(self.failures) > 512:
                    self.failures.popitem(last=False)
                return web.json_response({"error": "管理员密码不正确"}, status=401)

            self.failures.pop(client, None)
            self.sessions.pop(request.cookies.get(COOKIE), None)
            token = secrets.token_urlsafe(32)
            self.sessions[token] = (now + LIFETIME, credential)
            if len(self.sessions) > 32:
                self.sessions.popitem(last=False)
        response = web.json_response({"admin": True})
        response.set_cookie(COOKIE, token, max_age=LIFETIME, httponly=True, samesite="Strict",
                            path="/api", secure=request.headers.get("X-Home-Secure") == "1")
        return response

    def logout(self, request):
        self.sessions.pop(request.cookies.get(COOKIE), None)
        response = web.json_response({"admin": False})
        response.del_cookie(COOKIE, path="/api")
        return response


def configure():
    if os.getenv("HOME_ADMIN_PASSWORD"):
        raise SystemExit("当前使用 HOME_ADMIN_PASSWORD，请修改该环境变量并重启服务。")
    root = Path(os.getenv("HOME_DATA", DATA))
    password = getpass.getpass("设置管理员密码（10 至 512 个字符）: ")
    if not password.strip() or not 10 <= len(password) <= 512:
        raise SystemExit("密码长度不符合要求。")
    if password == os.getenv("HOME_PASSWORD"):
        raise SystemExit("管理员密码不能与家庭访问密码相同。")
    if password != getpass.getpass("再次输入管理员密码: "):
        raise SystemExit("两次输入不一致。")
    root.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(root / "library.db")
    try:
        set_password(db, password)
    finally:
        db.close()
    print("管理员密码已设置，请在网站 /admin 登录。")


if __name__ == "__main__":
    configure()
