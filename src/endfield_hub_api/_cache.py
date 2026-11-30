"""Bounded cache for already rendered public PNGs and ZIP responses."""
from collections import OrderedDict
from os import replace
from pathlib import Path
from re import fullmatch
from tempfile import NamedTemporaryFile
from threading import Lock
from time import monotonic, time


PNG_HEADER = b'\x89PNG\r\n\x1a\n'
PNG_END = b'\x00\x00\x00\x00IEND\xaeB\x60\x82'
MEMORY_LIMIT = 32 * 1024 * 1024
DISK_LIMIT = 128 * 1024 * 1024
ENTRY_LIMIT = 128


class PublicPngCache:
    _namespace = 'endfield-png-v1'
    _extension = '.png'

    def __init__(self, ttl: int, directory: str | Path | None):
        self.ttl = ttl
        self.directory = Path(directory) / self._namespace if directory is not None else None
        self._images: OrderedDict[str, tuple[float, bytes]] = OrderedDict()
        self._size = 0
        self._lock = Lock()

    @staticmethod
    def _valid(data: bytes) -> bool:
        return data.startswith(PNG_HEADER) and data.endswith(PNG_END)

    def _remember(self, key: str, expires: float, data: bytes) -> None:
        if key in self._images:
            self._size -= len(self._images.pop(key)[1])
        self._images[key] = (expires, data)
        self._size += len(data)
        while self._size > MEMORY_LIMIT or len(self._images) > ENTRY_LIMIT:
            self._size -= len(self._images.popitem(last=False)[1][1])

    def get(self, key: str) -> bytes | None:
        if not self.ttl:
            return None
        with self._lock:
            now = monotonic()
            item = self._images.get(key)
            if item is not None:
                expires, data = item
                if expires > now:
                    self._images.move_to_end(key)
                    return data
                self._size -= len(self._images.pop(key)[1])
            if self.directory is None:
                return None
            file = self.directory / (key + self._extension)
            try:
                info = file.stat()
                age = time() - info.st_mtime
                if not 0 <= age < self.ttl or info.st_size > MEMORY_LIMIT:
                    return None
                with file.open('rb') as stream:
                    data = stream.read(MEMORY_LIMIT + 1)
                if len(data) != info.st_size or not self._valid(data):
                    return None
            except OSError:
                return None
            self._remember(key, now + self.ttl - age, data)
            return data

    def put(self, key: str, data: bytes) -> None:
        if not self.ttl or len(data) > MEMORY_LIMIT or not self._valid(data):
            return
        with self._lock:
            self._remember(key, monotonic() + self.ttl, data)
            if self.directory is not None:
                self._save(self.directory, key, data)

    def _save(self, directory: Path, key: str, data: bytes) -> None:
        temp = None
        try:
            directory.mkdir(parents=True, exist_ok=True)
            with NamedTemporaryFile(dir=directory, suffix='.tmp', delete=False) as stream:
                temp = Path(stream.name)
                stream.write(data)
            replace(temp, directory / (key + self._extension))
            self._prune(directory)
        except OSError:
            pass  # A read-only or full cache directory must not prevent delivery.
        finally:
            if temp is not None:
                try:
                    temp.unlink(missing_ok=True)
                except OSError:
                    pass

    def _prune(self, directory: Path) -> None:
        entries = []
        for file in directory.iterdir():
            if file.suffix == self._extension and fullmatch(r'[a-f0-9]{64}', file.stem):
                try:
                    entries.append((file.stat(), file))
                except FileNotFoundError:
                    pass
        cutoff = time() - self.ttl
        size = 0
        for position, (info, file) in enumerate(sorted(entries, key=lambda row: row[0].st_mtime, reverse=True)):
            size += info.st_size
            if position >= ENTRY_LIMIT or size > DISK_LIMIT or info.st_mtime <= cutoff:
                file.unlink(missing_ok=True)


class PublicArchiveCache(PublicPngCache):
    _namespace = 'endfield-zip-v1'
    _extension = '.zip'

    @staticmethod
    def _valid(data: bytes) -> bool:
        # The ZIP reader subsequently verifies the manifest, file names and CRCs.
        return data.startswith(b'PK\x03\x04')
