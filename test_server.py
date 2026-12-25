import io
import json
import tempfile
import threading
import unittest
import zipfile
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import quote
from urllib.request import Request, urlopen

from server import create_server


class ShareTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.server = create_server(Path(folder.name), port=0)
        self.addCleanup(self.server.server_close)
        thread = threading.Thread(target=self.server.serve_forever)
        thread.start()
        self.addCleanup(thread.join)
        self.addCleanup(self.server.shutdown)
        self.base = f"http://127.0.0.1:{self.server.server_port}{self.server.prefix}"

    def upload(self, name, data):
        with urlopen(Request(self.base + "upload?name=" + quote(name), data=data,
                             method="PUT"), timeout=5) as response:
            return response.status

    def test_short_link(self):
        self.assertRegex(self.server.prefix, r"^/[a-z]+/$")
        with urlopen(self.base) as response:
            self.assertEqual(response.status, 200)

    def test_transfer(self):
        name = "Fotoğraflar/örnek #1.bin"
        data = bytes(range(256)) * 5000
        self.assertEqual(self.upload(name, data), 201)
        with self.assertRaises(HTTPError) as error:
            self.upload(name, b"duplicate")
        self.assertEqual(error.exception.code, 409)
        with urlopen(self.base + "files") as response:
            self.assertEqual(json.load(response)["files"], [{"name": name, "size": len(data)}])
        with urlopen(self.base + "download?name=" + quote(name)) as response:
            self.assertEqual(response.read(), data)
        with urlopen(self.base + "backup.zip") as response:
            with zipfile.ZipFile(io.BytesIO(response.read())) as archive:
                self.assertEqual(archive.read(name), data)

    def test_folder_zip(self):
        folder = "Arşiv/Yaz & Kış"
        self.upload(folder + "/alt/video.bin", b"video")
        self.upload(folder + "2/other.bin", b"other")
        self.upload("root.txt", b"root")
        with urlopen(self.base + "backup.zip?folder=" + quote(folder)) as response:
            with zipfile.ZipFile(io.BytesIO(response.read())) as archive:
                self.assertEqual(archive.namelist(), ["alt/video.bin"])
                self.assertEqual(archive.read("alt/video.bin"), b"video")
        for name in ["..", ".incoming", "root.txt", "missing"]:
            with self.assertRaises(HTTPError) as error:
                urlopen(self.base + "backup.zip?folder=" + quote(name))
            self.assertEqual(error.exception.code, 404)

    def test_login(self):
        root = self.base.removesuffix(self.server.prefix) + "/"
        with urlopen(root) as response:
            page = response.read()
            self.assertEqual(page.count(b"<input"), 1)
            self.assertNotIn(self.server.prefix.encode(), page)
        with self.assertRaises(HTTPError) as error:
            urlopen(root + "invalidword/")
        self.assertEqual(error.exception.code, 403)

    def test_access(self):
        with self.assertRaises(HTTPError) as error:
            urlopen(self.base + "../wrong/files")
        self.assertEqual(error.exception.code, 404)
        for name in ["../outside", "C:/x", "CON.txt", ".incoming/test", "x:stream"]:
            with self.assertRaises(HTTPError) as error:
                self.upload(name, b"x")
            self.assertEqual(error.exception.code, 400)

    def test_resume(self):
        import receive
        import hashlib
        name = "Test/örnek.bin"
        self.upload(name, b"abcdef")
        with urlopen(self.base + "manifest") as response:
            item = json.load(response)[0]
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve() / "new"
            tag = '"' + item["version"] + '"'
            key = hashlib.sha256((str(root) + name + tag).encode()).hexdigest()
            (root.parent / (".lan-part-" + key)).write_bytes(b"abc")
            receive.receive(self.base, root, item)
            self.assertEqual((root / name).read_bytes(), b"abcdef")
        url = self.base + "download?name=" + quote(name)
        with urlopen(Request(url, headers={"Range": "bytes=1-3"})) as response:
            self.assertEqual(response.status, 206)
            self.assertEqual(response.read(), b"bcd")
        for headers, code in [({"Range": "bytes=6-"}, 416), ({"If-Match": '"old"'}, 412)]:
            with self.assertRaises(HTTPError) as error:
                urlopen(Request(url, headers=headers))
            self.assertEqual(error.exception.code, code)

    def test_flat_downloads(self):
        self.upload("A/x.txt", b"first")
        self.upload("B/x.txt", b"other")
        with urlopen(self.base + "files?flat=1") as response:
            files = json.load(response)["files"]
        self.assertNotEqual(files[0]["saveAs"], files[1]["saveAs"])
        for item in files:
            with urlopen(self.base + "download?name=" + quote(item["name"]) + "&unique=1") as response:
                self.assertIn(item["saveAs"], response.headers["Content-Disposition"])
                self.assertEqual(response.read(), (self.server.root / item["name"]).read_bytes())
