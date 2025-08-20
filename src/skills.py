from functools import wraps
from .selectors import *
import os

# Decorator: take a screenshot + log when a step fails

def screenshot_on_error(step_name):
    def deco(fn):
        @wraps(fn)
        def wrapper(self, *args, **kwargs):
            try:
                return fn(self, *args, **kwargs)
            except Exception as e:
                shot = self.br.screenshot(name_prefix=f"error_{step_name}")
                self.log.write(f"ERROR in {step_name}: {e}. Screenshot: {shot}")
                raise
        return wrapper
    return deco

class Skills:
    def __init__(self, browser, logger):
        self.br = browser
        self.log = logger
        self._did_export = False
        self.last_export_path = None  # <- remember last good path


    @screenshot_on_error("login_ats")
    def login_ats(self, url, username, password):
        # If already on dashboard (session cookie), skip login
        self.br.goto(url + "/dashboard")
        if self.br.exists(DASHBOARD_HEADER, timeout=800):
            self.log.write("Already logged in; skipping login.")
            return "Already logged in"

        self.log.write("Opening login page…")
        self.br.goto(url + "/login")
        self.br.wait_for(LOGIN_EMAIL)
        self.br.type(LOGIN_EMAIL, username)
        self.br.type(LOGIN_PASSWORD, password)
        self.br.click(LOGIN_SUBMIT)
        self.br.wait_for(DASHBOARD_HEADER)
        self.log.write("Logged in and reached dashboard.")
        return "Logged in"

    @screenshot_on_error("export_candidates_csv")
    def export_candidates_csv(self, month, year, download_name=None):
        # If we already exported once this run, hand back the same absolute path
        if self._did_export and self.last_export_path:
            self.log.write("Export already performed in this run; skipping.")
            return self.last_export_path

        self.log.write(f"Exporting candidates for {month} {year}…")
        self.br.wait_for(EXPORT_LINK)
        fname = download_name or f"candidates_{month}_{year}.csv"
        path = self.br.download_by_click(EXPORT_LINK, save_as=fname)

        # NEW: resolve to absolute path + remember it
        abs_path = os.path.abspath(path)
        self.last_export_path = abs_path
        self._did_export = True

        self.log.write(f"Downloaded: {abs_path}")
        return abs_path


    # Assertion helper: wait until specific text is visible (for agent/tool use)
    @screenshot_on_error("wait_for_text")
    def wait_for_text(self, text, timeout_ms=5000):
        sel = f"text={text}"
        self.br.wait_for(sel, timeout=timeout_ms)
        self.log.write(f"Confirmed text visible: {text}")
        return True