"""Local HTTP media API. Run with python -m backend.server."""
import asyncio
import errno
import logging
import os
import sqlite3
import uuid
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote

from aiohttp import web

from . import reader
from .admin import AdminAccess
from .library import Library
from .media import MOVIES, PHOTOS, InvalidMedia, movie_cover, photo_cover
from .storage import Storage, Upload

ADMIN = web.AppKey("admin", AdminAccess)
LIB = web.AppKey("library", Library)
STORAGE = web.AppKey("storage", Storage)
READERS = web.AppKey("readers", asyncio.Semaphore)
SLOTS = web.AppKey("slots", asyncio.Semaphore)
MAX_SIZE = web.AppKey("max_size", int)
routes = web.RouteTableDef()


def error(message, status=400):
    return web.json_response({"error": message}, status=status)


@web.middleware
async def guard(request, handler):
    if request.method not in ("GET", "HEAD") and request.headers.get("X-Home-Space") != "1":
        return error("请求来源无效", 403)
    try:
        return await handler(request)
    except InvalidMedia as exc:
        return error(str(exc), 415)
    except OSError as exc:
        if exc.errno == errno.ENOSPC:
            return error("服务器存储空间不足", 507)
        logging.warning("操作媒体目录失败: %s", exc)
        return error("无法操作媒体目录，请检查两处存储的权限和文件冲突", 503)


def item(request):
    row = request.app[LIB].get(request.match_info["key"])
    if row is None:
        raise web.HTTPNotFound()
    return row


def clean_title(name):
    return "".join(c for c in name if c.isprintable()).strip()[:150]


async def fields(request):
    try:
        data = await request.json()
    except (ValueError, web.HTTPBadRequest):
        return {}
    return data if isinstance(data, dict) else {}


def catalog_for(lib):
    catalog = lib.items()
    for row in catalog["items"]:
        if row["is_file"]:
            row["readable"] = reader.extension(row) in reader.FORMATS
    return catalog


@routes.get("/api/media")
async def index(request):
    return web.json_response({**catalog_for(request.app[LIB]), "maxSize": request.app[MAX_SIZE],
                              "admin": request.app[ADMIN].authorized(request)},
                             headers={"Cache-Control": "no-store"})


@routes.get("/api/admin/session")
async def session(request):
    return web.json_response({"admin": request.app[ADMIN].authorized(request),
                              "configured": bool(request.app[ADMIN].credential())},
                             headers={"Cache-Control": "no-store"})


@routes.post("/api/admin/login")
async def login(request):
    return await request.app[ADMIN].login(request, (await fields(request)).get("password"))


@routes.post("/api/admin/logout")
async def logout(request):
    return request.app[ADMIN].logout(request)


@routes.get("/api/admin/overview")
async def overview(request):
    if not request.app[ADMIN].authorized(request):
        return error("请先登录管理后台", 403)
    lib = request.app[LIB]
    disks = await asyncio.to_thread(request.app[STORAGE].overview)
    return web.json_response({**catalog_for(lib), **disks, "maxSize": request.app[MAX_SIZE],
                              "expiresIn": request.app[ADMIN].remaining(request)},
                             headers={"Cache-Control": "no-store"})


@routes.patch("/api/settings")
async def settings(request):
    data = await fields(request)
    if not request.app[ADMIN].authorized(request):
        return error("仅管理员可修改共享设置", 403)
    lib = request.app[LIB]
    options = lib.settings()
    if not data or data.keys() - options.keys() or not all(isinstance(v, bool) for v in data.values()):
        return error("设置项或值无效")
    options.update(data)
    with lib.db:
        lib.db.execute("UPDATE settings SET show_samples=?, allow_uploads=?",
                       (options["showSamples"], options["allowUploads"]))
    return web.json_response(options)


def can_upload(request):
    return request.app[ADMIN].authorized(request) or request.app[LIB].settings()["allowUploads"]


@routes.post("/api/favorite-folders")
@routes.patch("/api/favorite-folders/{key}")
@routes.delete("/api/favorite-folders/{key}")
async def favorite_folder(request):
    key = request.match_info.get("key")
    db = request.app[LIB].db
    if key and not request.app[ADMIN].authorized(request):
        return error("仅管理员可重命名或删除收藏文件夹", 403)
    if request.method == "DELETE":
        with db:
            if not db.execute("DELETE FROM favorite_folders WHERE id=?", (key,)).rowcount:
                return error("收藏文件夹已被移除", 404)
        return web.Response(status=204)

    name = (await fields(request)).get("name")
    if not isinstance(name, str) or not 1 <= len(name.strip()) <= 60 or not name.isprintable():
        return error("请输入 1 至 60 个字符的文件夹名称")
    name = name.strip()
    if name in ("全部收藏", "未分类"):
        return error("请换一个文件夹名称")
    folder_id = key or uuid.uuid4().hex
    try:
        with db:
            if key:
                if not db.execute("UPDATE favorite_folders SET name=? WHERE id=?", (name, key)).rowcount:
                    return error("收藏文件夹已被移除", 404)
            else:
                db.execute("INSERT INTO favorite_folders(id,name) VALUES (?,?)", (folder_id, name))
    except sqlite3.IntegrityError:
        return error("已有同名收藏文件夹，请换一个名称", 409)
    return web.json_response({"id": folder_id, "name": name}, status=200 if key else 201)


@routes.post("/api/file-folders")
@routes.patch("/api/file-folders/{key}")
@routes.delete("/api/file-folders/{key}")
@routes.post("/api/albums")
@routes.patch("/api/albums/{key}")
@routes.delete("/api/albums/{key}")
async def manage_directory(request):
    files = request.path.startswith("/api/file-folders")
    table, column, base, label = (("file_folders", "file_folder_id", "files", "文件夹") if files else
                                  ("albums", "album_id", "images", "相册"))
    key = request.match_info.get("key")
    if key and not request.app[ADMIN].authorized(request):
        return error(f"仅管理员可重命名或删除{label}", 403)
    if not key and not can_upload(request):
        return error("管理员已暂停家庭上传", 403)
    deleting = request.method == "DELETE"
    if not deleting:
        name = (await fields(request)).get("name")
        if not isinstance(name, str) or not 1 <= len(name.strip()) <= 60 or not name.isprintable():
            return error(f"请输入 1 至 60 个字符的{label}名称")
        name = name.strip()
        if name in ("全部文件" if files else "全部照片", "未分类"):
            return error(f"请换一个{label}名称")
    lib = request.app[LIB]
    db = lib.db
    folder_id = key or uuid.uuid4().hex
    try:
        with request.app[STORAGE].moves() as move, db:
            if key:
                target = Path(base) if deleting else lib.album_folder(name, key, base)
                for row in db.execute(f"SELECT * FROM media WHERE {column}=?", (key,)):
                    lib.organize(row, target, move)
                if deleting:
                    result = db.execute(f"DELETE FROM {table} WHERE id=?", (key,))
                else:
                    result = db.execute(f"UPDATE {table} SET name=? WHERE id=?", (name, key))
                if not result.rowcount:
                    return error(f"{label}已被移除，请刷新页面", 404)
            else:
                db.execute(f"INSERT INTO {table}(id,name) VALUES (?,?)", (folder_id, name))
    except sqlite3.IntegrityError:
        return error(f"已有同名{label}，请换一个名称", 409)
    if deleting:
        return web.Response(status=204)
    return web.json_response({"id": folder_id, "name": name}, status=200 if key else 201)


@routes.post("/api/files")
@routes.post("/api/media")
async def upload(request):
    if not can_upload(request):
        return error("管理员已暂停家庭上传", 403)
    name = Path(request.query.get("name", "").replace("\\", "/"))
    generic = request.path == "/api/files"
    file_folder = request.query.get("file_folder_id")
    if generic:
        if any(k not in ("name", "file_folder_id") for k in request.query):
            return error("普通文件不支持媒体参数")
        if name.name in ("", ".", "..") or len(name.name) > 255 or not name.name.isprintable():
            return error("文件名无效")
    elif file_folder is not None:
        return error("请在文件页上传")
    ext = "" if generic else name.suffix.lower()
    title = name.name if generic else clean_title(name.stem)
    if not generic and ext not in PHOTOS and ext not in MOVIES:
        return error("请选择 JPG、PNG、WebP、GIF、MP4、MOV、M4V 或 WebM 文件", 415)
    if not title or request.content_length is None or (not generic and not request.content_length) or request.headers.get("Content-Encoding"):
        return error("文件名或文件大小无效")
    if request.content_length > request.app[MAX_SIZE]:
        return error("文件超过上传大小限制", 413)

    lib = request.app[LIB]
    album_id = request.query.get("album_id")
    if album_id is not None:
        if ext not in PHOTOS:
            return error("只有照片可以加入相册", 415)
        if not lib.has_album(album_id):
            return error("相册不存在，请重新选择")
    series = season = episode = None
    if any(field in request.query for field in ("series", "season", "episode")):
        if ext not in MOVIES:
            return error("电视剧只能上传视频文件", 415)
        series = request.query.get("series", "").strip()
        if not series or len(series) > 100 or not series.isprintable():
            return error("请输入 1 至 100 个字符的剧名")
        try:
            season = int(request.query["season"])
            episode = int(request.query["episode"])
            if not (1 <= season <= 9999 and 1 <= episode <= 9999):
                raise ValueError
        except (KeyError, ValueError):
            return error("季号和集号必须是 1 至 9999 的整数")
        if lib.has_episode(series, season, episode):
            return error("该季已有这一集，请检查集号", 409)

    key = uuid.uuid4().hex
    directory = lib.file_directory(file_folder) if generic else lib.directory(ext, album_id, series)
    if directory is None:
        return error("文件夹不存在，请重新选择")
    original = lib.root / directory / (key + (".bin" if generic else ext))
    cover = None if generic else lib.root / directory / (key + ".cover.jpg")
    files = Upload(request.app[STORAGE], original, cover)
    async with request.app[SLOTS]:
        # Only publish the library entry after both copies have been written.
        committed = False
        try:
            size = await files.receive(request.content)
            if size != request.content_length:
                return error("上传中断，请重试")
            duration = None
            if not generic:
                files.create(cover).close()
                if ext in PHOTOS:
                    await asyncio.to_thread(photo_cover, original, cover, PHOTOS[ext])
                else:
                    duration = await asyncio.to_thread(movie_cover, original, cover, ext)
            await asyncio.to_thread(files.finish, size)
            if generic and lib.file_directory(file_folder) != directory:
                return error("文件夹已变更，请重新选择后上传", 409)
            # The library may have changed while we received the file and generated its cover.
            if album_id and (not lib.has_album(album_id) or directory != lib.directory(ext, album_id)):
                return error("相册已变更，请重新选择后上传", 409)
            if series and lib.has_episode(series, season, episode):
                return error("该季已有这一集，请检查集号", 409)
            lib.insert(key, title, ext, datetime.now(timezone.utc).isoformat(), size, duration,
                       name.name, series, season, episode, album_id, generic, file_folder)
            committed = True
        except (OSError, sqlite3.OperationalError) as exc:
            logging.warning("双份保存失败 %s: %s", key, exc)
            if getattr(exc, "errno", None) in (errno.ENOSPC, getattr(errno, "EDQUOT", errno.ENOSPC)):
                return error("主存储或备份空间不足，上传失败", 507)
            return error("无法完成双份保存，请检查主存储和备份目录", 503)
        finally:
            if not committed:
                files.rollback()
    return web.json_response(dict(lib.get(key)), status=201)


@routes.patch("/api/media/{key}")
async def edit(request):
    data = await fields(request)
    if "title" in data and not request.app[ADMIN].authorized(request):
        return error("仅管理员可重命名", 403)
    if "album_id" in data and not request.app[ADMIN].authorized(request):
        return error("仅管理员可更改照片所属相册", 403)
    if "file_folder_id" in data and not request.app[ADMIN].authorized(request):
        return error("仅管理员可移动文件", 403)
    if not data or data.keys() - {"title", "favorite", "album_id", "folder_id", "file_folder_id"}:
        return error("请指定名称、相册或收藏状态")
    row = item(request)
    lib = request.app[LIB]
    file_folder = data.get("file_folder_id", row["file_folder_id"])
    if "file_folder_id" in data:
        if not row["is_file"] or (file_folder is not None and not isinstance(file_folder, str)):
            return error("只能给普通文件指定文件夹")
        if lib.file_directory(file_folder) is None:
            return error("文件夹不存在")
    album_id = data.get("album_id", row["album_id"])
    if "album_id" in data:
        if row["sample"] or row["ext"] not in PHOTOS:
            return error("只有上传的照片可以更改相册")
        if album_id is not None and (not isinstance(album_id, str) or not lib.has_album(album_id)):
            return error("相册不存在，请重新选择")
    title = data.get("title", row["title"])
    liked = data.get("favorite", bool(row["favorite"]))
    if not isinstance(title, str) or not clean_title(title) or not isinstance(liked, bool):
        return error("名称或收藏状态无效")
    if row["is_file"]:
        title = title.strip()
        if len(title) > 255 or not title.isprintable() or title in (".", "..") or "/" in title or chr(92) in title:
            return error("文件名无效")
    else:
        title = clean_title(title)
    folder_id = data.get("folder_id", row["folder_id"])
    if "folder_id" in data and folder_id is not None:
        if not isinstance(folder_id, str) or not lib.db.execute(
                "SELECT 1 FROM favorite_folders WHERE id=?", (folder_id,)).fetchone():
            return error("收藏文件夹不存在，请重新选择")
        if data.get("favorite") is False:
            return error("取消收藏时不能指定文件夹")
        liked = True
    if not liked:
        folder_id = None
    with request.app[STORAGE].moves() as move, lib.db:
        if row["file_folder_id"] != file_folder:
            lib.organize(row, lib.file_directory(file_folder), move)
        if row["album_id"] != album_id:
            lib.organize(row, lib.directory(row["ext"], album_id), move)
        lib.db.execute("UPDATE media SET title=?, favorite=?, album_id=?, folder_id=?, file_folder_id=? WHERE id=?",
                       (title, liked, album_id, folder_id, file_folder, row["id"]))
    return web.json_response(dict(lib.get(row["id"])))


@routes.delete("/api/media/{key}")
async def delete(request):
    mode = request.query.get("deleteBackup", "false")
    if mode not in ("true", "false"):
        return error("删除备份选项无效")
    storage = request.app[STORAGE]
    roots = [storage.primary]
    if mode == "true":
        if not request.app[ADMIN].authorized(request):
            return error("仅管理员可同时删除备份", 403)
        roots.append(storage.backup)
    row = item(request)
    if not row["sample"]:
        for root in roots:
            storage.check(root)
    try:
        if not request.app[LIB].remove(row, roots):
            return error("记录已移除，部分文件未清理，请检查服务日志并刷新页面", 500)
    except sqlite3.OperationalError:
        return error("无法更新数据库，请检查主存储写入权限", 503)
    return web.Response(status=204)


@routes.get("/api/media/{key}/read")
async def read_document(request):
    row = item(request)
    ext = reader.extension(row)
    if ext not in reader.FORMATS:
        return error("此格式暂不支持在线阅读", 415)
    page = request.query.get("page")
    if page is not None and (ext != ".pdf" or not page.isascii() or not page.isdigit()
                             or len(page) > 6 or int(page) < 1):
        return error("页码无效")
    limit = 2 if ext in reader.TEXT else 128 if ext == ".pdf" else 32
    if row["size"] > limit * reader.MIB:
        return error(f"此格式仅支持在线阅读 {limit} MiB 以内的文件", 413)
    original, _ = request.app[LIB].paths(row)
    async with request.app[READERS]:
        data = await asyncio.to_thread(reader.preview, original, ext, page or 0)
    if not data:
        return error("无法解析文档，可能已加密、损坏或内容过大", 422)
    return web.Response(body=data, content_type="image/jpeg" if page else "application/json",
                        headers={"Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff"})


@routes.get("/api/media/{key}/{resource:cover|file}")
async def serve(request):
    row = item(request)
    original, cover = request.app[LIB].paths(row)
    is_cover = request.match_info["resource"] == "cover"
    if row["is_file"]:
        if is_cover:
            raise web.HTTPNotFound()
        return web.FileResponse(original, headers={
            "Content-Type": "application/octet-stream",
            "Content-Disposition": "attachment; filename*=UTF-8''" + quote(row["title"], safe=""),
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "private, no-store",
        })
    response = web.FileResponse(cover if is_cover else original)
    response.headers["Cache-Control"] = "private, max-age=3600" if is_cover else "private, no-cache"
    response.headers["X-Content-Type-Options"] = "nosniff"
    if row["duration"] and not is_cover:
        response.content_type = "video/webm" if row["ext"] == ".webm" else "video/mp4"
    return response


def create_app(root=None, backup=None):
    app = web.Application(middlewares=[guard], client_max_size=16384)
    app[STORAGE] = Storage.configured(root, backup)
    app[LIB] = Library(app[STORAGE].primary)
    app[ADMIN] = AdminAccess(app[LIB].db)
    app[READERS] = asyncio.Semaphore(2)
    app[SLOTS] = asyncio.Semaphore(2)
    app[MAX_SIZE] = int(os.getenv("HOME_MAX_MB", "20480")) * 1024 * 1024
    app.add_routes(routes)

    async def cleanup(app):
        app[LIB].db.close()

    app.on_cleanup.append(cleanup)
    return app


if __name__ == "__main__":
    web.run_app(create_app(), host="127.0.0.1", port=int(os.getenv("API_PORT", "8765")))
