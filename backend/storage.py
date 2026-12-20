"""Paired media storage. Only the primary directory contains the live SQLite library."""
import asyncio
import logging
import os
import shutil
from contextlib import contextmanager
from pathlib import Path


def media_path(root, relative):
    """Reject links in managed subdirectories before reading, writing or moving files."""
    if relative.is_absolute() or ".." in relative.parts:
        raise ValueError("无效的媒体路径")
    path = root
    for part in relative.parts:
        path = path / part
        if path.is_symlink():
            raise OSError("媒体路径中不能包含符号链接")
    return path


class Storage:
    @classmethod
    def configured(cls, root=None, backup=None):
        from .admin import DATA
        root = Path(root or os.getenv("HOME_DATA") or DATA).resolve()
        default = "backup" if root.name == "data" else root.name + "-backup"
        return cls(root, Path(backup or os.getenv("HOME_BACKUP") or root.with_name(default)))

    def __init__(self, primary: Path, backup: Path):
        self.primary = primary.resolve()
        self.backup = backup.resolve()
        if self.primary.is_relative_to(self.backup) or self.backup.is_relative_to(self.primary):
            raise ValueError("HOME_DATA 和 HOME_BACKUP 必须是两个独立目录，不能相同或互相包含")
        self.primary.mkdir(parents=True, exist_ok=True)
        self.backup.mkdir(mode=0o750, parents=True, exist_ok=True)
        # Two different container paths can be bind mounts of the very same directory.
        if self.primary.samefile(self.backup):
            raise ValueError("HOME_DATA 和 HOME_BACKUP 不能挂载同一个目录")
        self.identities = {path: path.stat() for path in (self.primary, self.backup)}

    def check(self, directory):
        # Never recreate a disappeared mount or silently write to the disk underneath it.
        if not os.path.samestat(directory.stat(), self.identities[directory]):
            raise OSError("存储目录已更换，请检查挂载后重启")

    @contextmanager
    def moves(self):
        """Rename within each disk, undoing moves if either disk or the DB fails."""
        moved = []

        def move(old, new):
            if old == new:
                return 0
            before = len(moved)
            for root in (self.primary, self.backup):
                self.check(root)
                source = media_path(root, old)
                if not source.exists():
                    continue  # Legacy files may have no backup.
                target = media_path(root, new)
                if target.exists():
                    raise FileExistsError(target)
                target.parent.mkdir(parents=True, exist_ok=True)
                source.rename(target)
                moved.append((source, target))
            return len(moved) - before

        try:
            yield move
        except BaseException:
            for source, target in reversed(moved):
                try:
                    target.rename(source)
                except OSError:
                    logging.exception("还原媒体路径失败 %s", source)
            raise
        else:
            # Leave folders containing retained backups or active uploads untouched.
            for folder in {src.parent for src, _ in moved if src.parent.parent.name in ("images", "files")}:
                if folder not in self.identities:
                    try:
                        folder.rmdir()
                    except OSError:
                        pass

    def overview(self):
        def describe(directory, host_var):
            info = {"path": os.getenv(host_var) or str(directory), "writable": False}
            try:
                self.check(directory)
                info.update(shutil.disk_usage(directory)._asdict())
                info["writable"] = os.access(directory, os.W_OK | os.X_OK) and info["free"] > 0
            except OSError:
                pass
            return info

        return {"disk": describe(self.primary, "HOME_DATA_HOST"),
                "backupDisk": describe(self.backup, "HOME_BACKUP_HOST")}


class Upload:
    """Track only files created by this request, including partially written copies."""
    def __init__(self, storage, original, cover):
        self.storage = storage
        self.original = original
        self.cover = cover
        self.backup = storage.backup / original.relative_to(storage.primary)
        self.partial = self.backup.with_name(original.name + ".part")
        self.owned = []

    def create(self, path):
        output = path.open("xb")
        self.owned.append(path)
        return output

    async def receive(self, stream):
        self.storage.check(self.storage.primary)
        self.storage.check(self.storage.backup)
        for root, path in ((self.storage.primary, self.original), (self.storage.backup, self.backup)):
            media_path(root, path.relative_to(root)).parent.mkdir(parents=True, exist_ok=True)
        with self.create(self.original) as primary, self.create(self.partial) as backup:
            def write(chunk):
                primary.write(chunk)
                backup.write(chunk)

            async for chunk in stream.iter_chunked(512 * 1024):
                await asyncio.to_thread(write, chunk)
            await asyncio.to_thread(sync, primary, backup)
        return self.original.stat().st_size

    def finish(self, size):
        self.storage.check(self.storage.primary)
        self.storage.check(self.storage.backup)
        if self.partial.stat().st_size != size:
            raise OSError("备份文件大小不符")
        if self.cover is not None:
            with self.cover.open("rb") as source, self.create(self.backup.parent / self.cover.name) as dest:
                shutil.copyfileobj(source, dest)
                sync(dest)
        if self.backup.exists():
            raise FileExistsError(self.backup)
        self.partial.rename(self.backup)
        self.owned.append(self.backup)

    def rollback(self):
        for path in reversed(self.owned):
            try:
                path.unlink(missing_ok=True)
            except OSError:
                logging.exception("清理未完成的上传失败，需检查存储目录 %s", path)


def sync(*outputs):
    for output in outputs:
        output.flush()
        os.fsync(output.fileno())
