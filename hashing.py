import hashlib
from pathlib import Path

CHUNK_SIZE = 65536


def compute_hash(path: Path, algorithm: str = "sha256") -> str:
    hasher = hashlib.new(algorithm)
    with open(path, "rb") as f:
        while True:
            chunk = f.read(CHUNK_SIZE)
            if not chunk:
                break
            hasher.update(chunk)
    return hasher.hexdigest()


def quick_signature(path: Path) -> tuple[int, float]:
    """
    Размер и время модификации — на порядки дешевле полного хэша.
    Используется как быстрый фильтр: если размер и mtime не изменились,
    почти наверняка не изменился и файл, и можно пропустить дорогое хэширование.
    """
    stat = path.stat()
    return stat.st_size, stat.st_mtime
