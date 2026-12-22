import asyncio
import errno
import io
import os
import secrets
import sqlite3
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
from backend.media import photo_cover
from backend.server import LIB
from backend.server import create_app as api
from frontend.server import create_app as website

WRITE = {"X-Home-Space": "1"}


class SiteTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name) / "data"
        self.backup = Path(folder.name) / "另一块硬盘" / "备份 文件"
        self.password = secrets.token_urlsafe(20)
        await self.start()

    async def start(self, password=""):
        with patch.dict(os.environ, HOME_ADMIN_PASSWORD=self.password, HOME_BACKUP=str(self.backup)):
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
        self.assertEqual((await self.site.delete(path, headers=WRITE)).status, 204)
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

    async def upload(self, name, data, **params):
        return await self.site.post("/api/media", params={"name": name, **params}, headers=WRITE, data=data)

    async def catalog(self):
        response = await self.site.get("/api/media")
        self.assertEqual(response.status, 200)
        return await response.json()

    async def create_album(self, name):
        return await self.site.post("/api/albums", json={"name": name}, headers=WRITE)

    async def test_two_copies_for_photos_movies_and_episodes(self):
        album = await (await self.create_album("夏天")).json()
        for filename, params in (("dog.jpg", {"album_id": album["id"]}),
                                 ("sea.mp4", {}),
                                 ("cake.mp4", {"series": "假日", "season": 1, "episode": 1})):
            original = (EXAMPLES / filename).read_bytes()
            result = await self.upload(filename, original, **params)
            self.assertEqual(result.status, 201)
            item = await result.json()
            key = item["id"]
            folder = Path("images", "夏天-" + album["id"][:8]) if "album_id" in params else Path("tv" if params else "movies")
            for suffix in (item["ext"], ".cover.jpg"):
                primary = self.root / folder / (key + suffix)
                copy = self.backup / folder / (key + suffix)
                self.assertFalse(primary.samefile(copy))
                self.assertEqual(copy.read_bytes(), primary.read_bytes())
                if suffix == item["ext"]:
                    self.assertEqual(copy.read_bytes(), original)
        self.assertEqual(len([p for p in self.backup.rglob("*") if p.is_file()]), 6)
        self.assertNotIn("backupDisk", await self.catalog())
        await self.login()
        overview = await (await self.site.get("/api/admin/overview")).json()
        self.assertTrue(overview["disk"]["writable"])
        self.assertTrue(overview["backupDisk"]["writable"])
        self.assertGreater(overview["backupDisk"]["total"], 0)
        self.assertEqual((await self.site.delete("/api/media/" + key, headers=WRITE)).status, 204)
        self.assertFalse((self.root / "tv" / (key + ".mp4")).exists())
        self.assertEqual((self.backup / "tv" / (key + ".mp4")).read_bytes(), original)

    async def test_member_deletes_admin_uploads_but_keeps_backups(self):
        await self.login()
        uploads = [await self.upload("dog.jpg", (EXAMPLES / "dog.jpg").read_bytes()),
                   await self.upload("sea.mp4", (EXAMPLES / "sea.mp4").read_bytes()),
                   await self.upload("cake.mp4", (EXAMPLES / "cake.mp4").read_bytes(),
                                     series="假日", season=1, episode=1),
                   await self.site.post("/api/files", headers=WRITE, params={"name": "家书.txt"}, data=b"hello")]
        await self.site.post("/api/admin/logout", headers=WRITE)
        self.assertFalse((await self.catalog())["admin"])
        for response in uploads:
            self.assertEqual(response.status, 201)
            key = (await response.json())["id"]
            path = "/api/media/" + key
            files = {p.relative_to(self.root): p.read_bytes() for p in self.root.rglob(key + ".*")}
            self.assertTrue(files)
            self.assertEqual((await self.site.delete(path + "?deleteBackup=true", headers=WRITE)).status, 403)
            self.assertEqual((await self.site.delete(path, headers=WRITE)).status, 204)
            self.assertEqual((await self.site.get(path + "/file")).status, 404)
            for relative, content in files.items():
                self.assertFalse((self.root / relative).exists())
                self.assertEqual((self.backup / relative).read_bytes(), content)

    async def test_delete_both_copies_requires_admin_and_explicit_choice(self):
        album = await (await self.create_album("海边")).json()
        data = (EXAMPLES / "dog.jpg").read_bytes()
        row = await (await self.upload("dog.jpg", data, album_id=album["id"])).json()
        url = "/api/media/" + row["id"]
        both = url + "?deleteBackup=true"
        self.assertEqual((await self.site.delete(both, headers=WRITE)).status, 403)
        await self.login()
        self.assertEqual((await self.site.delete(url + "?deleteBackup=1", headers=WRITE)).status, 400)
        self.assertEqual(await (await self.site.get(url + "/file")).read(), data)
        self.assertEqual((await self.site.delete(both, headers=WRITE)).status, 204)
        for root in (self.root, self.backup):
            self.assertFalse(any(p.is_file() and row["id"] in p.name for p in root.rglob("*")))
        self.assertEqual((await self.site.get(url + "/file")).status, 404)
        self.assertEqual((await self.catalog())["albums"], [album])

    async def test_delete_restores_primary_when_backup_rename_fails(self):
        await self.login()
        data = (EXAMPLES / "dog.jpg").read_bytes()
        row = await (await self.upload("dog.jpg", data)).json()
        url = "/api/media/" + row["id"]
        rename = Path.rename

        def fail_backup(path, target):
            if self.backup in path.parents:
                raise PermissionError("backup")
            return rename(path, target)

        with patch.object(Path, "rename", fail_backup):
            self.assertEqual((await self.site.delete(url + "?deleteBackup=true", headers=WRITE)).status, 503)
        self.assertEqual(await (await self.site.get(url + "/file")).read(), data)
        for root in (self.root, self.backup):
            self.assertEqual(len(list(root.rglob("*.jpg"))), 2)

    async def test_unavailable_backup_does_not_publish_upload(self):
        await self.login()
        before = await self.catalog()
        data = (EXAMPLES / "lake.jpg").read_bytes()
        offline = self.backup.with_name("offline")
        self.backup.rename(offline)
        result = await self.upload("lake.jpg", data)
        self.assertEqual(result.status, 503)
        self.assertFalse(self.backup.exists())
        self.backup.mkdir()
        self.assertEqual((await self.upload("lake.jpg", data)).status, 503)
        overview = await (await self.site.get("/api/admin/overview")).json()
        self.assertFalse(overview["backupDisk"]["writable"])
        self.assertEqual(await self.catalog(), before)
        self.assertFalse(any(self.root.rglob("*.jpg")))
        self.assertFalse([p for p in self.backup.rglob("*") if p.is_file()])
        self.backup.rmdir()
        offline.rename(self.backup)
        self.assertEqual((await self.upload("lake.jpg", data)).status, 201)

    async def test_storage_failures_clean_up_both_directories(self):
        before = await self.catalog()
        data = (EXAMPLES / "dog.jpg").read_bytes()
        for target, failure, status in (
            ("backend.storage.sync", OSError(errno.ENOSPC, "full"), 507),
            ("backend.storage.shutil.copyfileobj", PermissionError("read-only"), 503),
            ("backend.library.Library.insert", sqlite3.OperationalError("busy"), 503),
        ):
            with self.subTest(target=target), patch(target, side_effect=failure):
                response = await self.upload("dog.jpg", data)
                self.assertEqual(response.status, status)
                self.assertEqual(await self.catalog(), before)
                self.assertEqual([p.name for p in self.root.rglob("*") if p.is_file()], ["library.db"])
                self.assertFalse([p for p in self.backup.rglob("*") if p.is_file()])

    async def test_storage_directories_must_be_distinct(self):
        alias = self.root.with_name("alias")
        alias.symlink_to(self.root, target_is_directory=True)
        for backup in (self.root, alias, self.root / "subdir", self.root.parent):
            with self.assertRaisesRegex(ValueError, "HOME_BACKUP"):
                api(self.root, backup)

    async def test_legacy_files_migration_and_album_rename(self):
        from backend.organize import organize
        from backend.server import STORAGE

        album = await (await self.create_album("春游")).json()
        content = (EXAMPLES / "lake.jpg").read_bytes()
        photo = await (await self.upload("lake.jpg", content, album_id=album["id"])).json()
        path = "/api/media/" + photo["id"]
        folder = Path("images", "春游-" + album["id"][:8])
        names = [photo["id"] + suffix for suffix in (".jpg", ".cover.jpg")]
        for root in (self.root, self.backup):
            for name in names:
                (root / folder / name).rename(root / name)
        self.assertEqual(await (await self.site.get(path + "/file")).read(), content)
        self.assertEqual((await self.site.get(path + "/cover")).status, 200)
        app = self.backend.app
        self.assertEqual(organize(app[LIB], app[STORAGE]), 4)
        self.assertEqual(organize(app[LIB], app[STORAGE]), 0)
        await self.login()
        url = "/api/albums/" + album["id"]
        renamed = await self.site.patch(url, json={"name": "../新/相册"}, headers=WRITE)
        self.assertEqual(renamed.status, 200)
        new = Path("images", "_新_相册-" + album["id"][:8])
        for root in (self.root, self.backup):
            self.assertFalse((root / folder).exists())
            self.assertEqual((root / new / names[0]).read_bytes(), content)
        self.assertEqual((await self.site.delete(url, headers=WRITE)).status, 204)
        for root in (self.root, self.backup):
            self.assertFalse((root / new).exists())
            for name in names:
                self.assertTrue((root / "images" / name).is_file())
        self.assertEqual(await (await self.site.get(path + "/file")).read(), content)

    async def test_move_conflict_keeps_both_copies_and_album(self):
        await self.login()
        album = await (await self.create_album("周末")).json()
        data = (EXAMPLES / "family.jpg").read_bytes()
        photo = await (await self.upload("family.jpg", data)).json()
        target = Path("images", "周末-" + album["id"][:8])
        (self.backup / target).mkdir()
        conflict = self.backup / target / (photo["id"] + ".cover.jpg")
        conflict.write_bytes(b"keep")
        url = "/api/media/" + photo["id"]
        result = await self.site.patch(url, json={"album_id": album["id"]}, headers=WRITE)
        self.assertEqual(result.status, 503)
        self.assertEqual(conflict.read_bytes(), b"keep")
        self.assertIsNone(self.backend.app[LIB].get(photo["id"])["album_id"])
        for root in (self.root, self.backup):
            self.assertEqual((root / "images" / (photo["id"] + ".jpg")).read_bytes(), data)

    async def test_linked_subfolder_is_rejected(self):
        outside = self.root.parent / "outside"
        outside.mkdir()
        (self.backup / "images").symlink_to(outside, target_is_directory=True)
        result = await self.upload("dog.jpg", (EXAMPLES / "dog.jpg").read_bytes())
        self.assertEqual(result.status, 503)
        self.assertFalse(list(outside.iterdir()))
        self.assertFalse(list(self.root.rglob("*.jpg")))

    async def test_read_documents(self):
        from zipfile import ZipFile

        async def read(name, data):
            upload = await self.site.post("/api/files", headers=WRITE, params={"name": name}, data=data)
            self.assertEqual(upload.status, 201)
            path = "/api/media/" + (await upload.json())["id"] + "/read"
            return await self.site.get(path)

        def zipped(name, xml):
            data = io.BytesIO()
            with ZipFile(data, "w") as archive:
                archive.writestr(name, xml)
            return data.getvalue()

        for name, content, expected in [
            ("家庭.txt", "读书".encode("gb18030"), "读书"),
            ("目录.MD", b"<script>test</script>", "<script>test</script>"),
            ("信.docx", zipped("word/document.xml", '<w:document xmlns:w="abc"><w:p><w:r><w:t>家书</w:t>'
                              '</w:r></w:p></w:document>'), "家书"),
            ("账本.xlsx", zipped("xl/worksheets/sheet1.xml",
                               '<sheet><row><c><v>101</v></c><c><v>102</v></c></row></sheet>'), "101\t102"),
            ("相聚.pptx", zipped("ppt/slides/slide1.xml", '<doc><p><t>团圆</t></p></doc>'), "团圆"),
            ("活动.odt", zipped("content.xml", '<doc><p>出游</p></doc>'), "出游"),
        ]:
            response = await read(name, content)
            self.assertEqual(response.status, 200, name)
            self.assertIn(expected, (await response.json())["text"])
            self.assertIn("no-store", response.headers["Cache-Control"])
        self.assertEqual((await read("not.html", b"<b>hi</b>")).status, 415)
        self.assertEqual((await read("bad.pdf", b"bad")).status, 422)
        self.assertEqual((await read("bad.docx", zipped("word/document.xml",
                         '<!DOCTYPE x [<!ENTITY x "bad">]><doc><p><t>&x;</t></p></doc>'))).status, 422)
        self.assertEqual((await self.site.get("/api/media/dog/read")).status, 415)

    async def test_generic_upload_and_download(self):
        from urllib.parse import unquote
        created = await self.site.post("/api/file-folders", json={"name": "资料"}, headers=WRITE)
        self.assertEqual(created.status, 201)
        folder = await created.json()
        self.assertEqual((await self.catalog())["fileFolders"], [folder])
        for name, payload in (("网页.html", b"<script>alert(1)</script>"), ("LICENSE", b"hello"),
                              ("empty", b""), ("test.tar.gz", b"not gzip"), ("photo.jpg", b"arbitrary"),
                              ("data.xyz", bytes(range(256)) * 3500)):
            result = await self.site.post("/api/files", headers=WRITE, data=payload,
                                          params={"name": name, "file_folder_id": folder["id"]})
            self.assertEqual(result.status, 201, name)
            row = await result.json()
            self.assertTrue(row["is_file"])
            self.assertEqual(row["title"], name)
            self.assertEqual(row["file_folder_id"], folder["id"])
            path = "/api/media/" + row["id"]
            self.assertEqual((await self.site.get(path + "/cover")).status, 404)
            download = await self.site.get(path + "/file")
            self.assertEqual(await download.read(), payload)
            self.assertEqual(download.content_type, "application/octet-stream")
            self.assertEqual(download.headers["X-Content-Type-Options"], "nosniff")
            self.assertEqual(unquote(download.headers["Content-Disposition"]), "attachment; filename*=UTF-8''" + name)
            for root in (self.root, self.backup):
                target = root / "files" / ("资料-" + folder["id"][:8]) / (row["id"] + ".bin")
                self.assertEqual(target.read_bytes(), payload)
        await self.site.close()
        await self.backend.close()
        await self.start()
        url = "/api/file-folders/" + folder["id"]
        self.assertEqual((await self.site.delete(url, headers=WRITE)).status, 403)
        self.assertEqual((await self.site.patch(path, json={"file_folder_id": None}, headers=WRITE)).status, 403)
        await self.login()
        self.assertEqual((await self.site.patch(url, json={"name": "新目录"}, headers=WRITE)).status, 200)
        self.assertEqual(await (await self.site.get(path + "/file")).read(), payload)
        self.assertEqual((await self.site.delete(url, headers=WRITE)).status, 204)
        self.assertEqual(await (await self.site.get(path + "/file")).read(), payload)
        for root in (self.root, self.backup):
            self.assertEqual(len(list((root / "files").glob("*.bin"))), 6)
        self.assertEqual((await self.site.delete(path + "?deleteBackup=true", headers=WRITE)).status, 204)
        for root in (self.root, self.backup):
            self.assertFalse((root / "files" / (row["id"] + ".bin")).exists())

    async def test_file_permissions_and_invalid_folders(self):
        async def upload(**params):
            return await self.site.post("/api/files", headers=WRITE, data=b"sample",
                                        params={"name": "../../document.pdf", **params})

        self.assertEqual((await upload(file_folder_id="missing")).status, 400)
        self.assertEqual((await upload(album_id="abc")).status, 400)
        response = await upload()
        self.assertEqual((await response.json())["title"], "document.pdf")
        await self.login()
        await self.site.patch("/api/settings", json={"allowUploads": False}, headers=WRITE)
        await self.site.post("/api/admin/logout", headers=WRITE)
        self.assertEqual((await upload()).status, 403)
        self.assertEqual((await self.site.post("/api/file-folders", headers=WRITE, json={"name": "禁止"})).status, 403)

    async def test_favorite_folders(self):
        url = "/api/favorite-folders"

        async def create(name):
            return await self.site.post(url, json={"name": name}, headers=WRITE)

        for bad in (" ", "全部收藏", "未分类", "a" * 61, 0):
            self.assertEqual((await create(bad)).status, 400)
        folder = await (await create(" 周末 ")).json()
        self.assertEqual((await create("周末")).status, 409)
        self.assertEqual((await self.catalog())["favoriteFolders"], [folder])
        path = url + "/" + folder["id"]
        self.assertEqual((await self.site.delete(path, headers=WRITE)).status, 403)
        self.assertEqual((await self.site.patch(path, json={"name": "改名"}, headers=WRITE)).status, 403)
        album = await (await self.create_album("周末")).json()
        data = (EXAMPLES / "dog.jpg").read_bytes()
        photo = await (await self.upload("lake.jpg", data, album_id=album["id"])).json()
        original_paths = self.backend.app[LIB].paths(photo)
        endpoint = "/api/media/" + photo["id"]
        for bad in ({"folder_id": []}, {"folder_id": album["id"]}, {"folder_id": folder["id"], "favorite": False}):
            self.assertEqual((await self.site.patch(endpoint, json=bad, headers=WRITE)).status, 400)
        for file in (endpoint, "/api/media/sea"):
            result = await self.site.patch(file, json={"folder_id": folder["id"]}, headers=WRITE)
            self.assertTrue((await result.json())["favorite"])
        await self.site.close()
        await self.backend.close()
        await self.start()
        self.assertEqual(sum(i["folder_id"] == folder["id"] for i in (await self.catalog())["items"]), 2)
        cleared = await self.site.patch("/api/media/sea", json={"favorite": False}, headers=WRITE)
        self.assertIsNone((await cleared.json())["folder_id"])
        await self.login()
        self.assertEqual((await self.site.patch(path, json={"name": "改名"}, headers=WRITE)).status, 200)
        self.assertEqual((await self.site.delete(path, headers=WRITE)).status, 204)
        saved = self.backend.app[LIB].get(photo["id"])
        self.assertTrue(saved["favorite"])
        self.assertIsNone(saved["folder_id"])
        self.assertEqual(saved["album_id"], album["id"])
        self.assertEqual(self.backend.app[LIB].paths(saved), original_paths)
        self.assertEqual(original_paths[0].read_bytes(), data)

    async def test_albums_upload_restart_and_organize(self):
        first = await self.create_album("  夏天的旅行  ")
        self.assertEqual(first.status, 201)
        album = await first.json()
        self.assertEqual(album["name"], "夏天的旅行")
        other = await (await self.create_album("周末")).json()
        data = (EXAMPLES / "lake.jpg").read_bytes()
        photo = await (await self.upload("湖边.jpg", data, album_id=album["id"])).json()
        self.assertEqual(photo["album_id"], album["id"])
        plain = await (await self.upload("照片.jpg", data)).json()
        self.assertIsNone(plain["album_id"])
        path = "/api/media/" + photo["id"]
        await self.site.patch(path, json={"favorite": True}, headers=WRITE)
        await self.site.close()
        await self.backend.close()
        await self.start()
        catalog = await self.catalog()
        self.assertEqual(catalog["albums"], [other, album])
        self.assertEqual([i["id"] for i in catalog["items"] if i["album_id"] == album["id"]], [photo["id"]])
        self.assertEqual((await self.site.patch(path, json={"album_id": None}, headers=WRITE)).status, 403)
        url = "/api/albums/" + other["id"]
        self.assertEqual((await self.site.patch(url, json={"name": "改名"}, headers=WRITE)).status, 403)
        self.assertEqual((await self.site.delete(url, headers=WRITE)).status, 403)
        await self.login()
        renamed = await self.site.patch(url, json={"name": "周末的湖边"}, headers=WRITE)
        self.assertEqual((await renamed.json())["name"], "周末的湖边")
        for bad in ("missing", 3, [], {}):
            self.assertEqual((await self.site.patch(path, json={"album_id": bad}, headers=WRITE)).status, 400)
        moved = await self.site.patch(path, json={"album_id": other["id"]}, headers=WRITE)
        self.assertEqual((await moved.json())["album_id"], other["id"])
        self.assertEqual((await self.site.delete(url, headers=WRITE)).status, 204)
        remaining = await self.catalog()
        self.assertEqual(remaining["albums"], [album])
        self.assertTrue(all(i["album_id"] is None for i in remaining["items"]))
        self.assertEqual(await (await self.site.get(path + "/file")).read(), data)

    async def test_album_validation_and_upload_permissions(self):
        for bad in (None, 123, " ", "全部照片", "未分类", "a\nb", "长" * 61):
            self.assertEqual((await self.create_album(bad)).status, 400)
        album = await (await self.create_album("旅行 Trip")).json()
        self.assertEqual((await self.create_album(" 旅行 trip ")).status, 409)
        self.assertEqual((await self.upload("a.jpg", b"data", album_id="missing")).status, 400)
        self.assertEqual((await self.upload("a.mp4", b"data", album_id=album["id"])).status, 415)
        self.assertEqual([p.name for p in self.root.rglob("*") if p.is_file()], ["library.db"])
        await self.login()
        await self.site.patch("/api/settings", json={"allowUploads": False}, headers=WRITE)
        self.assertEqual((await self.create_album("家人")).status, 201)
        await self.site.post("/api/admin/logout", headers=WRITE)
        self.assertEqual((await self.create_album("新相册")).status, 403)
        self.assertEqual((await self.upload("a.jpg", b"data", album_id=album["id"])).status, 403)

    async def test_album_upgrade_keeps_old_photos(self):
        await self.site.close()
        await self.backend.close()
        with sqlite3.connect(self.root / "library.db") as db:
            db.execute("ALTER TABLE media DROP COLUMN album_id")
            db.execute("DROP TABLE albums")
            db.execute("""INSERT INTO media(id,title,ext,created,size) VALUES ('old','老照片','.jpg','2026-01-02',3)""")
        db.close()
        await self.start()
        catalog = await self.catalog()
        self.assertEqual(catalog["albums"], [])
        old = next(item for item in catalog["items"] if item["id"] == "old")
        self.assertIsNone(old["album_id"])
        self.assertEqual(old["title"], "老照片")
        album = await (await self.create_album("老相册")).json()
        await self.login()
        response = await self.site.patch("/api/media/old", json={"album_id": album["id"]}, headers=WRITE)
        self.assertEqual((await response.json())["album_id"], album["id"])

    async def test_album_removed_during_upload(self):
        await self.login()
        album = await (await self.create_album("临时相册")).json()
        loop = asyncio.get_running_loop()

        async def remove_album():
            response = await self.site.delete("/api/albums/" + album["id"], headers=WRITE)
            self.assertEqual(response.status, 204)

        def make_cover(*args):
            photo_cover(*args)
            # The cover worker is off the event loop. Finish a second request before it returns.
            asyncio.run_coroutine_threadsafe(remove_album(), loop).result(timeout=5)

        with patch("backend.server.photo_cover", make_cover):
            result = await self.upload("lake.jpg", (EXAMPLES / "lake.jpg").read_bytes(), album_id=album["id"])
        self.assertEqual(result.status, 409)
        self.assertFalse(any(self.root.rglob("*.jpg")))
        self.assertFalse([p for p in self.backup.rglob("*") if p.is_file()])
        self.assertTrue(all(item["sample"] for item in (await self.catalog())["items"]))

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
        self.assertEqual(list(self.root.rglob("*.jpg")), [])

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
        self.assertEqual(len(list(self.root.rglob("*.mp4"))), 3)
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
        self.assertEqual([p.name for p in self.root.rglob("*") if p.is_file()], ["library.db"])
        self.assertFalse([p for p in self.backup.rglob("*") if p.is_file()])

    async def test_ui_revalidates_after_upgrade(self):
        for url in ("/", "/static/app.js", "/static/common.js", "/static/style.css"):
            response = await self.site.get(url)
            self.assertEqual(response.status, 200)
            self.assertIn("no-cache", response.headers["Cache-Control"])
            await response.read()

    async def test_access(self):
        self.assertEqual((await self.site.delete("/api/media/cake")).status, 403)
        self.assertEqual((await self.site.delete("/api/media/cake", headers={
            **WRITE, "Sec-Fetch-Site": "cross-site"
        })).status, 403)
        await self.start("test-password")
        auth = {"Authorization": "Basic " + b64encode(b"home:test-password").decode()}
        self.assertEqual((await self.site.delete("/api/media/dog", headers=WRITE)).status, 401)
        for url in ("/", "/static/app.js", "/api/media", "/api/media/dog/file"):
            self.assertEqual((await self.site.get(url)).status, 401)
            self.assertEqual((await self.site.get(url, headers=auth)).status, 200)
