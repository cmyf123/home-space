"""Static site with a streaming same-origin gateway to the private API."""
import base64
import hmac
import os
from pathlib import Path

from aiohttp import ClientError, ClientSession, ClientTimeout, DummyCookieJar, web
from yarl import URL

STATIC = Path(__file__).resolve().parent / "static"
SESSION = web.AppKey("session", ClientSession)
API = web.AppKey("api", str)
PASSWORD = web.AppKey("password", str)
FORWARD = {"content-length", "content-type", "range", "if-range", "if-modified-since",
           "if-none-match", "x-home-space"}
RETURN = {"content-disposition", "content-type", "content-length", "accept-ranges", "content-range", "etag",
          "last-modified", "cache-control", "set-cookie"}


@web.middleware
async def access(request, handler):
    password = request.app[PASSWORD]
    if password:
        token = base64.b64encode(("home:" + password).encode()).decode()
        if not hmac.compare_digest(request.headers.get("Authorization", "").encode(),
                                   ("Basic " + token).encode()):
            return web.Response(status=401, headers={"WWW-Authenticate": 'Basic realm="Home", charset="UTF-8"'})
    if request.headers.get("Sec-Fetch-Site") == "cross-site" and request.method not in ("HEAD", "GET"):
        raise web.HTTPForbidden()
    return await handler(request)


async def security_headers(request, response):
    # Revalidate the UI after deployments without changing media caching.
    if request.path == "/" or (request.path.startswith("/static/") and
                               request.path.endswith((".html", ".js", ".css"))):
        response.headers["Cache-Control"] = "private, no-cache"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'self'"
    )


async def gateway(request):
    if request.headers.get("Content-Encoding"):
        raise web.HTTPUnsupportedMediaType()
    headers = {k: v for k, v in request.headers.items() if k.lower() in FORWARD}
    # Forward only the admin session. Site Basic authentication stays here.
    headers["X-Home-Client"] = request.remote or "local"
    if request.secure:
        headers["X-Home-Secure"] = "1"
    cookies = {"home_admin": request.cookies["home_admin"]} if "home_admin" in request.cookies else {}
    url = URL(request.app[API] + request.raw_path, encoded=True)
    body = request.content if request.can_read_body else None
    try:
        async with request.app[SESSION].request(
            request.method, url, headers=headers, cookies=cookies, data=body, allow_redirects=False,
        ) as upstream:
            response = web.StreamResponse(status=upstream.status, headers={
                k: v for k, v in upstream.headers.items() if k.lower() in RETURN
            })
            await response.prepare(request)
            async for chunk in upstream.content.iter_chunked(256 * 1024):
                await response.write(chunk)
            return response
    except ClientError as exc:
        raise web.HTTPBadGateway(text="媒体服务暂不可用") from exc


async def index(request):
    return web.FileResponse(STATIC / "index.html")


async def admin(request):
    return web.FileResponse(STATIC / "admin.html", headers={"Cache-Control": "no-store"})


async def session(app):
    async with ClientSession(timeout=ClientTimeout(total=None, sock_connect=8),
                             cookie_jar=DummyCookieJar(), trust_env=False,
                             auto_decompress=False) as client:
        app[SESSION] = client
        yield


def create_app(api=None):
    app = web.Application(middlewares=[access])
    app[API] = api or "http://127.0.0.1:" + os.getenv("API_PORT", "8765")
    app[PASSWORD] = os.getenv("HOME_PASSWORD", "")
    app.cleanup_ctx.append(session)
    app.on_response_prepare.append(security_headers)
    app.router.add_route("*", "/api/{path:.*}", gateway)
    app.router.add_get("/", index)
    app.router.add_get("/admin", admin)
    app.router.add_get("/admin/", admin)
    app.router.add_static("/static/", STATIC)
    return app


if __name__ == "__main__":
    web.run_app(create_app(), host=os.getenv("HOME_HOST", "0.0.0.0"),
                port=int(os.getenv("HOME_PORT", "3000")))
