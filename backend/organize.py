"""Offline, repeatable migration of legacy flat media files on both disks."""
from pathlib import Path

from .library import Library
from .storage import Storage


def organize(lib, storage):
    count = 0
    for row in lib.db.execute("SELECT * FROM media WHERE sample=0 AND is_file=0"):
        destination = lib.directory(row["ext"], row["album_id"], row["series"])
        with storage.moves() as move:
            for name in lib.filenames(row):
                count += move(Path(name), destination / name)
    return count


if __name__ == "__main__":
    storage = Storage.configured()
    if not (storage.primary / "library.db").is_file():
        raise SystemExit("未找到原数据库，请确认 HOME_DATA 和挂载路径。")
    library = Library(storage.primary)
    try:
        print(f"已整理 {organize(library, storage)} 个文件（含封面和已有备份）。")
    finally:
        library.db.close()
