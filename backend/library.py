import logging
import re
import sqlite3
import uuid
from pathlib import Path

from .media import PHOTOS
from .storage import media_path

EXAMPLES = Path(__file__).resolve().parent / "examples"
SAMPLES = [
    ("family", "周末的郊游", "2026-05-24", True),
    ("sea", "海边的落日", "2026-05-20", False),
    ("dog", "小满的快乐时光", "2026-05-18", False),
    ("cake", "生日快乐呀", "2026-05-12", True),
    ("lake", "雪山下的湖泊", "2026-05-03", False),
    ("spring", "春日樱花街", "2026-04-16", True),
    ("kids", "泡泡里的童年", "2026-04-12", False),
    ("camp", "湖畔露营夜", "2026-04-05", False),
    ("cat", "午睡的小橘", "2026-03-28", False),
    ("coffee", "两个人的早餐", "2026-03-15", False),
    ("alps", "旅行记忆", "2026-02-22", False),
    ("night", "新年的烟花", "2026-02-17", False),
]


class Library:
    def __init__(self, root: Path):
        self.root = root
        root.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(root / "library.db")
        self.db.row_factory = sqlite3.Row
        self.db.executescript("""
            PRAGMA foreign_keys = ON;
            CREATE TABLE IF NOT EXISTS albums (
                id TEXT PRIMARY KEY, name TEXT NOT NULL UNIQUE COLLATE NOCASE
            );
            CREATE TABLE IF NOT EXISTS file_folders (
                id TEXT PRIMARY KEY, name TEXT NOT NULL UNIQUE COLLATE NOCASE
            );
            CREATE TABLE IF NOT EXISTS favorite_folders (
                id TEXT PRIMARY KEY, name TEXT NOT NULL UNIQUE COLLATE NOCASE
            );
            CREATE TABLE IF NOT EXISTS media (
                id TEXT PRIMARY KEY, title TEXT NOT NULL, ext TEXT NOT NULL,
                created TEXT NOT NULL, size INTEGER NOT NULL, duration REAL,
                favorite INTEGER DEFAULT 0, sample INTEGER DEFAULT 0
            );
            CREATE TABLE IF NOT EXISTS settings (show_samples INTEGER NOT NULL);
        """)
        with self.db:
            if "allow_uploads" not in {row["name"] for row in self.db.execute("PRAGMA table_info(settings)")}:
                self.db.execute("ALTER TABLE settings ADD COLUMN allow_uploads INTEGER NOT NULL DEFAULT 1")
            # Keep existing files and IDs. Older photos start out without an album.
            columns = {row["name"] for row in self.db.execute("PRAGMA table_info(media)")}
            for name, kind in (("filename", "TEXT"), ("series", "TEXT"),
                               ("season", "INTEGER"), ("episode", "INTEGER"),
                               ("is_file", "INTEGER NOT NULL DEFAULT 0"),
                               ("file_folder_id", "TEXT REFERENCES file_folders(id) ON DELETE SET NULL"),
                               ("folder_id", "TEXT REFERENCES favorite_folders(id) ON DELETE SET NULL"),
                               ("album_id", "TEXT REFERENCES albums(id) ON DELETE SET NULL")):
                if name not in columns:
                    self.db.execute(f"ALTER TABLE media ADD COLUMN {name} {kind}")
            self.db.execute("""CREATE UNIQUE INDEX IF NOT EXISTS episode_number
                               ON media(series, season, episode) WHERE series IS NOT NULL""")
            if not self.db.execute("SELECT 1 FROM settings").fetchone():
                self.db.execute("INSERT INTO settings(show_samples) VALUES (1)")
                for key, title, day, liked in SAMPLES:
                    movie = (EXAMPLES / (key + ".mp4")).exists()
                    ext = ".mp4" if movie else ".jpg"
                    size = (EXAMPLES / (key + ext)).stat().st_size
                    self.db.execute("""INSERT INTO media(id,title,ext,created,size,duration,favorite,sample)
                                       VALUES (?,?,?,?,?,?,?,1)""",
                                    (key, title, ext, day, size, 16 if movie else None, liked))

    def settings(self):
        show, uploads = self.db.execute("SELECT show_samples, allow_uploads FROM settings").fetchone()
        return {"showSamples": bool(show), "allowUploads": bool(uploads)}

    def items(self):
        options = self.settings()
        rows = self.db.execute("SELECT * FROM media WHERE sample <= ? ORDER BY sample, created DESC",
                               (options["showSamples"],))
        albums = self.db.execute("SELECT id, name FROM albums ORDER BY rowid DESC")
        files = self.db.execute("SELECT id, name FROM file_folders ORDER BY rowid DESC")
        folders = self.db.execute("SELECT id, name FROM favorite_folders ORDER BY rowid DESC")
        return {**options, "items": [dict(row) for row in rows], "albums": [dict(row) for row in albums],
                "fileFolders": [dict(row) for row in files], "favoriteFolders": [dict(row) for row in folders]}

    def has_album(self, album_id):
        return self.db.execute("SELECT 1 FROM albums WHERE id=?", (album_id,)).fetchone() is not None

    def file_directory(self, folder_id):
        if folder_id is None:
            return Path("files")
        folder = self.db.execute("SELECT name FROM file_folders WHERE id=?", (folder_id,)).fetchone()
        if not folder:
            return None
        return self.album_folder(folder["name"], folder_id, "files")

    def row_directory(self, row):
        if row["is_file"]:
            return self.file_directory(row["file_folder_id"])
        return self.directory(row["ext"], row["album_id"], row["series"])

    def has_episode(self, series, season, episode):
        return self.db.execute(
            "SELECT 1 FROM media WHERE series=? AND season=? AND episode=?",
            (series, season, episode),
        ).fetchone() is not None

    def insert(self, key, title, ext, created, size, duration, filename, series, season, episode, album_id=None,
               is_file=False, file_folder_id=None):
        with self.db:
            self.db.execute("""
                INSERT INTO media(id,title,ext,created,size,duration,filename,series,season,episode,album_id,is_file,file_folder_id)
                VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)
            """, (key, title, ext, created, size, duration, filename, series, season, episode, album_id,
                  is_file, file_folder_id))

    def get(self, key):
        return self.db.execute("SELECT * FROM media WHERE id=?", (key,)).fetchone()

    def directory(self, ext, album_id=None, series=None):
        if ext not in PHOTOS:
            return Path("tv" if series else "movies")
        if not album_id:
            return Path("images")
        album = self.db.execute("SELECT name FROM albums WHERE id=?", (album_id,)).fetchone()
        if not album:
            raise ValueError("相册不存在")
        return self.album_folder(album["name"], album_id)

    @staticmethod
    def album_folder(name, album_id, base="images"):
        # Keep Chinese names readable, avoiding reserved characters and collisions.
        name = re.sub(r'[<>:"/\\|?*]', "_", name).strip(". ") or ("相册" if base == "images" else "文件夹")
        return Path(base) / f"{name}-{album_id[:8]}"

    @staticmethod
    def filenames(row):
        if row["is_file"]:
            return (row["id"] + ".bin",)
        return row["id"] + row["ext"], row["id"] + ".cover.jpg"

    def organize(self, row, destination, move):
        old = self.row_directory(row)
        for name in self.filenames(row):
            move(old / name, destination / name)
            # Older releases wrote directly under the two storage roots.
            if not row["is_file"]:
                move(Path(name), destination / name)

    def paths(self, row):
        key = row["id"]
        if row["sample"]:
            return EXAMPLES / (key + row["ext"]), EXAMPLES / (key + ".jpg")
        folder = self.row_directory(row)
        if row["is_file"]:
            return media_path(self.root, folder / self.filenames(row)[0]), None
        paths = []
        for name in self.filenames(row):
            path = media_path(self.root, folder / name)
            paths.append(path if path.exists() else media_path(self.root, Path(name)))
        return tuple(paths)

    def remove(self, row, roots):
        # Stage each file on its own filesystem before committing the catalog change.
        staged = []
        try:
            with self.db:
                self.db.execute("DELETE FROM media WHERE id=?", (row["id"],))
                if row["sample"]:
                    return True
                folder = self.row_directory(row)
                for root in roots:
                    for name in self.filenames(row):
                        candidates = [folder / name] if row["is_file"] else [folder / name, Path(name)]
                        for relative in candidates:
                            path = media_path(root, relative)
                            try:
                                path.stat()
                            except FileNotFoundError:
                                continue
                            if not path.is_file():
                                raise OSError("文件类型异常")
                            temp = path.with_name(f".{name}.{uuid.uuid4().hex}.deleting")
                            path.rename(temp)
                            staged.append((path, temp))
        except BaseException:
            for path, temp in reversed(staged):
                try:
                    temp.rename(path)
                except OSError:
                    logging.exception("恢复删除失败的文件时出错 %s", temp)
            raise
        cleaned = True
        for _, temp in staged:
            try:
                temp.unlink(missing_ok=True)
            except OSError:
                logging.exception("无法清理待删除文件 %s", temp)
                cleaned = False
        return cleaned
