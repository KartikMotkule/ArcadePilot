"""Local terminal helper: error knowledge base, command history helpers. Works without an AI key."""
from __future__ import annotations

import re
from dataclasses import dataclass, field


@dataclass
class LocalDiagnosis:
    title: str
    explanation: str
    steps: list[str] = field(default_factory=list)
    command: str = ""
    command_explanation: str = ""


RULES: list[tuple[str, LocalDiagnosis]] = [
    (r"PERMISSION_DENIED|does not have .*permission|403",
     LocalDiagnosis("Permission denied",
                    "The active account/service account lacks the IAM role or the API is not enabled.",
                    ["Check the active account: gcloud auth list", "Verify the project: gcloud config get-value project",
                     "Use the lab-provided student credentials, not your personal account.",
                     "Wait ~1 minute after IAM changes; retry."],
                    "gcloud auth list", "Lists credentialed accounts; the active one is marked with *.")),
    (r"API .* has not been used|SERVICE_DISABLED|is not enabled",
     LocalDiagnosis("API not enabled", "The required Google Cloud API is disabled for this project.",
                    ["Enable the API named in the error, then retry in ~1 minute."],
                    "gcloud services enable SERVICE_NAME.googleapis.com",
                    "Replace SERVICE_NAME with the API in the error (e.g. compute).")),
    (r"command not found|is not recognized",
     LocalDiagnosis("Command not found", "Typo, missing tool, or you are not in Cloud Shell.",
                    ["Check spelling and that you're in Cloud Shell.", "Run: which <tool>"],
                    "gcloud components list", "Shows installed gcloud components.")),
    (r"quota|QUOTA_EXCEEDED|RESOURCE_EXHAUSTED",
     LocalDiagnosis("Quota exceeded", "A resource quota/limit was hit in this region or project.",
                    ["Try a different zone/region given in the lab instructions.", "Delete unused resources."],
                    "gcloud compute regions describe REGION", "Shows quotas for REGION.")),
    (r"already exists|ALREADY_EXISTS",
     LocalDiagnosis("Resource already exists", "A resource with this name was already created.",
                    ["Use a different name, or reuse/delete the existing resource if the lab allows."])),
    (r"not found|NOT_FOUND|was not found",
     LocalDiagnosis("Resource not found", "Wrong name, zone/region, or project; or it isn't created yet.",
                    ["Verify names/zones against the lab instructions.", "List resources to confirm."],
                    "gcloud config list", "Shows the current project/region/zone configuration.")),
    (r"invalid.*(argument|value)|unrecognized arguments|unknown flag",
     LocalDiagnosis("Invalid argument", "A flag or value is wrong or misspelled.",
                    ["Compare with `--help` output for the command."],
                    "gcloud COMMAND --help", "Shows valid flags for COMMAND.")),
    (r"timed? ?out|connection (refused|reset)|network is unreachable",
     LocalDiagnosis("Network/timeout", "Transient network problem or firewall rule.",
                    ["Retry after a short wait.", "Check firewall rules / external IP if connecting to a VM."])),
    (r"gcloud config set project|no project|project .* not set|\(unset\)",
     LocalDiagnosis("Project not set", "No default project is configured.",
                    ["Set the project to the lab's Project ID shown in the lab panel."],
                    "gcloud config set project PROJECT_ID", "Sets default project (use the lab's Project ID).")),
]

ERROR_LINE = re.compile(r"(ERROR|error:|Error:|FAILED|Traceback|PERMISSION_DENIED|not found|denied)", re.I)


def find_error_lines(text: str) -> list[str]:
    return [ln.strip() for ln in text.splitlines() if ERROR_LINE.search(ln)][:20]


def diagnose(text: str) -> list[LocalDiagnosis]:
    out = []
    for pat, diag in RULES:
        if re.search(pat, text, re.I):
            out.append(diag)
    return out


def is_terminal_context(title: str = "", url: str = "") -> bool:
    s = f"{title} {url}".lower()
    return any(k in s for k in ("cloud shell", "shell.cloud.google.com", "cloudshell", "powershell", "cmd.exe",
                                "terminal", "ssh"))
