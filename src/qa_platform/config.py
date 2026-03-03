"""Environment-driven configuration. Secrets never live in the repo."""

from __future__ import annotations

import os
from dataclasses import dataclass


def _env(name: str, default: str = "") -> str:
    return os.environ.get(name, default)


@dataclass(frozen=True)
class Settings:
    tms_url: str
    tms_token: str
    jira_url: str
    jira_user: str
    jira_token: str
    github_repo: str
    github_token: str
    llm_url: str
    llm_key: str
    llm_model: str
    slack_webhook: str
    data_dir: str

    @classmethod
    def from_env(cls) -> Settings:
        return cls(
            tms_url=_env("TMS_URL"),
            tms_token=_env("TMS_TOKEN"),
            jira_url=_env("JIRA_URL"),
            jira_user=_env("JIRA_USER"),
            jira_token=_env("JIRA_TOKEN"),
            github_repo=_env("GITHUB_REPOSITORY"),
            github_token=_env("GITHUB_TOKEN"),
            llm_url=_env("LLM_GATEWAY_URL"),
            llm_key=_env("LLM_GATEWAY_KEY"),
            llm_model=_env("LLM_MODEL", "claude-sonnet"),
            slack_webhook=_env("SLACK_WEBHOOK_URL"),
            data_dir=_env("QA_DATA_DIR", "data"),
        )
