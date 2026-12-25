from collections import Counter
import hashlib
import socket
import time
import math
from ipaddress import IPv4Address, IPv4Network
from pathlib import PureWindowsPath
import argparse
import errno
import json
import os
import shutil
import tempfile
import zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, quote, urlsplit

from access import AttemptLimit, new_token


BUFFER_SIZE = 1024 * 1024
LOGIN = Path(__file__).with_name("login.html").read_bytes()
PAGE = Path(__file__).with_name("index.html").read_bytes()


def unique_name(name):
    path = Path(name)
    suffix = hashlib.sha256(name.encode()).hexdigest()[:12]
    return f"{path.stem}-{suffix}{path.suffix}"


def version(stat):
    identity = (stat.st_dev, stat.st_ino, stat.st_size, stat.st_mtime_ns, stat.st_ctime_ns)
    return hashlib.sha256(str(identity).encode()).hexdigest()


def format_eta(seconds):
    hours, remainder = divmod(math.ceil(seconds), 3600)
    minutes, seconds = divmod(remainder, 60)
    return f"{hours:02d}:{minutes:02d}:{seconds:02d}"


def portable(part):
    return (not PureWindowsPath(part).is_reserved()
            and not part.endswith((" ", "."))
            and not any(c in part for c in '<>:"|?*')
            and not any(ord(c) < 32 for c in part))


def linked(path):
    return path.is_symlink() or getattr(path, "is_junction", lambda: False)()


class ShareHandler(BaseHTTPRequestHandler):
    server_version = "LAN-Backup"

    def log_request(self, code="-", size="-"):
        self.log_message("%s %s", self.command, code)

    def end_headers(self):
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Content-Type-Options", "nosniff")
        super().end_headers()

    def route(self):
        url = urlsplit(self.path)
        prefix = self.server.prefix
        valid = url.path.startswith(prefix)
        if not self.server.attempts.allow(self.client_address[0], valid):
            self.send_error(429)
            return None, {}
        if not valid:
            if self.command == "GET" and url.path.count("/") == 2 and url.path.endswith("/"):
                self.send_bytes(LOGIN, "text/html; charset=utf-8", 403)
            else:
                self.send_error(404)
            return None, {}
        return url.path[len(prefix):], parse_qs(url.query)

    def file_path(self, name):
        parts = name.split("/")
        if any(not part or part in (".", "..") or part.lower() == ".incoming" or not portable(part) or "\\" in part or
               any(ord(char) < 32 for char in part) for part in parts):
            raise ValueError("Geçersiz dosya yolu.")
        root = self.server.root
        path = root.joinpath(*parts)
        if not path.resolve().is_relative_to(root) or any(
            linked(parent) for parent in (path, *path.parents) if parent != root
        ):
            raise ValueError("Geçersiz dosya yolu.")
        return path

    def entries(self, root=None):
        root = root or self.server.root
        for dirname, directories, files in os.walk(root):
            directories[:] = sorted(
                name for name in directories if name.lower() != ".incoming" and portable(name) and
                not linked(Path(dirname) / name)
            )
            for name in sorted(files):
                path = Path(dirname) / name
                if portable(name) and path.is_file() and not linked(path):
                    try:
                        yield path, path.stat().st_size
                    except FileNotFoundError:
                        continue

    def send_bytes(self, data, content_type, status=200):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def send_json(self, payload, status=200):
        self.send_bytes(json.dumps(payload, ensure_ascii=False).encode(),
                        "application/json; charset=utf-8", status)

    def do_GET(self):
        if urlsplit(self.path).path == "/":
            self.send_bytes(LOGIN, "text/html; charset=utf-8")
            return
        route, query = self.route()
        if route is None:
            return
        if route == "":
            self.send_bytes(PAGE, "text/html; charset=utf-8")
        elif route == "files":
            files = [{"name": path.relative_to(self.server.root).as_posix(), "size": size}
                     for path, size in self.entries()]
            if "flat" in query:
                counts = Counter(Path(f["name"]).name.casefold() for f in files)
                for item in files:
                    name = Path(item["name"]).name
                    item["saveAs"] = unique_name(item["name"]) if counts[name.casefold()] > 1 else name
            self.send_json({"files": files, "free": shutil.disk_usage(self.server.root).free})
        elif route == "manifest":
            files = []
            for path, _ in self.entries():
                stat = path.stat()
                files.append({"name": path.relative_to(self.server.root).as_posix(),
                              "size": stat.st_size, "version": version(stat)})
            self.send_json(files)
        elif route == "download":
            try:
                path = self.file_path(query.get("name", [""])[0])
                if not path.is_file():
                    raise FileNotFoundError
                with path.open("rb") as file:
                    stat = os.fstat(file.fileno())
                    size = stat.st_size
                    tag = '"' + version(stat) + '"'
                    if self.headers.get("If-Match", tag) != tag:
                        self.send_error(412)
                        return
                    start, end = 0, size - 1
                    requested = self.headers.get("Range")
                    if requested and self.headers.get("If-Range", tag) == tag:
                        try:
                            if not requested.startswith("bytes="):
                                raise ValueError
                            first, last = requested[6:].split("-", 1)
                            if first:
                                start = int(first)
                                if last:
                                    end = min(end, int(last))
                            else:
                                start = max(0, size - int(last))
                            if not 0 <= start <= end:
                                raise ValueError
                        except ValueError:
                            self.send_response(416)
                            self.send_header("Content-Range", f"bytes */{size}")
                            self.end_headers()
                            return
                        self.send_response(206)
                        self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
                    else:
                        self.send_response(200)
                    self.send_header("Accept-Ranges", "bytes")
                    self.send_header("ETag", tag)
                    self.send_header("Content-Type", "application/octet-stream")
                    filename = unique_name(path.relative_to(self.server.root).as_posix()) if "unique" in query else path.name
                    self.send_header("Content-Disposition", "attachment; filename*=UTF-8''" + quote(filename, safe=""))
                    remaining = end - start + 1
                    self.send_header("Content-Length", str(remaining))
                    self.end_headers()
                    file.seek(start)
                    while remaining:
                        chunk = file.read(min(remaining, BUFFER_SIZE))
                        if not chunk:
                            break
                        self.wfile.write(chunk)
                        remaining -= len(chunk)
            except (ValueError, FileNotFoundError):
                self.send_error(404)
            except ConnectionError:
                pass
        elif route == "backup.zip":
            folder = self.server.root
            filename = "backup.zip"
            if "folder" in query:
                try:
                    folder = self.file_path(query["folder"][0])
                    if not folder.is_dir():
                        raise FileNotFoundError
                except (ValueError, OSError):
                    self.send_error(404)
                    return
                filename = folder.name + ".zip"
            files = [path for path, _ in self.entries(folder)]
            self.send_response(200)
            self.send_header("Content-Type", "application/zip")
            self.send_header("Content-Disposition", "attachment; filename*=UTF-8''" + quote(filename, safe=""))
            self.send_header("Connection", "close")
            self.end_headers()
            try:
                with zipfile.ZipFile(self.wfile, "w", compression=zipfile.ZIP_STORED,
                                     allowZip64=True, strict_timestamps=False) as archive:
                    for path in files:
                        archive.write(path, path.relative_to(folder).as_posix())
            except ConnectionError:
                pass
        else:
            self.send_error(404)

    def do_PUT(self):
        route, query = self.route()
        if route != "upload":
            if route is not None:
                self.send_error(404)
            return
        tmp = None
        try:
            name = query.get("name", [""])[0]
            path = self.file_path(name)
            size = int(self.headers.get("Content-Length", "-1"))
            if size < 0:
                raise ValueError("Geçersiz dosya boyutu.")
            if path.exists():
                self.send_json({"error": "Bu isimde bir dosya zaten var."}, 409)
                return
            if size > shutil.disk_usage(self.server.root).free:
                self.send_json({"error": "Yeterli disk alanı yok."}, 507)
                return
            modified = query.get("modified", [None])[0]
            if modified is not None:
                modified = int(modified) / 1000
            path.parent.mkdir(parents=True, exist_ok=True)
            with tempfile.NamedTemporaryFile(dir=self.server.incoming, delete=False) as output:
                tmp = Path(output.name)
                remaining = size
                started = last_report = time.monotonic()
                while remaining:
                    data = self.rfile.read(min(remaining, BUFFER_SIZE))
                    if not data:
                        raise ConnectionError("Aktarım yarıda kesildi.")
                    output.write(data)
                    remaining -= len(data)
                    now = time.monotonic()
                    if now - last_report >= 2:
                        received = size - remaining
                        rate = received / (now - started)
                        self.log_message(
                            "%s %.1f%% | %.1f / %.1f MiB | %.1f MiB/s | Tahmini kalan: %s",
                            name, received * 100 / size, received / 1048576,
                            size / 1048576, rate / 1048576, format_eta(remaining / rate),
                        )
                        last_report = now
                output.flush()
                os.fsync(output.fileno())
            if modified is not None:
                os.utime(tmp, (modified, modified))
            if os.name == "nt":
                # Windows rename refuses to replace an existing destination.
                tmp.rename(path)
            else:
                os.link(tmp, path)
            self.send_json({"name": name, "size": size}, 201)
        except FileExistsError:
            self.send_json({"error": "Bu isimde bir dosya zaten var."}, 409)
        except (ValueError, OverflowError) as error:
            self.send_json({"error": str(error)}, 400)
        except ConnectionError:
            pass
        except OSError as error:
            message = "Yeterli disk alanı yok." if error.errno == errno.ENOSPC else "Dosya kaydedilemedi."
            self.send_json({"error": message}, 507 if error.errno == errno.ENOSPC else 500)
        finally:
            if tmp is not None:
                tmp.unlink(missing_ok=True)


def create_server(root, host="127.0.0.1", port=8000):
    root = root.expanduser().resolve()
    root.mkdir(parents=True, exist_ok=True)
    incoming = root / ".incoming"
    if linked(incoming):
        raise ValueError("Invalid staging directory")
    incoming.mkdir(mode=0o700, exist_ok=True)
    server = ThreadingHTTPServer((host, port), ShareHandler)
    server.root = root
    server.incoming = incoming
    server.attempts = AttemptLimit()
    server.prefix = "/" + new_token() + "/"
    return server


LAN_NETWORKS = tuple(IPv4Network(cidr) for cidr in (
    "10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16"
))


def detect_host():
    # UDP connect asks the OS for a route without sending a packet.
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
            probe.connect(("192.0.2.1", 80))
            address = probe.getsockname()[0]
            if any(IPv4Address(address) in network for network in LAN_NETWORKS):
                return address
    except OSError:
        pass
    try:
        addresses = socket.gethostbyname_ex(socket.gethostname())[2]
        for address in addresses:
            if any(IPv4Address(address) in network for network in LAN_NETWORKS):
                return address
    except OSError:
        pass
    return "127.0.0.1"


def main():
    parser = argparse.ArgumentParser(description="Share a folder over a trusted network")
    parser.add_argument("--root", type=Path, default=Path.home() / "LAN-Share")
    parser.add_argument("--host", help="Override automatic LAN IPv4 selection")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()
    selected = args.host or detect_host()
    if not args.host and selected == "127.0.0.1":
        print("LAN IPv4 bulunamadı. Yalnızca bu bilgisayardan erişilebilir.")
    with create_server(args.root, selected, args.port) as server:
        host, port = server.server_address
        print("Folder:", server.root)
        print(f"http://{host}:{port}/")
        print("Erişim kelimesi:", server.prefix.strip("/"))
        print(f"http://{host}:{port}{server.prefix}", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
