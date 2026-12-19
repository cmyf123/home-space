import io
import os
import secrets
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from base64 import b64encode
from aiohttp import CookieJar
from aiohttp.test_utils import TestClient, TestServer
from PIL import Image

from backend.library import EXAMPLES
from backend.admin import set_password
from backend.server import LIB
from backend.server import create_app as api
from frontend.server import create_app as website

WRITE = {"X-Home-Space": "1"}


class SiteTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.password = secrets.token_urlsafe(20)
        await self.start()

    async def start(self, password=""):
        with patch.dict(os.environ, HOME_ADMIN_PASSWORD=self.password):
            self.backend = TestServer(api(self.root))
        await self.backend.start_server()
        self.addAsyncCleanup(self.backend.close)
        with patch.dict(os.environ, HOME_PASSWORD=password):
            self.site = TestClient(TestServer(website(str(self.backend.make_url("")).rstrip("/"))),
                                   cookie_jar=CookieJar(unsafe=True))  # accept cookies for the test IP
        await self.site.start_server()
        self.addAsyncCleanup(self.site.close)

    async def login(self):
        response = await self.site.post("/api/admin/login", json={"password": self.password}, headers=WRITE)
        self.assertEqual(response.status, 200)
        self.assertIn("HttpOnly", response.headers["Set-Cookie"])
        self.assertIn("SameSite=Strict", response.headers["Set-Cookie"])
        self.assertEqual((await self.site.get("/api/admin/overview")).status, 200)

    async def test_admin_permissions_and_logout(self):
        self.assertEqual((await self.site.get("/admin")).status, 200)
        self.assertEqual((await self.site.get("/api/admin/overview")).status, 403)
        self.assertEqual((await self.site.post("/api/admin/login", json={"password": "wrong"},
                                               headers=WRITE)).status, 401)
        path = "/api/media/dog"
        self.assertEqual((await self.site.patch(path, json={"title": "new"}, headers=WRITE)).status, 403)
        self.assertEqual((await self.site.patch(path, json={"favorite": True}, headers=WRITE)).status, 200)
        self.assertEqual((await self.site.delete(path, headers=WRITE)).status, 403)
        self.assertEqual((await self.site.patch("/api/settings", json={"showSamples": False},
                                                headers=WRITE)).status, 403)
        await self.login()
        self.assertTrue((await self.catalog())["admin"])
        changes = {"allowUploads": False, "showSamples": False}
        response = await self.site.patch("/api/settings", json=changes, headers=WRITE)
        self.assertEqual(await response.json(), changes)
        self.assertEqual((await self.upload("family.jpg", (EXAMPLES/"family.jpg").read_bytes())).status, 201)
        self.assertEqual((await self.site.post("/api/admin/logout", headers=WRITE)).status, 200)
        self.assertEqual((await self.site.get("/api/admin/overview")).status, 403)
        self.assertEqual((await self.upload("dog.jpg", (EXAMPLES / "dog.jpg").read_bytes())).status, 403)
        self.assertFalse((await self.catalog())["admin"])

    async def test_local_setup_and_password_reset(self):
        self.password = ""
        await self.start()
        state = await (await self.site.get("/api/admin/session")).json()
        self.assertEqual(state, {"configured": False, "admin": False})
        self.assertEqual((await self.site.post("/api/admin/login", json={"password": "admin"},
                                               headers=WRITE)).status, 403)
        self.password = secrets.token_urlsafe(20)
        db = self.backend.app[LIB].db
        set_password(db, self.password)
        await self.login()
        set_password(db, secrets.token_urlsafe(20))
        self.assertEqual((await self.site.get("/api/admin/overview")).status, 403)

    async def upload(self, name, data):
        return await self.site.post("/api/media", params={"name": name}, headers=WRITE, data=data)

    async def catalog(self):
        response = await self.site.get("/api/media")
        self.assertEqual(response.status, 200)
        return await response.json()

    async def test_photo_shared_edits_restart_and_delete(self):
        await self.login()
        data = (EXAMPLES / "dog.jpg").read_bytes()
        result = await self.upload("../全家 福.JPG", data)
        self.assertEqual(result.status, 201)
        row = await result.json()
        self.assertEqual(row["title"], "全家 福")
        path = "/api/media/" + row["id"]
        self.assertEqual(await (await self.site.get(path + "/file")).read(), data)
        cover = await (await self.site.get(path + "/cover")).read()
        with Image.open(io.BytesIO(cover)) as img:
            img.verify()
        await self.site.patch(path, json={"title": "新名称", "favorite": True}, headers=WRITE)
        await self.site.patch("/api/settings", json={"showSamples": False}, headers=WRITE)
        await self.site.close()
        await self.backend.close()
        await self.start()
        await self.login()
        items = (await self.catalog())["items"]
        self.assertEqual(len(items), 1)
        self.assertTrue(items[0]["favorite"])
        self.assertEqual(items[0]["title"], "新名称")
        self.assertEqual((await self.site.delete(path, headers=WRITE)).status, 204)
        self.assertEqual((await self.site.get(path + "/file")).status, 404)
        self.assertEqual(list(self.root.glob("*.jpg")), [])

    async def test_movie_seek(self):
        data = (EXAMPLES / "sea.mp4").read_bytes()
        response = await self.upload("片段.mp4", data)
        self.assertEqual(response.status, 201)
        row = await response.json()
        self.assertAlmostEqual(row["duration"], 16)
        path = "/api/media/" + row["id"]
        self.assertEqual((await self.site.get(path + "/cover")).content_type, "image/jpeg")
        resource = path + "/file"
        head = await self.site.head(resource)
        self.assertEqual(head.content_length, len(data))
        for span, start, end in [("0-9", 0, 10), ("500-", 500, len(data)), ("-512", len(data)-512, len(data))]:
            r = await self.site.get(resource, headers={"Range": "bytes=" + span})
            self.assertEqual(r.status, 206)
            self.assertEqual(r.content_type, "video/mp4")
            self.assertEqual(r.headers["Content-Range"], f"bytes {start}-{end-1}/{len(data)}")
            self.assertEqual(await r.read(), data[start:end])
        r = await self.site.get(resource, headers={"Range": "bytes=999999999-"})
        self.assertEqual(r.status, 416)

    async def test_episode_metadata_and_conflicts(self):
        await self.login()
        data = (EXAMPLES / "sea.mp4").read_bytes()
        params = {"name": "夏天.mp4", "series": "我们的假期", "season": 2, "episode": 10}

        async def upload(**changes):
            return await self.site.post("/api/media", params={**params, **changes},
                                        headers=WRITE, data=data)

        for invalid in ({"series": " "}, {"season": 0}, {"episode": "1.5"}, {"episode": 10000}):
            self.assertEqual((await upload(**invalid)).status, 400)
        self.assertEqual((await upload(name="photo.png")).status, 415)
        result = await upload()
        self.assertEqual(result.status, 201)
        episode = await result.json()
        self.assertEqual(episode["series"], params["series"])
        self.assertEqual(episode["season"], 2)
        self.assertEqual(episode["episode"], 10)
        self.assertEqual((await upload(name="duplicate.mp4")).status, 409)
        self.assertEqual((await upload(season=1)).status, 201)
        self.assertEqual((await upload(episode=11)).status, 201)
        self.assertEqual(len(list(self.root.glob("*.mp4"))), 3)
        path = "/api/media/" + episode["id"]
        await self.site.patch(path, json={"title": "重逢"}, headers=WRITE)
        await self.site.close()
        await self.backend.close()
        await self.start()
        await self.login()
        row = next(i for i in (await self.catalog())["items"] if i["id"] == episode["id"])
        self.assertEqual(row, {**episode, "title": "重逢", "filename": "夏天.mp4"})
        self.assertEqual(await (await self.site.get(path + "/file")).read(), data)
        self.assertEqual((await self.site.delete(path, headers=WRITE)).status, 204)
        self.assertEqual((await upload()).status, 201)

    async def test_reject_bad_uploads(self):
        before = await self.catalog()
        for name in ("bad.mp4", "text.jpg", "hello.html", "bad.svg"):
            self.assertEqual((await self.upload(name, b"not media")).status, 415)
        self.assertEqual((await self.upload("empty.jpg", b"")).status, 400)
        self.assertEqual(await self.catalog(), before)
        self.assertEqual([p.name for p in self.root.iterdir()], ["library.db"])

    async def test_access(self):
        self.assertEqual((await self.site.delete("/api/media/cake")).status, 403)
        self.assertEqual((await self.site.delete("/api/media/cake", headers={
            **WRITE, "Sec-Fetch-Site": "cross-site"
        })).status, 403)
        await self.start("test-password")
        auth = {"Authorization": "Basic " + b64encode(b"home:test-password").decode()}
        for url in ("/", "/static/app.js", "/api/media", "/api/media/dog/file"):
            self.assertEqual((await self.site.get(url)).status, 401)
            self.assertEqual((await self.site.get(url, headers=auth)).status, 200)
