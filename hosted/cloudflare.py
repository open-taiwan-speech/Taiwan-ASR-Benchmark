"""The Cloudflare calls the hosted report needs: wrangler for uploads and secrets, the REST API for what
wrangler has no command for. API calls use CLOUDFLARE_API_TOKEN when it is set, else the OAuth token of
`wrangler login`, refreshed by running `wrangler whoami` first. No token is ever printed or written."""

import json
import os
import re
import subprocess
import tomllib
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

API = "https://api.cloudflare.com/client/v4"
WRANGLER_CONFIG = Path.home() / ".config" / ".wrangler" / "config" / "default.toml"


class CloudflareError(RuntimeError):
    pass


def wrangler(*args: str, cwd: Path | None = None, stdin: str | None = None) -> str:
    result = subprocess.run(
        ["wrangler", *args], cwd=cwd, input=stdin, capture_output=True, text=True, timeout=1800, check=False
    )
    if result.returncode:
        raise CloudflareError(f"wrangler {' '.join(args)} failed:\n{result.stdout[-2000:]}\n{result.stderr[-2000:]}")
    return result.stdout


def _token() -> str:
    if os.environ.get("CLOUDFLARE_API_TOKEN"):
        return os.environ["CLOUDFLARE_API_TOKEN"]
    wrangler("whoami")  # refreshes an expired OAuth token
    return tomllib.loads(WRANGLER_CONFIG.read_text(encoding="utf-8"))["oauth_token"]


def api(method: str, path: str, body: dict[str, Any] | None = None) -> Any:
    data = None if body is None else json.dumps(body).encode()
    request = urllib.request.Request(
        API + path,
        data=data,
        method=method,
        headers={"Authorization": f"Bearer {_token()}", "Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            answer = json.loads(response.read() or b"{}")
    except urllib.error.HTTPError as exc:
        answer = json.loads(exc.read() or b"{}")
        raise CloudflareError(f"{method} {path}: HTTP {exc.code} {answer.get('errors')}") from None
    if not answer.get("success", True):
        raise CloudflareError(f"{method} {path}: {answer.get('errors')}")
    return answer.get("result")


def account_id() -> str:
    if os.environ.get("CLOUDFLARE_ACCOUNT_ID"):
        return os.environ["CLOUDFLARE_ACCOUNT_ID"]
    accounts = api("GET", "/accounts")
    if len(accounts) != 1:
        raise CloudflareError("several accounts: set CLOUDFLARE_ACCOUNT_ID")
    return accounts[0]["id"]


def project(account: str, name: str) -> dict[str, Any] | None:
    try:
        return api("GET", f"/accounts/{account}/pages/projects/{name}")
    except CloudflareError as exc:
        if "8000007" in str(exc) or "HTTP 404" in str(exc):
            return None
        raise


def ensure_project(account: str, name: str) -> dict[str, Any]:
    """The project, created with production branch main if it does not exist, set to fail closed: when the
    account's daily Functions quota runs out, Pages answers with an error instead of serving the files
    without the gate (Pages' default is to fail open)."""
    if project(account, name) is None:
        wrangler(
            "pages", "project", "create", name, "--production-branch", "main", "--compatibility-date", "2026-12-01"
        )
    closed = {"fail_open": False}
    api(
        "PATCH",
        f"/accounts/{account}/pages/projects/{name}",
        {"deployment_configs": {"production": closed, "preview": closed}},
    )
    found = project(account, name)
    configs = found["deployment_configs"]
    if configs["production"].get("fail_open") or configs["preview"].get("fail_open"):
        raise CloudflareError(f"{name}: still set to fail open")
    return found


def secret_names(name: str) -> set[str]:
    out = wrangler("pages", "secret", "list", "--project-name", name)
    return set(re.findall(r"^\s*-\s*([A-Z0-9_]+):", out, re.M))


def put_secret(name: str, key: str, value: str) -> None:
    wrangler("pages", "secret", "put", key, "--project-name", name, stdin=value)


def deploy(name: str, cwd: Path, directory: str, branch: str = "main") -> str:
    """Upload `directory` (relative to `cwd`, whose functions/ folder goes with it) to `branch`: main is
    production, any other branch a preview. Returns the new deployment's id."""
    out = wrangler(
        "pages", "deploy", directory, "--project-name", name, "--branch", branch, "--commit-dirty=true", cwd=cwd
    )
    found = re.search(r"https://([0-9a-f]{8})\.", out)
    if not found:
        raise CloudflareError(f"could not read the deployment from wrangler's output:\n{out[-1000:]}")
    return found[1]


def deployments(account: str, name: str) -> list[dict[str, Any]]:
    found, page = [], 1
    while True:
        batch = api("GET", f"/accounts/{account}/pages/projects/{name}/deployments?page={page}&per_page=25")
        found += batch
        if len(batch) < 25:
            return found
        page += 1


def delete_deployment(account: str, name: str, deployment: str) -> None:
    api("DELETE", f"/accounts/{account}/pages/projects/{name}/deployments/{deployment}?force=true")
