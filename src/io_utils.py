import os, time
from datetime import datetime
import pandas as pd

LOG_DIR = "outputs/logs"
os.makedirs(LOG_DIR, exist_ok=True)

def run_log_path():
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    return os.path.join(LOG_DIR, f"run_{ts}.log")

class Logger:
    def __init__(self, path=None):
        self.path = path or run_log_path()

    def write(self, msg):
        line = f"[{time.strftime('%H:%M:%S')}] {msg}\n"
        print(line, end="")
        with open(self.path, "a") as f:
            f.write(line)

    def pathstr(self):
        return self.path

def normalize_csv(path_in, path_out=None):
    df = pd.read_csv(path_in)
    if "email" in df.columns:
        df["email"] = df["email"].str.strip().str.lower()
    out = path_out or path_in
    df.to_csv(out, index=False)
    return out
