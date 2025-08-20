from contextlib import contextmanager
from playwright.sync_api import sync_playwright
import os

class Browser:
    def __init__(self, headless=True, download_dir="outputs/downloads"):
        self.headless = headless
        self.download_dir = download_dir
        os.makedirs(download_dir, exist_ok=True)
        self._p = None
        self._browser = None
        self._context = None
        self.page = None

    def start(self):
        self._p = sync_playwright().start()
        self._browser = self._p.chromium.launch(headless=self.headless)
        self._context = self._browser.new_context(accept_downloads=True)
        self.page = self._context.new_page()
        return self
    
    # Quick selector existence check
    def exists(self, selector, timeout=1500, state="visible"):
        try:
            self.page.wait_for_selector(selector, timeout=timeout, state=state)
            return True
        except Exception:
            return False

    # Save a screenshot to downloads dir (or a given path)
    def screenshot(self, name_prefix="shot"):
        import os, time
        ts = time.strftime("%Y%m%d_%H%M%S")
        path = os.path.join(self.download_dir, f"{name_prefix}_{ts}.png")
        self.page.screenshot(path=path, full_page=True)
        return path


    def goto(self, url):
        self.page.goto(url, wait_until="domcontentloaded")

    def type(self, selector, text):
        self.page.fill(selector, text)

    def click(self, selector):
        self.page.wait_for_selector(selector, timeout=10000)
        self.page.click(selector)

    def wait_for(self, selector, timeout=10000):
        self.page.wait_for_selector(selector, timeout=timeout)

    def download_by_click(self, selector, save_as=None):
        with self.page.expect_download() as dl:
            self.page.click(selector)
        download = dl.value
        filename = save_as or download.suggested_filename
        target = os.path.join(self.download_dir, filename)
        download.save_as(target)
        return target

    def close(self):
        try:
            if self._context:
                self._context.close()
            if self._browser:
                self._browser.close()
        finally:
            if self._p:
                self._p.stop()

    @contextmanager
    def session(self):
        try:
            self.start()
            yield self
        finally:
            self.close()
