"""Run checks, retain real exit codes and bind every report to file hashes."""
from datetime import UTC, datetime
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import platform
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
os.chdir(ROOT)


def git_output(*arguments):
    try:
        result = subprocess.run(["git", *arguments], capture_output=True, text=True, check=False)
    except OSError:
        return None
    return result.stdout.strip() if result.returncode == 0 else None


out = Path(sys.argv[1] if len(sys.argv) > 1 else "evidence/local")
out.mkdir(parents=True, exist_ok=True)
python = sys.executable
commands = {
    "tests": [python, "-m", "pytest", "-v", "--tb=short", f"--junitxml={out / 'tests.xml'}"],
    "sast": [python, "-m", "bandit", "-r", "app", "-f", "json", "-o", str(out / "sast.json")],
    "secrets": [python, "-m", "detect_secrets", "scan", "--all-files", "--exclude-files", r"(^|[/\\])(\.git|\.venv|\.runtime|\.pytest_cache|__pycache__|evidence)([/\\])|\.(db|lock)$", "."],
    "sca": [python, "-m", "pip_audit", "-r", "requirements.lock", "--disable-pip", "--no-deps", "--format", "json", "--output", str(out / "sca.json")],
    "sbom": [python, "-m", "cyclonedx_py", "requirements", "requirements.lock", "--pyproject", "pyproject.toml", "--output-reproducible", "-o", str(out / "sbom-lock.cdx.json")],
    "dast": [python, "scripts/dast.py", str(out / "dast.json")],
}
results = {}
report_files = {"tests": "tests.xml", "sast": "sast.json", "secrets": "secrets.json",
                "sca": "sca.json", "sbom": "sbom-lock.cdx.json", "dast": "dast.json"}
for name, command in commands.items():
    print(f"Running {name}", flush=True)
    # A failed run must never leave a previous successful primary report in place.
    (out / report_files[name]).unlink(missing_ok=True)
    destination = out / ("secrets.json" if name == "secrets" else name + ".log")
    with destination.open("w", encoding="utf-8") as stdout:
        with (out / (name + ".stderr.log")).open("w", encoding="utf-8") as stderr:
            try:
                result = subprocess.run(command, stdout=stdout, stderr=stderr, timeout=240, check=False)
                results[name] = {"exit_code": result.returncode, "command": command}
            except (OSError, subprocess.TimeoutExpired) as error:
                results[name] = {"exit_code": None, "error": str(error), "command": command}
    # detect-secrets scan exits zero even with findings. Never treat zero as no findings.
    if name == "secrets":
        try:
            report = json.loads(destination.read_text(encoding="utf-8"))
            results[name]["finding_count"] = sum(map(len, report["results"].values()))
        except (ValueError, KeyError):
            results[name]["invalid_report"] = True

files = {}
for folder in ("app", "tests", "scripts", "docs", ".github"):
    for path in (ROOT / folder).rglob("*"):
        if path.is_file() and "__pycache__" not in path.parts:
            files[path.relative_to(ROOT).as_posix()] = hashlib.sha256(path.read_bytes()).hexdigest()
for path in ROOT.iterdir():
    if path.is_file() and path.suffix in (".md", ".toml", ".lock", ".yaml") or path.is_file() and path.name in ("Dockerfile", ".dockerignore", ".gitignore"):
        files[path.name] = hashlib.sha256(path.read_bytes()).hexdigest()
manifest = {
    "utc": datetime.now(UTC).isoformat(), "python": sys.version, "platform": platform.platform(),
    "base_commit": git_output("rev-parse", "HEAD"),
    "dirty": (bool(state) if (state := git_output("status", "--porcelain")) is not None else None),
    "ci_url": (f"https://github.com/{os.environ['GITHUB_REPOSITORY']}/actions/runs/{os.environ['GITHUB_RUN_ID']}" if os.getenv("GITHUB_RUN_ID") else None),
    "tools": {name: importlib.metadata.version(name) for name in ("bandit", "pip-audit", "cyclonedx-bom", "detect-secrets", "pytest")},
    "checks": results, "source_sha256": files,
    "image": {"state": "not measured by this script", "reason": "see CI image.json / trivy.json / sbom-image.cdx.json"},
}
(out / "run.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
print(json.dumps({key: {k: v for k, v in value.items() if k != "command"} for key, value in results.items()}, indent=2))
raise SystemExit(int(any(value.get("exit_code") != 0 or value.get("invalid_report") for value in results.values())))
