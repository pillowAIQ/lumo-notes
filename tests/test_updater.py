import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
import hashlib
import io
import json
from pathlib import Path
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import memo_app
from PySide6.QtCore import QCoreApplication, QEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
from memo_app import updater as u

app = QApplication.instance() or QApplication([])
CURRENT_VERSION = "0.4.0"
UPDATE_VERSION = "0.5.0"


def metadata(version=UPDATE_VERSION, payload=b"installer"):
    name = f"Lumo-{version}-windows-x64-setup.exe"
    return {"tag_name": f"v{version}", "body": "<b>plain release text</b>", "assets": [{
        "name": name, "size": len(payload), "digest": "sha256:" + hashlib.sha256(payload).hexdigest(),
        "browser_download_url": f"https://github.com/{u.REPOSITORY}/releases/download/v{version}/{name}"}]}


class Response(io.BytesIO):
    def __init__(self, data, url, length=None):
        super().__init__(data); self.url = url
        self.headers = {} if length is None else {"Content-Length": str(length)}
    def geturl(self):
        return self.url


class UpdateTests(unittest.TestCase):
    def test_versions_and_stable_policy(self):
        self.assertGreater(u.version_tuple("0.10.0"), u.version_tuple("0.9.0"))
        self.assertIsNone(u.parse_release(metadata(CURRENT_VERSION), CURRENT_VERSION))
        self.assertIsNone(u.parse_release(metadata("0.2.0"), CURRENT_VERSION))
        m = metadata(); m["prerelease"] = True
        self.assertIsNone(u.parse_release(m, CURRENT_VERSION))
        for bad in ("v0.4.0-beta", "../../x", None, "0.04.0"):
            with self.assertRaises(u.UpdateError): u.version_tuple(bad)

    def test_reject_untrusted_metadata_and_missing_assets(self):
        for field, value in (("digest", ""), ("size", -1), ("size", True),
                             ("browser_download_url", "https://evil.test/setup.exe")):
            m = metadata(); m["assets"][0][field] = value
            with self.assertRaises(u.UpdateError): u.parse_release(m, CURRENT_VERSION)
        m = metadata(); m["assets"] = []
        with self.assertRaisesRegex(u.UpdateError, "尚未上传"): u.parse_release(m, CURRENT_VERSION)

    def test_reject_redirects_and_http(self):
        for url in ("http://github.com/x", "https://github.com.evil.test/x",
                    "https://user@github.com/x", "https://github.com:444/x"):
            with self.assertRaises(u.UpdateError): u.trusted_url(url)
        with self.assertRaises(u.UpdateError):
            u.TrustedRedirect().redirect_request(None, None, 302, "", {}, "https://evil.test/x")

    def test_download_and_reverify(self):
        payload = b"installer"
        release = u.parse_release(metadata(payload=payload), CURRENT_VERSION)
        with tempfile.TemporaryDirectory() as temp:
            opener = lambda req, **kw: Response(payload, release.url, len(payload))
            path = u.download_installer(release, temp, threading.Event(), opener=opener)
            self.assertEqual(path.read_bytes(), payload)
            path.write_bytes(b"tampered!")
            with patch.object(u, "installable_runtime", return_value=True), patch.object(u.subprocess, "Popen") as launch:
                with self.assertRaises(u.UpdateError): u.launch_installer(path, release)
                launch.assert_not_called()

    def test_failures_and_cancellation_remove_partials(self):
        release = u.parse_release(metadata(), CURRENT_VERSION)
        with tempfile.TemporaryDirectory() as temp:
            sentinel = Path(temp) / "keep.txt"; sentinel.write_text("keep")
            for payload in (b"wronghash", b"short", b"x" * 100):
                with self.assertRaises(u.UpdateError):
                    u.download_installer(release, temp, threading.Event(),
                        opener=lambda req, **kw: Response(payload, release.url))
                self.assertEqual(list(Path(temp).glob("*.part")), [])
            event = threading.Event(); event.set()
            with self.assertRaises(u.Cancelled): u.download_installer(release, temp, event)
            self.assertEqual(sentinel.read_text(), "keep")

    def test_source_cannot_launch_installer(self):
        with patch.object(u, "installable_runtime", return_value=False), patch.object(u.subprocess, "Popen") as launch:
            release = u.parse_release(metadata(), CURRENT_VERSION)
            with self.assertRaises(u.UpdateError): u.launch_installer(Path("anything.exe"), release)
            launch.assert_not_called()

    def test_rate_limited_api_falls_back_to_release_page(self):
        payload = b"installer"
        tag = f"v{UPDATE_VERSION}"
        name = f"Lumo-{UPDATE_VERSION}-windows-x64-setup.exe"
        base = f"https://github.com/{u.REPOSITORY}/releases/download/{tag}/"
        asset_host = "https://release-assets.githubusercontent.com/x"

        def site(sums=None, latest_tag=tag, page_code=None, api_code=403):
            sums = sums if sums is not None else f"{hashlib.sha256(payload).hexdigest()}  {name}\n"
            seen = []
            def opener(request, **kw):
                url, method = request.full_url, request.get_method()
                seen.append((method, url))
                if url == u.API_URL:
                    raise u.urllib.error.HTTPError(url, api_code, "rate limit exceeded", {}, None)
                if page_code:
                    raise u.urllib.error.HTTPError(url, page_code, "rate limit exceeded", {}, None)
                if url == u.RELEASES_URL and method == "HEAD":
                    return Response(b"", f"https://github.com/{u.REPOSITORY}/releases/tag/{latest_tag}")
                if url == base + "SHA256SUMS.txt" and method == "GET":
                    return Response(sums.encode(), asset_host)
                if url == base + name and method == "HEAD":
                    return Response(b"", asset_host, len(payload))
                raise AssertionError(f"unexpected {method} {url}")
            return opener, seen

        opener, seen = site()
        release = u.check_release(CURRENT_VERSION, opener)
        self.assertEqual((release.version, release.name, release.size, release.sha256, release.url),
                         (UPDATE_VERSION, name, len(payload), hashlib.sha256(payload).hexdigest(), base + name))
        self.assertIn(u.RELEASES_URL, release.notes)
        with tempfile.TemporaryDirectory() as temp:
            path = u.download_installer(release, temp, threading.Event(),
                                        opener=lambda req, **kw: Response(payload, asset_host, len(payload)))
            self.assertEqual(path.read_bytes(), payload)

        self.assertIsNone(u.check_release(UPDATE_VERSION, site()[0]))
        with self.assertRaisesRegex(u.UpdateError, "缺少安装包校验值"):
            u.check_release(CURRENT_VERSION, site(sums="garbage\n")[0])
        with self.assertRaisesRegex(u.UpdateError, "发布页地址异常"):
            u.check_release(CURRENT_VERSION, site(latest_tag="v1.0.0-evil")[0])
        with self.assertRaisesRegex(u.UpdateError, "打开发布页"):
            u.check_release(CURRENT_VERSION, site(page_code=429)[0])
        with self.assertRaises(u.urllib.error.HTTPError):  # 非限流错误不兜底
            u.check_release(CURRENT_VERSION, site(api_code=500)[0])

    def test_panel_links_release_page(self):
        with patch.object(u.QDesktopServices, "openUrl") as open_url:
            panel = u.UpdatePanel()
            panel.page_button.click()
            open_url.assert_called_once_with(u.QUrl(u.RELEASES_URL))
            panel.deleteLater()

    def test_close_panel_during_check(self):
        gate = threading.Event()
        def opener(request, **kw):
            gate.wait(2)
            return Response(json.dumps(metadata()).encode(), u.API_URL)
        with tempfile.TemporaryDirectory() as temp:
            service = u.UpdateManager(app, cache=temp, opener=opener)
            with (
                patch.object(u.theme, "APP_VERSION", CURRENT_VERSION),
                patch.object(u, "manager", return_value=service),
            ):
                panel = u.UpdatePanel(); panel.show(); service.check()
                panel.close(); panel.deleteLater()
                QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
                gate.set()
                for _ in range(100):
                    QTest.qWait(10)
                    if not service.busy: break
                self.assertFalse(service.busy)
                self.assertEqual(service.release.version, UPDATE_VERSION)
            service.shutdown(); service.deleteLater()


if __name__ == "__main__": unittest.main()
