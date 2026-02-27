"""Configuration for the repo-auditor application."""

import os
from dotenv import load_dotenv

load_dotenv()


class Config:
    """Application configuration loaded from environment variables."""

    # --- LLM Provider API Keys ---
    OPENAI_API_KEY: str = os.getenv("OPENAI_API_KEY", "")
    ANTHROPIC_API_KEY: str = os.getenv("ANTHROPIC_API_KEY", "")
    GOOGLE_API_KEY: str = os.getenv("GOOGLE_API_KEY", "")

    # --- Models (adversarial triad) ---
    OPENAI_MODEL: str = os.getenv("OPENAI_MODEL", "gpt-4.1")
    ANTHROPIC_MODEL: str = os.getenv("ANTHROPIC_MODEL", "claude-sonnet-4-20250514")
    GOOGLE_MODEL: str = os.getenv("GOOGLE_MODEL", "gemini-2.0-flash")

    # --- Target repos (comma-separated paths) ---
    TARGET_REPOS: list[str] = [
        p.strip()
        for p in os.getenv("TARGET_REPOS", "").split(",")
        if p.strip()
    ]

    # --- Server ---
    HOST: str = os.getenv("HOST", "0.0.0.0")
    PORT: int = int(os.getenv("PORT", "8200"))

    # --- Scanning ---
    MAX_FILE_SIZE: int = int(os.getenv("MAX_FILE_SIZE", "500000"))
    MAX_CONTEXT_CHARS: int = int(os.getenv("MAX_CONTEXT_CHARS", "120000"))

    # --- Output ---
    REPORT_DIR: str = os.getenv("REPORT_DIR", "audit_reports")

    # --- Banking regulatory frameworks to check ---
    REGULATORY_FRAMEWORKS: list[str] = [
        "SOX",       # Sarbanes-Oxley
        "PCI-DSS",   # Payment Card Industry
        "GLBA",      # Gramm-Leach-Bliley Act
        "GDPR",      # General Data Protection Regulation
        "CCPA",      # California Consumer Privacy Act
        "FFIEC",     # Federal Financial Institutions Examination Council
        "BSA/AML",   # Bank Secrecy Act / Anti-Money Laundering
    ]


SKIP_DIRS: set[str] = {
    ".git", "__pycache__", "node_modules", ".venv", "venv",
    "target", ".mypy_cache", ".pytest_cache", ".ruff_cache",
    "dist", "build", ".next", ".nuxt", "coverage", ".tox",
    "egg-info", ".eggs",
}

ANALYZABLE_EXTENSIONS: set[str] = {
    ".py", ".rs", ".js", ".ts", ".jsx", ".tsx", ".java", ".go",
    ".rb", ".php", ".c", ".cpp", ".h", ".hpp", ".cs", ".swift",
    ".kt", ".scala", ".sql", ".sh", ".bash", ".zsh", ".yml",
    ".yaml", ".toml", ".json", ".xml", ".html", ".css", ".scss",
    ".md", ".txt", ".cfg", ".ini", ".env", ".dockerfile",
    "Dockerfile", "Makefile", "Cargo.toml", "pyproject.toml",
}
