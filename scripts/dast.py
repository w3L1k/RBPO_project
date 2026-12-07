"""Targeted authenticated DAST on a disposable, loopback-only server.

No tokens, passwords or response bodies are retained in the report.
"""
import json
import os
from pathlib import Path
import secrets
import socket
import subprocess
import sys
import tempfile
import time

import httpx


def run(output: Path) -> int:
    checks = []
    with tempfile.TemporaryDirectory(prefix="helpdesk-dast-") as temporary:
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        env = dict(os.environ, JWT_SECRET=secrets.token_urlsafe(48), SEED_PASSWORD=secrets.token_urlsafe(24),
                   DATABASE_URL="sqlite:///" + (Path(temporary) / "dast.db").as_posix())
        image = os.environ.get("DAST_IMAGE")
        container_name = "helpdesk-dast-" + secrets.token_hex(6)
        command = [sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", str(port), "--no-access-log"]
        if image:
            env["DATABASE_URL"] = "sqlite:////data/dast.db"
            command = ["docker", "run", "--rm", "--name", container_name, "--read-only", "--cap-drop", "ALL", "--security-opt", "no-new-privileges:true", "--tmpfs", "/data:rw,noexec,nosuid,uid=10001,gid=10001", "-p", f"127.0.0.1:{port}:8000",
                       "-e", "JWT_SECRET", "-e", "SEED_PASSWORD", "-e", "DATABASE_URL", image]
        base = f"http://127.0.0.1:{port}"
        with (output.parent / (output.stem + "-server.log")).open("w", encoding="utf-8") as log:
            server = subprocess.Popen(command, env=env, stdout=log, stderr=log)
            try:
                with httpx.Client(base_url=base, timeout=10, trust_env=False) as client:
                    for _ in range(100):
                        try:
                            if client.get("/health").status_code == 200:
                                break
                        except httpx.HTTPError:
                            pass
                        time.sleep(0.1)
                    else:
                        raise RuntimeError("DAST server did not start")

                    def check(name, method, path, expected, headers=None, payload=None):
                        response = client.request(method, path, headers=headers, json=payload)
                        checks.append({"name": name, "method": method, "path": path, "expected": expected,
                                       "actual": response.status_code, "passed": response.status_code == expected})
                        return response

                    def signin(email):
                        response = check("login:" + email, "POST", "/auth/login", 200,
                                         payload={"email": email, "password": env["SEED_PASSWORD"]})
                        return {"Authorization": "Bearer " + response.json()["access_token"]}

                    check("anonymous denied", "GET", "/tickets", 401)
                    check("malformed token", "GET", "/tickets", 401, {"Authorization": "Bearer invalid"})
                    check("SQL login probe", "POST", "/auth/login", 401, payload={"email": "' OR 1=1 --", "password": "invalid"})
                    owner, other, specialist = map(signin, ["user1@campus.local", "user2@campus.local", "specialist@campus.local"])
                    ticket = check("create", "POST", "/tickets", 201, owner, {"title": "DAST ticket", "description": "Disposable test data"}).json()
                    path = f"/tickets/{ticket['id']}"
                    check("foreign read", "GET", path, 404, other)
                    check("foreign write", "POST", path + "/messages", 404, other, {"body": "attack"})
                    check("foreign reopen", "POST", path + "/reopen", 404, other, {"body": "attack"})
                    check("role escalation", "POST", path + "/accept", 403, owner)
                    check("mass assignment", "POST", "/tickets", 422, owner, {"title": "Injected", "description": "Invalid author", "author_id": 2})
                    check("input bounds", "POST", "/tickets", 422, owner, {"title": "x" * 121, "description": "Invalid length"})
                    check("accept", "POST", path + "/accept", 200, specialist)
                    check("note create", "POST", path + "/internal-notes", 201, specialist, {"body": "DAST-INTERNAL-CANARY"})
                    check("note denied", "GET", path + "/internal-notes", 403, owner)
                    note = check("note specialist", "GET", path + "/internal-notes", 200, specialist)
                    checks.append({"name": "internal positive control", "passed": "DAST-INTERNAL-CANARY" in note.text})
                    for endpoint in (path, "/tickets"):
                        response = check("public response", "GET", endpoint, 200, owner)
                        checks.append({"name": "internal canary absent:" + endpoint, "passed": "DAST-INTERNAL-CANARY" not in response.text})
                    check("public message", "POST", path + "/messages", 201, owner, {"body": "'; DROP TABLE users; --"})
                    check("close", "POST", path + "/close", 200, specialist, {"resolution": "DAST done"})
                    check("foreign closed reopen", "POST", path + "/reopen", 404, other, {"body": "attack"})
                    check("owner reopen", "POST", path + "/reopen", 200, owner, {"body": "Again"})
                    check("invalid transition", "POST", path + "/reopen", 409, owner, {"body": "Again"})
                    check("database still functional", "GET", "/users/me", 200, owner)
            finally:
                # Windows venv redirectors can leave the actual interpreter alive.
                # Terminate only this owned process tree before deleting its DB.
                if os.name == "nt":
                    subprocess.run(["taskkill", "/PID", str(server.pid), "/T", "/F"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
                else:
                    server.terminate()
                server.wait(timeout=15)
                if image:
                    subprocess.run(["docker", "rm", "--force", container_name], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
    report = {"tool": "campus-helpdesk targeted HTTP DAST", "transport": "container / loopback HTTP" if image else "real uvicorn / loopback HTTP", "image": image,
              "scope": "disposable SQLite, anonymous + two users + assigned specialist",
              "limitations": ["not a general web scanner", "no TLS/proxy, resource exhaustion or browser XSS testing", "no second specialist in HTTP suite; covered in integration concurrency test"],
              "checks": checks}
    output.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    return int(any(not item["passed"] for item in checks))


if __name__ == "__main__":
    target = Path(sys.argv[1] if len(sys.argv) > 1 else "evidence/local/dast.json")
    target.parent.mkdir(parents=True, exist_ok=True)
    raise SystemExit(run(target))
