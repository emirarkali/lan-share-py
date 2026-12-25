"""Download a LAN Share tree directly, resuming interrupted files."""
import argparse
import json
import os
import hashlib
import time
from pathlib import Path, PureWindowsPath
from urllib.error import HTTPError
from urllib.parse import quote, urlsplit
from urllib.request import Request, urlopen


def receive(base, root, item):
    name = item["name"]
    parts = name.split("/")
    if any(not part or part in (".", "..") or "\\" in part or ":" in part
           or part.endswith((" ", ".")) or PureWindowsPath(part).is_reserved()
           for part in parts):
        raise ValueError("Geçersiz yol")
    target = root.joinpath(*parts)
    if not target.resolve().is_relative_to(root) or any(
        path.is_symlink() or getattr(path, "is_junction", lambda: False)()
        for path in (target, *target.parents) if path != root
    ):
        raise ValueError("Geçersiz hedef")
    target.parent.mkdir(parents=True, exist_ok=True)
    size = item["size"]
    tag = '"' + item["version"] + '"'
    url = base + "download?name=" + quote(name)
    # Keep partial files outside the destination tree.
    key = hashlib.sha256((str(root) + name + tag).encode()).hexdigest()
    partial = root.parent / (".lan-part-" + key)
    if partial.is_symlink():
        raise ValueError("Geçersiz geçici dosya")
    if target.exists():
        if not target.is_file() or target.stat().st_size != size:
            raise ValueError("Hedef zaten var, üzerine yazılmadı")
        print("Mevcut, boyut eşleşiyor:", name)
        return
    for attempt in range(4):
        offset = partial.stat().st_size if partial.exists() else 0
        if partial.exists() and offset == size:
            break
        headers = {"If-Match": tag}
        if offset:
            headers["Range"] = f"bytes={offset}-"
        try:
            with urlopen(Request(url, headers=headers), timeout=45) as response:
                if response.headers.get("ETag") != tag or response.status != (206 if offset else 200):
                    raise ValueError("Dosya değişti veya sunucu devam desteği vermiyor")
                if offset and response.headers.get("Content-Range") != f"bytes {offset}-{size-1}/{size}":
                    raise ValueError("Geçersiz indirme aralığı")
                with partial.open("ab") as out:
                    while offset < size:
                        chunk = response.read(min(1048576, size - offset))
                        if not chunk:
                            raise ConnectionError("Bağlantı kesildi")
                        out.write(chunk)
                        offset += len(chunk)
                        print(f"\r{name} {offset}/{size} bayt", end="", flush=True)
            break
        except HTTPError:
            raise
        except (ConnectionError, TimeoutError, OSError):
            if attempt == 3:
                raise
            time.sleep(2)
    if partial.stat().st_size != size:
        raise ValueError("Boyut uyuşmuyor")
    if os.name == "nt":
        partial.rename(target)
    else:
        os.link(partial, target)
        partial.unlink()
    print("\nKaydedildi:", name)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("url", help="Terminaldeki kelimeli bağlantı")
    parser.add_argument("destination", type=Path)
    parser.add_argument("--folder", help="Örnek: ÇEKİMLER/avrupa tur")
    args = parser.parse_args()
    base = args.url.rstrip("/") + "/"
    if urlsplit(base).scheme != "http" or not urlsplit(base).path.strip("/").isalpha():
        parser.error("Tam kelimeli HTTP bağlantısını girin")
    root = args.destination.resolve()
    root.mkdir(parents=True, exist_ok=True)
    with urlopen(base + "manifest", timeout=60) as response:
        files = json.load(response)
    selected = [f for f in files if not args.folder or f["name"].startswith(args.folder.rstrip("/") + "/")]
    if not selected:
        parser.error("Dosya bulunamadı")
    failures = 0
    for item in selected:
        try:
            receive(base, root, item)
        except (OSError, ValueError) as error:
            failures += 1
            print(item["name"], error)
    if failures:
        raise SystemExit(f"{failures} dosya alınamadı. Aynı komutu tekrar çalıştırın.")


if __name__ == "__main__":
    main()
