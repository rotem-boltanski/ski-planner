"""One shared password for the whole site, for when it is on the internet.

Set SKI_PASSWORD on the server to switch it on. Without it the site is open, which is fine on
your own computer. A server on the internet also sets SKI_ON_INTERNET=1, and then refuses to start
without a good password, so profiles can never be public by mistake.

After the right password the browser gets a signed cookie. The key is made from the password, so
a new password ends every login.
"""

import hashlib
import hmac
import os
import time
import urllib.parse
from collections import deque

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse

COOKIE = "ski_login"
KEEP_DAYS = 60
SHORTEST_PASSWORD = 12
WRONG_TRIES = 20  # for everybody together, in WRONG_WINDOW seconds
WRONG_WINDOW = 600
# What a phone needs before the login: the app's name and icons. No personal data.
OPEN_PATHS = {"/login", "/health", "/manifest.webmanifest", "/static/icon.svg", "/static/icon-180.png",
              "/static/icon-192.png", "/static/icon-512.png"}

PAGE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Log in · Ski Planner</title>
<link rel="icon" href="/static/icon.svg" type="image/svg+xml">
<link rel="apple-touch-icon" href="/static/icon-180.png">
<link rel="manifest" href="/manifest.webmanifest">
<style>
  body { margin: 0; min-height: 100vh; display: grid; place-items: center; background: #9bdcff; color: #0d2340; font: 18px/1.5 system-ui, sans-serif; }
  main { box-sizing: border-box; width: min(92vw, 380px); padding: 28px; border-radius: 20px; background: #f1f7fc; }
  img { display: block; width: 72px; height: 72px; border-radius: 16px; }
  h1 { margin: 14px 0 4px; font-size: 1.6rem; text-transform: uppercase; }
  label { display: block; margin: 16px 0 6px; font-weight: 700; }
  input, button { box-sizing: border-box; width: 100%; min-height: 48px; padding: 0 14px; border-radius: 12px; font: inherit; }
  input { border: 2px solid #0d2340; background: #fff; color: inherit; }
  button { margin-top: 14px; border: 0; background: #1f66f5; color: #fff; font-weight: 700; }
  :focus-visible { outline: 3px solid #0d2340; outline-offset: 2px; }
  .error { margin: 14px 0 0; padding: 10px 12px; border-radius: 12px; background: #fde8e8; color: #7d1a1f; }
</style>
</head>
<body>
<main>
  <img src="/static/icon-192.png" alt="">
  <h1>Ski Planner</h1>
  <p>This plan is for our group only.</p>
  <!--ERROR-->
  <form method="post" action="/login">
    <label for="password">Group password</label>
    <input id="password" name="password" type="password" autocomplete="current-password" required autofocus>
    <button>Log in</button>
  </form>
</main>
</body>
</html>
"""


def _page(error: str = "", status: int = 200) -> HTMLResponse:
    box = f'<p class="error" role="alert">{error}</p>' if error else ""
    return HTMLResponse(PAGE.replace("<!--ERROR-->", box), status, {"Cache-Control": "no-store"})


class Gate:
    """Checks passwords and login cookies."""

    def __init__(self, password: str):
        self.password = password.encode()
        # slow on purpose, so nobody can guess the password from a cookie
        self.key = hashlib.scrypt(self.password, salt=b"ski-planner login", n=2**14, r=8, p=1)
        self.wrong: deque[float] = deque()

    def _sign(self, until: str) -> str:
        return hmac.new(self.key, until.encode(), hashlib.sha256).hexdigest()

    def new_cookie(self) -> str:
        until = str(int(time.time()) + KEEP_DAYS * 86400)
        return f"{until}.{self._sign(until)}"

    def knows(self, cookie: str | None) -> bool:
        until, _, signature = (cookie or "").partition(".")
        if not (until.isascii() and until.isdigit()) or not hmac.compare_digest(signature.encode(), self._sign(until).encode()):
            return False
        return int(until) > time.time()

    def too_many(self) -> bool:
        while self.wrong and self.wrong[0] < time.time() - WRONG_WINDOW:
            self.wrong.popleft()
        return len(self.wrong) >= WRONG_TRIES

    def right(self, password: str) -> bool:
        if hmac.compare_digest(password.strip().encode(), self.password):
            return True
        self.wrong.append(time.time())
        return False


def protect(app: FastAPI, password: str | None = None, on_internet: bool | None = None) -> None:
    """Add the login to the app, if there is a password."""
    password = (os.environ.get("SKI_PASSWORD", "") if password is None else password).strip()
    on_internet = os.environ.get("SKI_ON_INTERNET") == "1" if on_internet is None else on_internet
    if on_internet and len(password) < SHORTEST_PASSWORD:
        raise RuntimeError(f"set SKI_PASSWORD to at least {SHORTEST_PASSWORD} characters before the site goes on the internet")

    @app.get("/health", include_in_schema=False)
    def health():
        return {"ok": True}

    if not password:
        return
    gate = Gate(password)

    @app.middleware("http")
    async def check_login(request: Request, call_next):
        if request.url.path in OPEN_PATHS or gate.knows(request.cookies.get(COOKIE)):
            response = await call_next(request)
        elif request.method == "GET" and "text/html" in request.headers.get("accept", ""):
            response = RedirectResponse("/login", 303)
        else:
            response = JSONResponse({"detail": "please log in"}, 401)
        response.headers["X-Robots-Tag"] = "noindex"
        response.headers["X-Frame-Options"] = "DENY"
        return response

    @app.get("/login", include_in_schema=False)
    def login_page(request: Request):
        return RedirectResponse("/", 303) if gate.knows(request.cookies.get(COOKIE)) else _page()

    @app.post("/login", include_in_schema=False)
    async def log_in(request: Request):
        if int(request.headers.get("content-length") or 10_000) > 2_000:
            return _page("This is not the right password.", 401)
        form = urllib.parse.parse_qs((await request.body()).decode("utf-8", "replace"))
        password = form.get("password", [""])[0]
        if gate.too_many():
            return _page("Too many wrong passwords. Try again in 10 minutes.", 429)
        if not gate.right(password):
            return _page("This is not the right password.", 401)
        response = RedirectResponse("/", 303)
        response.set_cookie(COOKIE, gate.new_cookie(), max_age=KEEP_DAYS * 86400, httponly=True, samesite="lax",
                            secure=request.url.scheme == "https")
        return response
