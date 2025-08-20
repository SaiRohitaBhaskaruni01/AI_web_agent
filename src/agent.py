import os, yaml, sys
from dotenv import load_dotenv
from .browser import Browser
from .skills import Skills
from .io_utils import Logger, normalize_csv

load_dotenv()

REQUIRED_TOP_LEVEL_KEYS = ["site_url", "username", "password", "download_dir", "headless", "llm_model", "export"]
REQUIRED_EXPORT_KEYS = ["month", "year"]

def _load_yaml(path: str) -> dict:
    try:
        with open(path, "r") as f:
            data = yaml.safe_load(f) or {}   # <-- avoid None
            if not isinstance(data, dict):
                raise ValueError("YAML root must be a mapping/object.")
            return data
    except FileNotFoundError:
        raise FileNotFoundError(f"Config file not found: {path}")
    except Exception as e:
        raise RuntimeError(f"Failed to parse YAML at {path}: {e}")

def _validate_config(cfg: dict, path: str):
    missing = [k for k in REQUIRED_TOP_LEVEL_KEYS if k not in cfg]
    if missing:
        raise KeyError(f"Missing keys in {path}: {missing}")
    if not isinstance(cfg.get("export"), dict):
        raise KeyError(f"`export` must be a mapping in {path}")
    miss_export = [k for k in REQUIRED_EXPORT_KEYS if k not in cfg["export"]]
    if miss_export:
        raise KeyError(f"Missing keys under `export` in {path}: {miss_export}")

class Agent:
    def __init__(self, config_path="config/settings.yaml"):
        self.config_path = config_path
        self.cfg = _load_yaml(config_path)
        _validate_config(self.cfg, config_path)
        self.logger = Logger()

    def _cfg(self, key, default=None):
        # allow env override (e.g., SITE_URL overrides site_url)
        env_key = key.upper()
        if env_key in os.environ:
            return os.environ[env_key]
        return self.cfg.get(key, default)

    def run(self, goal_text: str):
        # read config
        site_url = self._cfg("site_url")
        username = self._cfg("username")
        password = self._cfg("password")
        headless = bool(self._cfg("headless", True))
        download_dir = self._cfg("download_dir", "outputs/downloads")
        month = self.cfg["export"]["month"]
        year = self.cfg["export"]["year"]

        # log goal
        self.logger.write(f"Goal: {goal_text}")

        os.makedirs(download_dir, exist_ok=True)

        # run scripted flow
        with Browser(headless=headless, download_dir=download_dir).session() as br:
            skills = Skills(br, self.logger)
            skills.login_ats(site_url, username, password)
            csv_path = skills.export_candidates_csv(month, year, download_name=f"candidates_{month}_{year}.csv")
            clean_path = normalize_csv(csv_path)
            self.logger.write(f"Normalized CSV written to: {clean_path}")

        self.logger.write(f"Run complete. Log saved at {self.logger.pathstr()}")
