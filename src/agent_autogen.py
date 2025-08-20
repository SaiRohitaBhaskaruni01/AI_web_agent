import os, json, time, yaml
from dotenv import load_dotenv
from autogen import AssistantAgent, UserProxyAgent
from .browser import Browser
from .skills import Skills
from .io_utils import Logger, normalize_csv

load_dotenv()

PLANNER_SYSTEM_PROMPT = (
    "You are the Planner. Use these tools: "
    "login(url, username, password), wait_for_text(text, timeout_ms), "
    "export_candidates(month, year, download_name). "
    "Do exactly: (1) login, (2) wait_for_text('Dashboard'), (3) export once, "
    "(4) reply ONLY with the absolute local file path to the CSV and STOP."
)

def _is_done(msg: str) -> bool:
    if not isinstance(msg, str):
        return False
    msg = msg.strip()
    return msg.endswith(".csv") or "outputs/downloads" in msg

class AutoGenRunner:
    def __init__(self, config_path: str = "config/settings.yaml"):
        with open(config_path, "r") as f:
            self.cfg = yaml.safe_load(f)
        self.logger = Logger()
        self.model = os.getenv("LLM_MODEL", self.cfg.get("llm_model", "llama3.2:3b"))
        self.base_url = os.getenv("OLLAMA_BASE", "http://127.0.0.1:11434")

        # AutoGen LLM config (Ollama via OpenAI-compatible /v1)
        self.llm_config = {
            "config_list": [
                {
                    "model": self.model,
                    "api_key": "ollama",            # placeholder for local
                    "base_url": f"{self.base_url}/v1",
                }
            ],
            "temperature": 0.2,
        }

    def run(self, goal: str):
        site_url = self.cfg["site_url"]
        username = self.cfg["username"]
        password = self.cfg["password"]
        month = self.cfg["export"]["month"]
        year = self.cfg["export"]["year"]
        headless = self.cfg.get("headless", True)
        dl_dir = self.cfg.get("download_dir", "outputs/downloads")
        os.makedirs(dl_dir, exist_ok=True)

        self.logger.write(f"AG Goal: {goal}")

        planner = AssistantAgent(
            name="planner",
            system_message=PLANNER_SYSTEM_PROMPT,
            llm_config=self.llm_config,
            is_termination_msg=_is_done,
        )

        operator = UserProxyAgent(
            name="operator",
            human_input_mode="NEVER",
            code_execution_config={"use_docker": False},
            is_termination_msg=_is_done,
        )

        with Browser(headless=headless, download_dir=dl_dir).session() as br:
            skills = Skills(br, self.logger)

            # Bound tools
            def tool_login(url: str, username: str, password: str) -> str:
                return skills.login_ats(url, username, password)

            def tool_wait_for_text(text: str, timeout_ms: int = 5000) -> str:
                skills.wait_for_text(text, timeout_ms)
                return f"text visible: {text}"

            def tool_export_candidates(month: str, year: int, download_name: str | None = None) -> str:
                return skills.export_candidates_csv(month, int(year), download_name)

            operator.register_for_execution(name="login")(tool_login)
            operator.register_for_execution(name="wait_for_text")(tool_wait_for_text)
            operator.register_for_execution(name="export_candidates")(tool_export_candidates)

            planner.register_for_llm(name="login")(tool_login)
            planner.register_for_llm(name="wait_for_text")(tool_wait_for_text)
            planner.register_for_llm(name="export_candidates")(tool_export_candidates)

            task = (
                f"{goal}\n"
                f"Site: {site_url}\n"
                f"Username: {username}\n"
                f"Password: {password}\n"
                f"Month: {month}\n"
                f"Year: {year}\n"
                f"Return the downloaded CSV absolute path and STOP."
            )

            chat_result = operator.initiate_chat(planner, message=task, max_turns=3)

            # Prefer tool-returned absolute path; fallback to last message content
            final_msg = ""
            try:
                final_msg = chat_result.chat_history[-1]["content"]
            except Exception:
                pass

            candidates = []
            if getattr(skills, "last_export_path", None):
                candidates.append(skills.last_export_path)
            if isinstance(final_msg, str):
                candidates.append(final_msg.strip())

            chosen = next((p for p in candidates if p and os.path.exists(p)), None)
            if chosen:
                clean = normalize_csv(chosen)
                self.logger.write(f"Normalized CSV written to: {clean}")
                report_path = os.path.join("outputs/logs", "last_run_report.json")
                os.makedirs("outputs/logs", exist_ok=True)
                with open(report_path, "w") as f:
                    json.dump({
                        "goal": goal,
                        "csv_path": clean,
                        "last_export_path": getattr(skills, "last_export_path", None),
                        "ts": time.strftime("%Y-%m-%d %H:%M:%S"),
                        "log": self.logger.pathstr(),
                    }, f, indent=2)
                self.logger.write(f"Wrote run report: {report_path}")
            else:
                self.logger.write("AutoGen: could not confirm a valid CSV path from chat.")
                self.logger.write("Candidates: " + " | ".join(candidates if candidates else ["<none>"]))

        self.logger.write(f"AutoGen run complete. Log: {self.logger.pathstr()}")
