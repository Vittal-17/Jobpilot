import yaml
import os

def test_production_compose_parses():
    assert os.path.exists("docker-compose.production.yml")
    with open("docker-compose.production.yml", "r") as f:
        compose = yaml.safe_load(f)
    assert compose["name"] == "jobpilot-prod"
    assert "caddy" in compose["services"]
    assert "fastapi" in compose["services"]
    assert "db" in compose["services"]
    assert "n8n" in compose["services"]

def test_no_host_ports_except_caddy():
    with open("docker-compose.production.yml", "r") as f:
        compose = yaml.safe_load(f)

    assert "ports" not in compose["services"].get("fastapi", {})
    assert "ports" not in compose["services"].get("db", {})
    assert "ports" not in compose["services"].get("n8n", {})
    assert "ports" in compose["services"]["caddy"]

def test_explicit_volumes():
    with open("docker-compose.production.yml", "r") as f:
        compose = yaml.safe_load(f)

    volumes = compose.get("volumes", {})
    assert "postgres_data" in volumes
    assert "n8n_data" in volumes
    assert "caddy_data" in volumes
    assert "caddy_config" in volumes
    assert volumes["postgres_data"]["name"] == "jobpilot_postgres_data"

def test_networks_exist():
    with open("docker-compose.production.yml", "r") as f:
        compose = yaml.safe_load(f)

    networks = compose.get("networks", {})
    assert "frontend" in networks
    assert "backend" in networks

    assert "frontend" in compose["services"]["caddy"]["networks"]
    assert "backend" in compose["services"]["fastapi"]["networks"]
    assert "backend" in compose["services"]["db"]["networks"]
    assert "frontend" in compose["services"]["n8n"]["networks"]
    assert "backend" in compose["services"]["n8n"]["networks"]

def test_healthchecks_configured():
    with open("docker-compose.production.yml", "r") as f:
        compose = yaml.safe_load(f)

    assert "healthcheck" in compose["services"]["fastapi"]
    assert "healthcheck" in compose["services"]["db"]
    assert "healthcheck" in compose["services"]["n8n"]
    assert "healthcheck" in compose["services"]["caddy"]

def test_dockerfile_is_non_root():
    with open("backend/Dockerfile.production", "r") as f:
        content = f.read()

    assert "USER jobpilot" in content or "USER " in content
    assert "EXPOSE 8000" in content
    assert "HEALTHCHECK" in content


def test_dockerfile_commit_traceability():
    with open("backend/Dockerfile.production", "r") as f:
        content = f.read()

    assert "ARG APP_COMMIT_SHA" in content
    assert "ENV APP_COMMIT_SHA=${APP_COMMIT_SHA}" in content

def test_docker_compose_config_validation():
    import subprocess
    import sys
    import shutil
    import pytest

    if shutil.which("docker") is None:
        pytest.skip("docker not installed")

    # Run docker compose config using the example environment to avoid missing variable errors
    env = os.environ.copy()
    env["APP_COMMIT_SHA"] = "0123456789abcdef0123456789abcdef01234567"

    # Load required vars from .env.example
    with open(".env.example") as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith("#"):
                key, val = line.split("=", 1)
                env[key] = val

    result = subprocess.run(
        ["docker", "compose", "-f", "docker-compose.production.yml", "config"],
        env=env,
        capture_output=True,
        text=True
    )
    assert result.returncode == 0, f"docker compose config failed: {result.stderr}"

def test_caddy_healthcheck_is_runtime():
    with open("docker-compose.production.yml", "r") as f:
        compose = yaml.safe_load(f)

    hc_test = compose["services"]["caddy"]["healthcheck"]["test"]
    # Should not be just a version check
    assert "version" not in hc_test
    # Should check the local runtime
    assert any("http://127.0.0.1:2019" in arg for arg in hc_test)

def test_security_negative_tests():
    with open("docker-compose.production.yml", "r") as f:
        content = f.read()

    # Provider secret VALUES must not be committed. Variable references like ${JOOBLE_IN_API_KEY} are allowed.
    assert "your_adzuna_app_key" not in content
    assert "CHANGE_ME" not in content
    assert "test_key" not in content
    assert "your_jooble_in_api_key" not in content

    # Check that secrets are parameterized
    assert "${JOOBLE_IN_API_KEY" in content
    assert "${ADZUNA_APP_KEY" in content
    assert "${API_SECRET_KEY" in content
    assert "${POSTGRES_PASSWORD" in content
    assert "${N8N_ENCRYPTION_KEY" in content

    assert not os.path.exists("id_rsa")
    assert not os.path.exists(".ssh")

    # Check Caddy proxy
    with open("Caddyfile", "r") as f:
        caddy = f.read()
        assert "reverse_proxy n8n:5678" in caddy
        assert "fastapi" in caddy
        assert "db" not in caddy

    # Check dockerignore
    with open("backend/.dockerignore", "r") as f:
        ignore = f.read()
        assert ".git" in ignore
        assert ".env" in ignore

def test_rendered_compose_validation():
    import subprocess
    import yaml
    import os
    import shutil
    import pytest

    if shutil.which("docker") is None:
        pytest.skip("docker not installed")

    env = os.environ.copy()
    env["APP_COMMIT_SHA"] = "0123456789abcdef0123456789abcdef01234567"
    with open(".env.example") as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith("#"):
                key, val = line.split("=", 1)
                env[key] = val

    result = subprocess.run(
        ["docker", "compose", "-f", "docker-compose.production.yml", "config"],
        env=env,
        capture_output=True,
        text=True
    )
    assert result.returncode == 0
    rendered = yaml.safe_load(result.stdout)

    # 1. only Caddy publishes host ports
    for name, svc in rendered["services"].items():
        if name == "caddy":
            ports = svc.get("ports", [])
            assert any(p["published"] == "80" for p in ports)
            assert any(p["published"] == "443" for p in ports)
        else:
            assert "ports" not in svc or len(svc["ports"]) == 0

    # 2. Network topology
    caddy_net = rendered["services"]["caddy"].get("networks", {})
    fastapi_net = rendered["services"]["fastapi"].get("networks", {})
    n8n_net = rendered["services"]["n8n"].get("networks", {})
    db_net = rendered["services"]["db"].get("networks", {})

    assert "frontend" in caddy_net
    assert "backend" not in caddy_net
    assert "backend" in fastapi_net
    assert "frontend" in fastapi_net
    assert "backend" in db_net
    assert "frontend" not in db_net
    assert "frontend" in n8n_net
    assert "backend" in n8n_net

    # 3. Log rotation
    for name, svc in rendered["services"].items():
        if name == "db-setup" or name == "migration":
            continue
        logging = svc.get("logging", {})
        assert logging.get("driver") == "json-file"
        options = logging.get("options", {})
        assert "max-size" in options
        assert "max-file" in options

    # 4. No privileged
    for name, svc in rendered["services"].items():
        assert not svc.get("privileged", False)

    # 5. Volumes
    fastapi_volumes = rendered["services"]["fastapi"].get("volumes", [])
    assert not fastapi_volumes, "FastAPI should not have bind mounts in production"

def test_caddy_domain_runtime_variable():
    import yaml
    with open("docker-compose.production.yml", "r") as f:
        compose = yaml.safe_load(f)

    # 1. Caddy receives DOMAIN at runtime
    caddy_env = compose["services"]["caddy"].get("environment", {})
    if isinstance(caddy_env, list):
        assert any(e.startswith("DOMAIN=") for e in caddy_env), "Caddy is missing DOMAIN in environment list"
        # Extract the value for further assertions if needed
        val = next(e.split("=", 1)[1] for e in caddy_env if e.startswith("DOMAIN="))
        assert "${DOMAIN" in val or "DOMAIN" in val
    else:
        assert "DOMAIN" in caddy_env, "Caddy is missing DOMAIN in environment map"
        assert "${DOMAIN" in caddy_env["DOMAIN"]

    # 2. Caddyfile uses {$DOMAIN}
    with open("Caddyfile", "r") as f:
        caddyfile = f.read()
    assert "{$DOMAIN}" in caddyfile, "Caddyfile must use {$DOMAIN} placeholder"
    assert "jobpilot" not in caddyfile.lower(), "Caddyfile must not hardcode production domains"


def test_caddy_acme_email_and_admin_configured():
    with open("docker-compose.production.yml", "r") as f:
        compose = yaml.safe_load(f)

    caddy_env = compose["services"]["caddy"].get("environment", {})
    if isinstance(caddy_env, list):
        assert any(e.startswith("ACME_EMAIL=") for e in caddy_env)
        assert any(e.startswith("CADDY_ADMIN_USER=") for e in caddy_env)
        assert any(e.startswith("CADDY_ADMIN_HASH=") for e in caddy_env)
    else:
        assert "ACME_EMAIL" in caddy_env
        assert "CADDY_ADMIN_USER" in caddy_env
        assert "CADDY_ADMIN_HASH" in caddy_env


def test_n8n_proxy_trust_configured():
    with open("docker-compose.production.yml", "r") as f:
        compose = yaml.safe_load(f)

    n8n_env = compose["services"]["n8n"].get("environment", {})
    if isinstance(n8n_env, list):
        # We need N8N_PROXY_HOPS=1 exactly
        assert "N8N_PROXY_HOPS=1" in n8n_env, "N8N_PROXY_HOPS must be exactly 1"
        assert not any(e.startswith("N8N_FORWARDED_HEADER_TRUSTED_PROXIES=") for e in n8n_env)
    else:
        assert n8n_env.get("N8N_PROXY_HOPS") == "1", "N8N_PROXY_HOPS must be exactly 1"
        assert "N8N_FORWARDED_HEADER_TRUSTED_PROXIES" not in n8n_env


def test_caddyfile_security_headers():
    with open("Caddyfile", "r") as f:
        caddyfile = f.read()

    assert "Strict-Transport-Security" in caddyfile
    assert "X-Content-Type-Options" in caddyfile
    assert "email {$ACME_EMAIL}" in caddyfile
    assert "forward_auth auth-gateway:8080" in caddyfile
    assert "/webhook/*" in caddyfile


def test_caddy_is_edge_proxy_no_trusted_proxies():
    '''
    Conceptual Spoofing Security Contract:
    - Request A (no X-Forwarded-For): n8n receives Caddy-derived client identity.
    - Request B (X-Forwarded-For: 1.2.3.4): Caddy does NOT trust external XFF by default.
      It sanitizes/sets its own metadata, ensuring the external value cannot force n8n to treat 1.2.3.4 as the client.
    - Request C (X-Forwarded-Proto: http): n8n receives the proxy's authoritative HTTPS protocol.

    This structural test proves Caddy is acting as the definitive edge by ensuring
    no 'trusted_proxies' directive exists, which would otherwise instruct Caddy to
    pass through external spoofed headers.
    '''
    with open("Caddyfile", "r") as f:
        caddyfile = f.read()

    # Prove trusted_proxies is completely absent, cementing Caddy as the edge.
    assert "trusted_proxies" not in caddyfile, "Caddy must not trust external proxies in the current topology"


def test_gitignore_protects_env():
    with open(".gitignore", "r") as f:
        ignore = f.read()
    assert ".env" in ignore, ".env must be ignored"
    assert ".env.*" in ignore, ".env.* must be ignored"
    assert "!.env.example" in ignore, ".env.example must NOT be ignored"

def test_db_setup_argv_protection():
    import yaml
    with open("docker-compose.production.yml", "r") as f:
        compose = yaml.safe_load(f)
    db_setup = compose["services"]["db-setup"]
    command_block = db_setup.get("command", [])

    # Flatten if list
    cmd_str = str(command_block)

    # The password must NOT appear interpolated via -v password_val=$$N8N_DB_PASSWORD
    assert "-v password_val=" not in cmd_str
    assert "-v password_val=\"" not in cmd_str

    # Must use \getenv
    assert "getenv password_val N8N_DB_PASSWORD" in cmd_str or "\\getenv password_val N8N_DB_PASSWORD" in cmd_str

def test_ci_workflow_exists_and_secure():
    with open(".github/workflows/ci.yml", "r") as f:
        ci = yaml.safe_load(f)

    assert ci["name"] == "CI Pipeline"

    # Prove no pull_request_target
    assert "pull_request" in ci[True]
    assert "pull_request_target" not in ci[True]

    # Minimal permissions
    assert ci["permissions"]["contents"] == "read"
    assert "write" not in str(ci["permissions"]).lower()

    # Targets Python 3.12
    test_job = ci["jobs"]["test"]
    assert test_job["runs-on"] == "ubuntu-latest"
    steps = test_job["steps"]
    python_step = next(s for s in steps if "setup-python" in s.get("uses", ""))
    assert python_step["with"]["python-version"] == "3.12"

    # PostgreSQL 16 service
    postgres = test_job["services"]["postgres"]
    assert "postgres:16" in postgres["image"]

    # Test DB URL
    pytest_step = next(s for s in steps if "pytest" in str(s.get("run", "")))
    assert "TEST_DATABASE_URL" in pytest_step["env"]
    assert "N8N_ENCRYPTION_KEY" not in str(pytest_step["env"])
    assert "POSTGRES_PASSWORD" not in pytest_step["env"]

def test_cd_workflow_exists_and_secure():
    with open(".github/workflows/cd.yml", "r") as f:
        cd = yaml.safe_load(f)

    assert cd["name"] == "CD Pipeline"

    # Minimal permissions
    assert cd["permissions"]["contents"] == "read"
    assert cd["permissions"]["packages"] == "write"

    # Targets native ARM64
    build_job = cd["jobs"]["build-and-publish"]
    assert build_job["runs-on"] == "ubuntu-24.04-arm"

    # Doesn't publish automatically from PRs
    # workflow_run triggered by CI completion
    assert "workflow_run" in cd[True]
    assert cd[True]["workflow_run"]["branches"] == ["master"]

    # Exact SHA tagging, no latest
    steps = build_job["steps"]
    build_step = next(s for s in steps if "build-push-action" in s.get("uses", ""))
    tags = build_step["with"]["tags"]
    assert "latest" not in tags
    assert "github.event.workflow_run.head_sha" in tags

    # Uses GITHUB_TOKEN
    login_step = next(s for s in steps if "login-action" in s.get("uses", ""))
    assert "secrets.GITHUB_TOKEN" in login_step["with"]["password"]

    # Verify pull-before-inspect invariant
    verify_step = next(s for s in steps if s.get("name") == "Verify Image Architecture and SHA")
    run_script = verify_step["run"]

    # Must use set -e to fail closed
    assert "set -e" in run_script

    # Must pull the exact image reference
    assert "docker pull" in run_script

    # Must fail closed on exact key match
    assert "awk -F= '$1==\"APP_COMMIT_SHA\"" in run_script

    # Verify digest hardening
    assert build_step.get("id") == "build_push"
    assert "steps.build_push.outputs.digest" in run_script

    # Must explicitly fail if digest is empty
    assert 'if [ -z "$PUBLISHED_DIGEST" ]; then' in run_script
    assert 'exit 1' in run_script.split('if [ -z "$PUBLISHED_DIGEST" ]; then')[1].split('fi')[0]

    # Must not silently skip
    assert 'if [ -n "$PUBLISHED_DIGEST" ]; then' not in run_script

    # Must inspect RepoDigests securely
    assert '.RepoDigests' in run_script

    # Must enforce cardinality
    assert "head -n 1" not in run_script
    assert "wc -l" in run_script
    assert "-eq 0" in run_script
    assert "-gt 1" in run_script

    # Exact comparison
    assert "$PULLED_DIGEST\" != \"$PUBLISHED_DIGEST" in run_script

def test_cd_workflow_deploy_job_and_environment():
    import yaml
    with open(".github/workflows/cd.yml", "r") as f:
        cd = yaml.safe_load(f)

    deploy_job = cd["jobs"]["deploy-to-production"]
    assert deploy_job is not None
    assert deploy_job["needs"] == "build-and-publish"
    assert deploy_job["environment"] == "production"

    steps = deploy_job["steps"]
    setup_step = next(s for s in steps if s.get("name") == "Setup exact release payload")
    run_script = setup_step["run"]

    # Must use StrictHostKeyChecking=yes and UserKnownHostsFile=known_hosts
    assert "StrictHostKeyChecking=yes" in run_script
    assert "StrictHostKeyChecking=no" not in run_script
    assert "UserKnownHostsFile=known_hosts" in run_script

    # Archive contents check - simplified to not list deploy.py twice
    assert "tar -cf ../release.tar docker-compose.production.yml scripts/ Caddyfile release_sha.txt image_digest.txt" in run_script

    # Secret handling for SSH
    assert "echo \"$VPS_SSH_KEY\" > deploy_key" in run_script
    assert "chmod 600 deploy_key" in run_script
    assert "echo \"$VPS_KNOWN_HOSTS\" > known_hosts" in run_script

    # The SSH command check (Grammar: SHA TAR_SHA256)
    assert 'ssh -i deploy_key -o StrictHostKeyChecking=yes -o UserKnownHostsFile=known_hosts deploy@$VPS_HOST "$SHA $TAR_SHA256"' in run_script

def test_deploy_py_canonical_image_usage():
    with open("scripts/deploy.py", "r") as f:
        content = f.read()

    assert 'CANONICAL_IMAGE = "ghcr.io/vittal-17/jobpilot-fastapi"' in content
    assert 'IMAGE_PREFIX' not in content

    # Check .env path
    assert 'def load_production_env(filepath="/opt/jobpilot/shared/.env") -> dict:' in content
    assert 'env_file = "/opt/jobpilot/shared/.env"' in content

def test_auth_gateway_production_configuration():
    import yaml
    with open("docker-compose.production.yml", "r") as f:
        compose = yaml.safe_load(f)

    auth = compose["services"].get("auth-gateway")
    assert auth is not None, "auth-gateway service must exist in production"
    assert auth.get("restart") == "unless-stopped"

    networks = auth.get("networks", [])
    assert "frontend" in networks, "auth-gateway must be on frontend network for Caddy to reach it"

    env = auth.get("environment", [])
    if isinstance(env, dict):
        env = [f"{k}={v}" for k, v in env.items()]

    assert any(e.startswith("CADDY_ADMIN_USER=") for e in env), "Must have CADDY_ADMIN_USER"
    assert any(e.startswith("CADDY_ADMIN_HASH_B64=") for e in env), "Must have CADDY_ADMIN_HASH_B64"
    assert any(e.startswith("AUTH_SECRET_KEY=") for e in env), "Must have AUTH_SECRET_KEY"

def test_cd_workflow_builds_auth_gateway():
    import yaml
    with open(".github/workflows/cd.yml", "r") as f:
        cd = yaml.safe_load(f)

    build_job = cd["jobs"]["build-and-publish"]
    steps = build_job["steps"]

    auth_build_step = next((s for s in steps if s.get("name") == "Build and push Auth Gateway image"), None)
    assert auth_build_step is not None, "CD pipeline must build and push Auth Gateway image"

    assert auth_build_step["uses"].startswith("docker/build-push-action")
    assert auth_build_step["with"]["context"] == "./auth-gateway"
    assert "jobpilot-auth-gateway" in auth_build_step["with"]["tags"]

    verify_step = next(s for s in steps if s.get("name") == "Verify Image Architecture and SHA")
    assert "jobpilot-auth-gateway" in verify_step["run"], "CD pipeline must verify Auth Gateway image"

def test_forward_auth_strips_websocket_headers():
    """
    Regression: n8n editor WebSocket /rest/push returned 403 because
    Caddy's forward_auth subrequest leaked hop-by-hop WebSocket headers
    (Connection, Upgrade, Sec-WebSocket-*) into the /verify auth probe.

    This test proves that all required header_up removals exist inside
    the forward_auth block, and that they are NOT present in the
    downstream reverse_proxy directive (which must preserve them for n8n).
    """
    import re

    with open("Caddyfile", "r") as f:
        caddyfile = f.read()

    # Extract the forward_auth block content
    fa_match = re.search(r"forward_auth\s+auth-gateway:8080\s*\{([^}]+)\}", caddyfile)
    assert fa_match is not None, "forward_auth block must exist in Caddyfile"
    fa_block = fa_match.group(1)

    required_removals = [
        "header_up -Connection",
        "header_up -Upgrade",
        "header_up -Sec-WebSocket-Key",
        "header_up -Sec-WebSocket-Version",
        "header_up -Sec-WebSocket-Protocol",
        "header_up -Sec-WebSocket-Extensions",
    ]

    for removal in required_removals:
        assert removal in fa_block, (
            f"forward_auth must strip '{removal}' from auth subrequest"
        )

    # Verify these removals are scoped to forward_auth only —
    # the downstream reverse_proxy to n8n must NOT strip them.
    rp_matches = re.findall(r"reverse_proxy\s+n8n:5678", caddyfile)
    assert len(rp_matches) >= 1, "n8n reverse_proxy must exist"
    # header_up removals must not appear outside forward_auth
    outside_fa = caddyfile.replace(fa_match.group(0), "")
    for removal in required_removals:
        assert removal not in outside_fa, (
            f"'{removal}' must only appear inside forward_auth, not in downstream proxy"
        )


def test_dots_route_survives_release():
    with open("Caddyfile") as config:
        lines = [line.strip() for line in config]
    start = lines.index("dots.khyrondevs.com {")
    assert "reverse_proxy 172.17.0.1:4310" in lines[start:lines.index("}", start)]
