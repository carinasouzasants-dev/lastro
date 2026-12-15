from pathlib import Path

from lastro.config import get_settings


def save_original(data: bytes, sha256: str) -> str:
    rel = f"{sha256[:2]}/{sha256}.bin"
    path = get_settings().upload_dir / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        tmp = path.with_suffix(".tmp")
        tmp.write_bytes(data)
        tmp.replace(path)
    return rel


def read_original(rel: str) -> bytes:
    return (get_settings().upload_dir / Path(rel)).read_bytes()
