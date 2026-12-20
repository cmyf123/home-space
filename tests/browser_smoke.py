"""Optional end-to-end check using an isolated library and a local Chromium."""
import os
import secrets
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from urllib.request import urlopen

from playwright.sync_api import sync_playwright, expect

ROOT = Path(__file__).resolve().parents[1]
URL = "http://127.0.0.1:13001"


def wait_for(page, condition):
    for _ in range(60):
        if page.evaluate(condition):
            return
        time.sleep(.1)
    raise AssertionError(condition)


def exercise_series(page, samples):
    cards = page.locator(".card")
    page.click('nav [data-tab="tv"]')
    page.click("#upload")
    expect(page.locator("#tvFields")).to_be_visible()
    page.fill("#showName", "假日时光")
    page.fill("#season", "2")
    page.fill("#firstEpisode", "9")
    files = [{"name": f"cake{n}.mp4", "mimeType": "video/mp4", "buffer": (samples / name).read_bytes()}
             for n, name in ((10, "cake.mp4"), (9, "sea.mp4"))]
    page.set_input_files("#files", files)
    expect(page.locator(".filename").first).to_contain_text("cake9.mp4")
    expect(page.locator(".job input").last).to_have_value("10")
    page.click("#startUpload")
    expect(page.get_by_text("上传成功")).to_have_count(2)
    page.click("#done")
    expect(page.locator("#seriesName")).to_have_text("假日时光")
    expect(page.locator(".title")).to_have_text(["第 9 集 · cake9", "第 10 集 · cake10"])
    page.locator(".open").first.click()
    wait_for(page, "document.querySelector('video')?.currentTime > 0.1")
    page.locator("video").evaluate("v => { v.currentTime = v.duration - 0.2 }")
    expect(page.locator("#caption")).to_contain_text("第2季 第10集")
    wait_for(page, "document.querySelector('video')?.currentTime > 0.1")
    page.keyboard.press("Escape")
    page.click("#addEpisodes")
    expect(page.locator("#firstEpisode")).to_have_value("11")
    page.fill("#season", "3")
    page.set_input_files("#files", samples / "alps.mp4")
    page.click("#startUpload")
    expect(page.get_by_text("上传成功")).to_have_count(1)
    page.click("#done")
    expect(page.locator("#seasonPicker")).to_have_value("3")
    page.select_option("#seasonPicker", "2")
    expect(cards).to_have_count(2)
    page.reload()
    page.click('nav [data-tab="tv"]')
    expect(cards).to_have_count(1)
    expect(page.locator(".length")).to_contain_text("2 季 · 3 集")
    page.fill("#search", "假日 S02E10")
    expect(cards).to_have_count(1)
    expect(page.locator(".date")).to_contain_text("第2季 第10集")
    page.click('nav [data-tab="movie"]')
    page.fill("#search", "CAKE")
    expect(cards).to_have_count(1)
    page.click(".more")
    page.click("#rename")
    page.fill("#newName", "生日聚会")
    page.click("#confirm")
    expect(page.locator(".title")).to_have_text("生日聚会")
    page.fill("#search", "cake.mp4")
    expect(page.locator(".title")).to_have_text("生日聚会")
    page.fill("#search", "假日")
    expect(cards).to_have_count(0)
    page.fill("#search", "落日 海边")
    expect(page.locator(".title")).to_have_text("海边的落日")
    page.click('nav [data-tab="home"]')


def login(page, password):
    page.fill("#password", password)
    page.click("#login button")
    expect(page.locator("#dashboard")).to_be_visible()


def exercise_admin(page, password):
    page.click("#profile")
    expect(page.locator("#samples")).to_be_hidden()
    page.click("#adminLink")
    expect(page.locator("#dashboard")).to_be_hidden()
    page.fill("#password", "incorrect")
    page.click("#login button")
    expect(page.locator("#loginError")).to_have_text("管理员密码不正确")
    login(page, password)
    expect(page.locator("#diskPath")).not_to_be_empty()
    expect(page.locator("#backupDiskPath")).not_to_be_empty()
    expect(page.locator("#backupStatus")).to_contain_text("保存两份")
    expect(page.locator("#count")).to_have_text("12")
    page.select_option("#type", "movie")
    expect(page.locator("#count")).to_have_text("3")
    page.fill("#query", "海边")
    expect(page.locator("#count")).to_have_text("1")
    page.click(".media-name")
    expect(page.locator("#player video")).to_be_visible()
    page.click("#close")
    page.uncheck("#allowUploads")
    expect(page.locator("#allowUploads")).to_be_enabled()
    page.click("#logout")
    expect(page.locator("#login")).to_be_visible()
    page.click(".back")
    expect(page.locator("#upload")).to_be_hidden()
    page.click('nav [data-tab="photo"]')
    expect(page.locator("#newAlbum")).to_be_hidden()
    page.locator(".more").first.click()
    expect(page.locator("#save")).to_be_visible()
    expect(page.locator("#remove")).to_be_hidden()
    expect(page.locator("#deleteLogin")).to_be_visible()
    page.keyboard.press("Escape")
    page.goto(URL + "/admin")
    login(page, password)
    page.check("#allowUploads")
    expect(page.locator("#allowUploads")).to_be_enabled()
    page.click(".back")


def exercise_albums(page, samples):
    page.click('nav [data-tab="photo"]')
    page.click("#newAlbum")
    page.fill("#albumName", "春游")
    page.click("#saveAlbum")
    expect(page.locator("#heading")).to_have_text("春游")
    page.click("#empty button")
    expect(page.locator("#uploadAlbum option:checked")).to_have_text("春游")
    page.set_input_files("#files", [samples / "family.jpg", samples / "lake.jpg"])
    expect(page.get_by_text("上传成功")).to_have_count(2)
    page.click("#done")
    expect(page.locator(".album[aria-pressed=true] small")).to_have_text("2 张")
    expect(page.locator(".album[aria-pressed=true] img")).to_be_visible()
    page.locator(".open").first.click()
    expect(page.locator("#position")).to_have_text("1 / 2")
    page.keyboard.press("Escape")
    page.fill("#search", "family")
    expect(page.locator(".title")).to_have_text("family")

    page.set_viewport_size({"width": 390, "height": 812})
    page.click("#upload")
    page.click("#createUploadAlbum")
    page.fill("#albumName", "春游")
    page.click("#saveAlbum")
    expect(page.locator("#albumError")).to_contain_text("同名")
    page.fill("#albumName", "我们的周末")
    page.click("#saveAlbum")
    expect(page.locator("#uploadAlbum option:checked")).to_have_text("我们的周末")
    page.set_input_files("#files", [samples / "dog.jpg", samples / "cake.mp4"])
    expect(page.get_by_text("上传成功")).to_have_count(2)
    page.click("#done")
    expect(page.locator("#heading")).to_have_text("我们的周末")
    expect(page.locator(".title")).to_have_text("dog")
    page.reload()
    page.click("#upload")
    page.select_option("#uploadAlbum", label="春游")
    page.set_input_files("#files", samples / "spring.jpg")
    expect(page.get_by_text("上传成功")).to_have_count(1)
    page.click("#done")
    expect(page.locator("#heading")).to_have_text("春游")
    expect(page.locator(".card")).to_have_count(3)
    page.locator(".album").filter(has_text="我们的周末").click()
    page.click(".more")
    page.click("#movePhoto")
    page.select_option("#moveTo", label="春游")
    page.click("#confirm")
    expect(page.locator(".card")).to_have_count(0)
    page.locator(".album").filter(has_text="春游").click()
    expect(page.locator(".card")).to_have_count(4)
    page.click("#editAlbum")
    page.fill("#albumName", "春日小记")
    page.click("#saveAlbum")
    expect(page.locator("#heading")).to_have_text("春日小记")
    for width in (320, 390, 768, 1440):
        page.set_viewport_size({"width": width, "height": 812})
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), width
    page.click("#editAlbum")
    page.click("#deleteAlbum")
    page.click("#saveAlbum")
    expect(page.locator("#heading")).to_have_text("全部照片")
    page.locator(".album").filter(has_text="未分类").click()
    expect(page.locator(".card")).to_have_count(13)
    page.click('nav [data-tab="movie"]')
    expect(page.locator(".card")).to_have_count(5)


def exercise_favorite_folders(page):
    page.set_viewport_size({"width": 320, "height": 760})
    page.get_by_role("button", name="新建文件夹").click()
    page.fill("#albumName", "周末想看")
    page.click("#saveAlbum")
    expect(page.locator("#heading")).to_have_text("周末想看")
    expect(page.locator(".card")).to_have_count(0)
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.click("#empty button")
    page.click(".more")
    page.click("#moveFavorite")
    page.select_option("#moveTo", label="周末想看")
    page.click("#confirm")
    folder = page.locator(".album").filter(has_text="周末想看")
    expect(folder.locator("small")).to_have_text("1 项")
    page.reload()
    page.click('nav [data-tab="heart"]')
    folder.click()
    expect(page.locator(".title")).to_have_text("lake")
    page.fill("#search", "不匹配")
    expect(page.locator(".card")).to_have_count(0)
    page.fill("#search", "")
    page.click("#editAlbum")
    page.fill("#albumName", "周末精选")
    page.click("#saveAlbum")
    expect(page.locator("#heading")).to_have_text("周末精选")
    page.click("#editAlbum")
    page.click("#deleteAlbum")
    page.click("#saveAlbum")
    expect(page.locator("#albumList")).to_be_hidden()
    expect(page.locator(".title")).to_have_text("lake")
    page.set_viewport_size({"width": 1280, "height": 820})


def exercise_files(page):
    page.click('nav [data-tab="file"]')
    page.get_by_role("button", name="新建文件夹").click()
    page.fill("#albumName", "家庭资料")
    page.click("#saveAlbum")
    expect(page.locator("#heading")).to_have_text("家庭资料")
    page.click("#upload")
    expect(page.locator("#uploadAlbum option:checked")).to_have_text("家庭资料")
    expect(page.locator("#files")).to_have_attribute("accept", "")
    files = [{"name": name, "mimeType": "application/octet-stream", "buffer": body}
             for name, body in [("工作计划.pdf", b"demo"), ("例子.html", b"<script>alert(1)</script>"),
                                ("README", b"hello"), ("资料.zip", b"archive"), ("empty.xlsx", b"")]]
    page.set_input_files("#files", files)
    expect(page.get_by_text("上传成功")).to_have_count(len(files))
    page.click("#done")
    expect(page.locator(".file-card")).to_have_count(len(files))
    for width in (320, 390, 760, 992, 1152, 1360):
        page.set_viewport_size({"width": width, "height": 812})
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), width
        assert page.evaluate("Array.from(document.querySelectorAll('nav button')).every(b=>b.scrollHeight<=b.clientHeight)")
    page.fill("#search", "例子")
    with page.expect_download() as result:
        page.click(".file-card .open")
    assert result.value.suggested_filename == "例子.html"
    assert result.value.path().read_bytes() == files[1]["buffer"]
    page.click(".more")
    page.click("#moveFile")
    page.select_option("#moveTo", label="未分类")
    page.click("#confirm")
    expect(page.locator(".card")).to_have_count(0)
    page.locator(".album").filter(has_text="未分类").click()
    expect(page.locator(".title")).to_have_text("例子.html")
    page.click('nav [data-tab="photo"]')
    expect(page.locator(".file-card")).to_have_count(0)
    page.goto(URL + "/admin")
    page.select_option("#type", "file")
    expect(page.locator("#count")).to_have_text(str(len(files)))


def exercise(page, password):
    errors = []
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    page.set_default_timeout(6000)
    page.goto(URL)
    cards = page.locator(".card")
    expect(cards).to_have_count(12)
    expect(page.locator(".hero")).to_be_visible()
    expect(page.locator("#today")).not_to_be_empty()
    exercise_admin(page, password)
    expect(cards).to_have_count(12)
    page.click("#profile")
    page.click('#settings [data-tab="photo"]')
    expect(page.locator(".hero")).to_be_hidden()
    expect(cards).to_have_count(9)
    page.locator(".open").first.click()
    expect(page.locator("#viewer.photo-view")).to_be_visible()
    photo = page.locator("#screen img")
    photo.dispatch_event("touchstart", {"touches": [{"identifier": 1, "clientX": 270, "clientY": 120}]})
    photo.dispatch_event("touchend", {"changedTouches": [{"identifier": 1, "clientX": 70, "clientY": 120}]})
    expect(page.locator("#position")).to_have_text("2 / 9")
    page.keyboard.press("Escape")
    page.click('nav [data-tab="home"]')
    page.click("#profile")
    page.uncheck("#samples")
    expect(cards).to_have_count(0)
    page.keyboard.press("Escape")

    page.click("#upload")
    samples = ROOT / "backend" / "examples"
    page.set_input_files("#files", [samples / "lake.jpg", samples / "cake.mp4"])
    expect(page.get_by_text("上传成功")).to_have_count(2)
    page.click("#done")
    expect(cards).to_have_count(2)
    page.click('nav [data-tab="movie"]')
    expect(cards).to_have_count(1)
    page.click(".open")
    wait_for(page, "document.querySelector('video')?.currentTime > 0.1")
    page.locator("video").evaluate("v => { v.currentTime = 11 }")
    wait_for(page, "document.querySelector('video')?.currentTime > 11.1")
    page.keyboard.press("Escape")
    expect(page.locator("video")).to_have_count(0)
    page.click('nav [data-tab="photo"]')
    page.click(".open")
    wait_for(page, "document.querySelector('#screen img')?.naturalWidth > 0")
    page.click("#like")
    expect(page.locator("#like")).to_have_attribute("aria-pressed", "true")
    page.keyboard.press("Escape")
    page.click('nav [data-tab="heart"]')
    exercise_favorite_folders(page)
    expect(cards).to_have_count(1)
    page.click(".more")
    page.click("#rename")
    page.fill("#newName", "周末小记")
    page.click("#confirm")
    expect(page.locator(".title")).to_have_text("周末小记")
    page.reload()
    page.click("#list")
    page.fill("#search", "周末")
    expect(cards).to_have_count(1)
    expect(page.locator(".rows .title")).to_have_text("周末小记")
    page.click(".more")
    page.click("#remove")
    page.check("#deleteBackup")
    page.keyboard.press("Escape")
    page.click(".open")
    page.click("#viewerDelete")
    expect(page.locator("#deleteBackup")).not_to_be_checked()
    page.check("#deleteBackup")
    expect(page.locator("#confirm")).to_have_text("删除两份文件")
    page.click("#confirm")
    expect(page.locator("#viewer")).to_be_hidden()
    expect(cards).to_have_count(0)
    page.click('nav [data-tab="home"]')
    expect(cards).to_have_count(1)
    page.click("#profile")
    page.check("#samples")
    expect(cards).to_have_count(13)
    page.keyboard.press("Escape")
    page.click("#grid")
    exercise_series(page, samples)
    for width in (320, 390, 600, 768, 992, 1080, 1440):
        page.set_viewport_size({"width": width, "height": 812})
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), width
        if width == 390:
            page.click("#search")
            page.fill("#search", "落日")
            expect(cards).to_have_count(1)
            expect(page.locator(".hero")).to_be_hidden()
            page.click('nav [data-tab="home"]')
            expect(page.locator(".hero")).to_be_visible()
    page.click('nav [data-tab="movie"]')
    page.fill("#search", "聚会")
    expect(cards).to_have_count(1)
    page.goto(URL + "/admin")
    expect(page.locator("#dashboard")).to_be_visible()
    for width in (320, 390, 768, 1440):
        page.set_viewport_size({"width": width, "height": 812})
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), width
    page.select_option("#type", "tv")
    expect(page.locator("#count")).to_have_text("3")
    page.fill("#query", "S03E01")
    page.click(".rename")
    page.fill("#title", "新的开始")
    page.click("#apply")
    expect(page.locator(".media-name")).to_contain_text("新的开始")
    page.click(".remove")
    page.check("#deleteBackup")
    page.click("#cancel")
    expect(page.locator("#count")).to_have_text("1")
    page.click(".remove")
    expect(page.locator("#deleteBackup")).not_to_be_checked()
    page.click("#apply")
    expect(page.locator("#count")).to_have_text("0")
    page.click(".back")
    exercise_albums(page, samples)
    exercise_files(page)
    assert not errors, errors
    print("Browser smoke test passed")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as data:
        env = dict(os.environ, HOME_DATA=str(Path(data) / "data"), HOME_BACKUP=str(Path(data) / "backup"),
                   HOME_PASSWORD="", HOME_HOST="127.0.0.1",
                   HOME_PORT="13001", API_PORT="13002", HOME_ADMIN_PASSWORD=secrets.token_urlsafe(20))
        process = subprocess.Popen([sys.executable, "run.py"], cwd=ROOT, env=env)
        try:
            for _ in range(50):
                if process.poll() is not None:
                    raise RuntimeError("Server failed to start")
                try:
                    with urlopen(URL + "/api/media", timeout=1):
                        break
                except OSError:
                    time.sleep(.1)
            else:
                raise RuntimeError("Server not ready")
            with sync_playwright() as p:
                browser = p.chromium.launch(executable_path=shutil.which("chromium"))
                exercise(browser.new_page(has_touch=True), env["HOME_ADMIN_PASSWORD"])
                originals = [p for p in Path(env["HOME_DATA"]).rglob("*") if p.is_file() and p.name != "library.db"]
                assert originals
                for original in originals:
                    assert (Path(env["HOME_BACKUP"]) / original.relative_to(env["HOME_DATA"])).read_bytes() == original.read_bytes()
                browser.close()
        finally:
            process.terminate()
            process.wait(timeout=10)
