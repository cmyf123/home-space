"""Paired media storage. Only the primary directory contains the live SQLite library."""
import asyncio
import logging
import os
import shutil
from pathlib import Path


class Storage:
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
        self.backup = storage.backup / original.name
        self.partial = storage.backup / (original.name + ".part")
        self.owned = []

    def create(self, path):
        output = path.open("xb")
        self.owned.append(path)
        return output

    async def receive(self, stream):
        self.storage.check(self.storage.primary)
        self.storage.check(self.storage.backup)
        with self.create(self.original) as primary, self.create(self.partial) as backup:
            def write(chunk):
                primary.write(chunk)
                backup.write(chunk)

            async for chunk in stream.iter_chunked(512 * 1024):
                await asyncio.to_thread(write, chunk)
            await asyncio.to_thread(sync, primary, backup)
        return self.original.stat().st_size

    def mirror_cover(self, size):
        self.storage.check(self.storage.primary)
        self.storage.check(self.storage.backup)
        if self.partial.stat().st_size != size:
            raise OSError("备份文件大小不符")
        with self.cover.open("rb") as source, self.create(self.storage.backup / self.cover.name) as dest:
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
