# src/tools_langchain.py
from typing import Optional
from pydantic import BaseModel, Field
from langchain_core.tools import tool
from .skills import Skills


# ---------- Typed argument schemas ----------

class LoginArgs(BaseModel):
    url: str = Field(..., description="Base URL of the ATS (e.g., http://127.0.0.1:5057)")
    username: str = Field(..., description="Login email/username")
    password: str = Field(..., description="Login password")


class ExportArgs(BaseModel):
    month: str = Field(..., description="Month name, e.g., 'July'")
    year: int = Field(..., description="Year, e.g., 2024")
    download_name: Optional[str] = Field(
        None, description="Optional custom filename for the CSV (e.g., 'candidates_2024-07.csv')"
    )


class WaitTextArgs(BaseModel):
    text: str = Field(..., description="Exact text expected to be visible on the current page")
    timeout_ms: int = Field(5000, description="Timeout in milliseconds (default 5000)")


# ---------- Tool factory (binds to your Skills instance) ----------

def make_tools(skills: Skills):
    """
    Returns a list of LangChain tools bound to the given Skills instance.
    These are compatible with AgentType.STRUCTURED_CHAT_ZERO_SHOT_REACT_DESCRIPTION.
    """

    @tool(args_schema=LoginArgs)
    def login_ats(url: str, username: str, password: str) -> str:
        """Login to the ATS. Returns 'Logged in' or 'Already logged in'."""
        return skills.login_ats(url, username, password)

    @tool(args_schema=ExportArgs)
    def export_candidates(month: str, year: int, download_name: Optional[str] = None) -> str:
        """
        Export candidates CSV for the given month/year.
        Returns an **absolute local file path** to the downloaded CSV.
        """
        return skills.export_candidates_csv(month, year, download_name)

    @tool(args_schema=WaitTextArgs)
    def wait_for_text(text: str, timeout_ms: int = 5000) -> str:
        """
        Assert that `text` is visible on the page within `timeout_ms`.
        Returns a confirmation string if found; raises on failure.
        """
        skills.wait_for_text(text, timeout_ms)
        return f"Text confirmed: {text}"

    return [login_ats, export_candidates, wait_for_text]
