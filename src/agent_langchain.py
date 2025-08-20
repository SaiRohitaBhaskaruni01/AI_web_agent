# src/agent_langchain.py
import os
import yaml
from dotenv import load_dotenv
from langchain.agents import initialize_agent, AgentType
from langchain_ollama import ChatOllama

from .browser import Browser
from .skills import Skills
from .io_utils import Logger, normalize_csv
from .tools_langchain import make_tools

load_dotenv()


class LCAgentRunner:
    def __init__(self, config_path: str = "config/settings.yaml"):
        with open(config_path, "r") as f:
            self.cfg = yaml.safe_load(f)
        self.logger = Logger()

    def run(self, goal: str):
        # --- config ---
        site_url = self.cfg["site_url"]
        username = self.cfg["username"]
        password = self.cfg["password"]
        month = self.cfg["export"]["month"]
        year = self.cfg["export"]["year"]
        headless = self.cfg.get("headless", True)
        dl_dir = self.cfg.get("download_dir", "outputs/downloads")
        model = self.cfg.get("llm_model", "llama3.2:3b")  # default to an actual 3B

        os.makedirs(dl_dir, exist_ok=True)
        self.logger.write(f"LC Goal: {goal}")

        # --- browser session ---
        with Browser(headless=headless, download_dir=dl_dir).session() as br:
            skills = Skills(br, self.logger)          # concrete actions (login, export, etc.)
            tools = make_tools(skills)                # tools that wrap skills for LangChain

            # LLM (Ollama)
            llm = ChatOllama(model=model, temperature=0.2)

            # Structured agent supports multi-arg / typed tools
            agent = initialize_agent(
                tools=tools,
                llm=llm,
                agent=AgentType.STRUCTURED_CHAT_ZERO_SHOT_REACT_DESCRIPTION,
                verbose=True,
                max_iterations=4,
                early_stopping_method="generate",
            )

            # Be explicit about the steps & stopping condition
            prompt = (
                f"{goal}\n"
                f"1) call login_ats with url='{site_url}', username='{username}', password='{password}'.\n"
                f"2) call wait_for_text with text='Dashboard'.\n"
                f"3) call export_candidates with month='{month}', year={year}, "
                f"download_name='candidates_{year}-07.csv'.\n"
                f"4) STOP. Reply ONLY with the local CSV path.\n"
            )

            # Run the agent
            result = agent.invoke({"input": prompt})
            final = result.get("output") if isinstance(result, dict) else result

            # --- Resolve the real CSV path before normalizing ---
            candidates = []

            # (1) Prefer the tool-returned absolute path (set in Skills.export_candidates_csv)
            if getattr(skills, "last_export_path", None):
                candidates.append(skills.last_export_path)

            # (2) Deterministic expected filename we asked for
            expected = os.path.abspath(os.path.join(dl_dir, f"candidates_{year}-07.csv"))
            candidates.append(expected)

            # (3) Whatever the LLM printed (normalize to absolute)
            if isinstance(final, str) and final.strip():
                candidate = os.path.expanduser(final.strip())
                if not os.path.isabs(candidate):
                    candidate = os.path.abspath(os.path.join(os.getcwd(), candidate))
                candidates.append(candidate)

            # Pick the first existing path and normalize
            chosen = next((p for p in candidates if p and os.path.exists(p)), None)
            if chosen:
                clean = normalize_csv(chosen)
                self.logger.write(f"Normalized CSV written to: {clean}")
            else:
                listing = ", ".join(sorted(os.listdir(dl_dir))) if os.path.isdir(dl_dir) else "(downloads dir missing)"
                self.logger.write("Could not find a CSV at any of: " + " | ".join(candidates))
                self.logger.write(f"Downloads folder contains: {listing}")

        self.logger.write(f"LangChain run complete. Log: {self.logger.pathstr()}")
