"""
SiteSecura OG6C — Staging Image Tags, Firebase Delivery, Resource Limits,
Media Volume Backup/Restore & Clean Release Export Verification Suite.

Uses ONLY isolated disposable resources (`tmp_path` & `og6c_test_staging_*`
Docker volumes cleaned up in finally blocks). Never touches production,
`.env.production`, `scanly-prod-*`, or `scanly_storage_media`.
"""
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
import uuid
from pathlib import Path

import pytest
import yaml

ROOT_DIR = Path(__file__).resolve().parent.parent
API_DIR = ROOT_DIR / "apps" / "api"
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))
if str(API_DIR) not in sys.path:
    sys.path.insert(0, str(API_DIR))

from app.core.config import Settings  # noqa: E402
from app.services.firebase_admin import (  # noqa: E402
    FirebaseConfigurationError,
    get_firebase_app,
    reset_firebase_app_state,
)
from scripts.export_staging_release import (  # noqa: E402
    export_staging_release,
    run_exclusion_scan,
)
from scripts.validate_staging_config import validate_staging_settings  # noqa: E402

BASH_BIN = r"C:\Program Files\Git\bin\bash.exe" if os.name == "nt" else "bash"


def _to_posix(p: Path) -> str:
    s = str(p.resolve()).replace("\\", "/")
    if len(s) >= 2 and s[1] == ":":
        return f"/{s[0].lower()}{s[2:]}"
    return s


def _run_bash(cmd: str, *, cwd: Path = ROOT_DIR, env: dict | None = None) -> subprocess.CompletedProcess:
    merged_env = os.environ.copy()
    merged_env.setdefault("MSYS2_ARG_CONV_EXCL", "/app:/source:/target:/backup")
    if env:
        merged_env.update(env)
    return subprocess.run(
        [BASH_BIN, "-c", cmd],
        cwd=str(cwd),
        env=merged_env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=120,
    )


def _render_staging_compose(*, image_prefix: str | None = "scanly-staging", release_tag: str | None = "staging-b68fa8a") -> subprocess.CompletedProcess:
    env = os.environ.copy()
    env["ENV_FILE"] = ".env.staging.example"
    if image_prefix is None:
        env.pop("IMAGE_PREFIX", None)
    else:
        env["IMAGE_PREFIX"] = image_prefix
    if release_tag is None:
        env.pop("RELEASE_TAG", None)
    else:
        env["RELEASE_TAG"] = release_tag
    return subprocess.run(
        [
            "docker", "compose",
            "-p", "sitesecura-staging-test",
            "--env-file", ".env.staging.example",
            "-f", "docker-compose.prod.yml",
            "-f", "docker-compose.staging.override.yml",
            "config",
        ],
        cwd=str(ROOT_DIR),
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )


# ==============================================================================
# PHASE 1: IMAGE TAG & RELEASE CONSISTENCY TESTS
# ==============================================================================

def test_staging_compose_rejects_missing_release_tag():
    res = _render_staging_compose(image_prefix="scanly-staging", release_tag=None)
    assert res.returncode != 0
    assert "Explicit immutable RELEASE_TAG is required for staging" in res.stderr


def test_staging_compose_enforces_unified_immutable_release_tag():
    tag = "staging-og6c1234"
    res = _render_staging_compose(image_prefix="scanly-staging", release_tag=tag)
    assert res.returncode == 0, res.stderr
    parsed = yaml.safe_load(res.stdout)
    svcs = parsed["services"]

    assert svcs["api"]["image"] == f"scanly-staging-api:{tag}"
    assert svcs["worker"]["image"] == f"scanly-staging-worker:{tag}"
    assert svcs["email_worker"]["image"] == f"scanly-staging-worker:{tag}"
    assert svcs["beat"]["image"] == f"scanly-staging-worker:{tag}"
    assert svcs["web"]["image"] == f"scanly-staging-web:{tag}"
    # Floating :staging tag must never appear
    for name in ("api", "worker", "email_worker", "beat", "web"):
        assert not svcs[name]["image"].endswith(":staging")


def test_deploy_and_rollback_reject_missing_floating_and_mismatched_staging_tags(tmp_path):
    staging_env = tmp_path / ".env.staging"
    staging_env.write_text(
        "ENVIRONMENT=staging\nPOSTGRES_USER=postgres_staging\nPOSTGRES_PASSWORD=test_pw\nPOSTGRES_DB=scanly_staging\n",
        encoding="utf-8",
    )
    rel_dir = tmp_path / "releases"
    bkp_dir = tmp_path / "backups"
    lock_file = tmp_path / "deploy.lock"
    bkp_dir.mkdir(parents=True)

    base_env = {
        "COMPOSE_PROJECT_NAME": "sitesecura-staging-neg",
        "COMPOSE_FILE": _to_posix(ROOT_DIR / "docker-compose.prod.yml"),
        "COMPOSE_OVERRIDE_FILE": _to_posix(ROOT_DIR / "docker-compose.staging.override.yml"),
        "ENV_FILE": _to_posix(staging_env),
        "RELEASE_STATE_DIR": _to_posix(rel_dir),
        "BACKUP_DIR": _to_posix(bkp_dir),
        "LOCK_FILE": _to_posix(lock_file),
    }

    # 1. Missing RELEASE_TAG fails cleanly
    missing_env = {**base_env}
    missing_env.pop("RELEASE_TAG", None)
    r_missing = _run_bash("unset RELEASE_TAG; bash scripts/deploy.sh", env=missing_env)
    assert r_missing.returncode != 0
    assert "RELEASE_TAG is required for staging" in r_missing.stderr

    # 2. Floating RELEASE_TAG='staging' fails cleanly
    r_float = _run_bash("bash scripts/deploy.sh", env={**base_env, "RELEASE_TAG": "staging"})
    assert r_float.returncode != 0
    assert "Floating RELEASE_TAG" in r_float.stderr

    # 3. Wrong IMAGE_PREFIX fails cleanly against Compose override expectations
    # (compose uses scanly-staging unless overridden via IMAGE_PREFIX env var; if script sets IMAGE_PREFIX before Compose matches?
    # Simulate caller overriding compose with prod-only file where api expects scanly-api, while passing wrong IMAGE_PREFIX=wrong-pfx)
    prod_env = tmp_path / ".env.prodcheck"
    prod_env.write_text("ENVIRONMENT=development\nPOSTGRES_USER=postgres\nPOSTGRES_PASSWORD=test_pw\nPOSTGRES_DB=scanly\n", encoding="utf-8")
    wrong_pfx_res = _run_bash(
        "bash scripts/deploy.sh",
        env={
            **base_env,
            "COMPOSE_OVERRIDE_FILE": "",
            "ENV_FILE": _to_posix(prod_env),
            "IMAGE_PREFIX": "wrong-prefix",
            "RELEASE_TAG": "staging-1234",
        },
    )
    assert wrong_pfx_res.returncode != 0
    assert "Image reference mismatch" in wrong_pfx_res.stderr

    # 4. Rollback refuses conflicting IMAGE_PREFIX vs last_known_good.meta
    rel_dir.mkdir(parents=True, exist_ok=True)
    (rel_dir / "last_known_good.meta").write_text(
        "RELEASE_ID='rel_001'\nIMAGE_PREFIX='scanly-staging'\nRELEASE_TAG='staging-001'\n"
        "API_IMAGE_ID='sha256:aaa'\nAPI_IMAGE_REF='scanly-staging-api:release-rel_001'\n"
        "WORKER_IMAGE_ID='sha256:bbb'\nWORKER_IMAGE_REF='scanly-staging-worker:release-rel_001'\n"
        "BEAT_IMAGE_ID='sha256:bbb'\nBEAT_IMAGE_REF='scanly-staging-worker:release-rel_001'\n"
        "WEB_IMAGE_ID='sha256:ccc'\nWEB_IMAGE_REF='scanly-staging-web:release-rel_001'\n",
        encoding="utf-8",
    )
    r_rb_mismatch = _run_bash("bash scripts/rollback.sh -y", env={**base_env, "IMAGE_PREFIX": "wrong-prefix"})
    assert r_rb_mismatch.returncode != 0
    assert "conflicts with release metadata IMAGE_PREFIX" in r_rb_mismatch.stderr


# ==============================================================================
# PHASE 2 & 3: FIREBASE MOUNT ISOLATION & RESOURCE LIMITS
# ==============================================================================

def test_staging_compose_mounts_firebase_secrets_only_on_api_and_worker():
    res = _render_staging_compose(image_prefix="scanly-staging", release_tag="staging-og6c1234")
    assert res.returncode == 0, res.stderr
    parsed = yaml.safe_load(res.stdout)
    svcs = parsed["services"]

    def _targets(svc_name: str) -> list[str]:
        return [v.get("target") if isinstance(v, dict) else str(v) for v in svcs[svc_name].get("volumes", [])]

    assert "/app/secrets" in _targets("api")
    assert "/app/secrets" in _targets("worker")
    # Also confirm prod storage volumes remained intact alongside /app/secrets
    assert "/storage/reports" in _targets("api")
    assert "/app/storage/media" in _targets("api")

    # Non-Firebase services must NEVER mount /app/secrets
    for isolated_svc in ("email_worker", "beat", "web", "nginx", "postgres", "redis"):
        assert "/app/secrets" not in _targets(isolated_svc), f"{isolated_svc} must not mount /app/secrets"

    assert svcs["email_worker"]["environment"].get("GOOGLE_APPLICATION_CREDENTIALS") == ""
    assert svcs["beat"]["environment"].get("GOOGLE_APPLICATION_CREDENTIALS") == ""


def test_staging_firebase_credential_validation_and_runtime_initialization(monkeypatch, tmp_path):
    reset_firebase_app_state()
    try:
        # 1. Validator requires Firebase Admin credentials when require_firebase_credentials=True
        cfg_missing = Settings.create_isolated(
            ENVIRONMENT="staging",
            SECRET_KEY="staging-secret-key-unique-and-longer-than-32-chars",
            DATABASE_URL="postgresql+asyncpg://postgres_staging:staging_pass@postgres:5432/scanly_staging",
            DATABASE_URL_SYNC="postgresql+psycopg2://postgres_staging:staging_pass@postgres:5432/scanly_staging",
            REDIS_URL="redis://redis:6379/0",
            FIREBASE_PROJECT_ID="sitesecura-staging",
            NEXT_PUBLIC_APP_URL="https://staging.sitesecura.com",
            API_URL="https://staging.sitesecura.com/api",
            EMAIL_APP_URL="https://staging.sitesecura.com",
            EMAIL_PROVIDER="console",
        )
        rep_missing = validate_staging_settings(cfg_missing, require_partner_payout_key=False, require_firebase_credentials=True)
        assert rep_missing["ok"] is False
        assert any("Firebase Admin credentials missing" in e for e in rep_missing["errors"])

        # 2. Option A file check fails clearly if mounted JSON file does not exist
        cfg_opt_a = Settings.create_isolated(
            ENVIRONMENT="staging",
            SECRET_KEY="staging-secret-key-unique-and-longer-than-32-chars",
            DATABASE_URL="postgresql+asyncpg://postgres_staging:staging_pass@postgres:5432/scanly_staging",
            DATABASE_URL_SYNC="postgresql+psycopg2://postgres_staging:staging_pass@postgres:5432/scanly_staging",
            REDIS_URL="redis://redis:6379/0",
            FIREBASE_PROJECT_ID="sitesecura-staging",
            GOOGLE_APPLICATION_CREDENTIALS=str(tmp_path / "missing-sa.json"),
            NEXT_PUBLIC_APP_URL="https://staging.sitesecura.com",
            API_URL="https://staging.sitesecura.com/api",
            EMAIL_APP_URL="https://staging.sitesecura.com",
            EMAIL_PROVIDER="console",
        )
        rep_opt_a_missing = validate_staging_settings(
            cfg_opt_a,
            require_partner_payout_key=False,
            require_firebase_credentials=True,
            check_firebase_file_exists=True,
            raw_env={"NEXT_PUBLIC_FIREBASE_PROJECT_ID": "wrong-project"},
        )
        assert rep_opt_a_missing["ok"] is False
        assert any("does not exist" in e for e in rep_opt_a_missing["errors"])
        assert any("must match FIREBASE_PROJECT_ID" in e for e in rep_opt_a_missing["errors"])

        # 3. Runtime Firebase Admin fails closed when staging file is absent
        from app.services import firebase_admin as fb_mod
        monkeypatch.setattr(fb_mod.settings, "FIREBASE_CLIENT_EMAIL", None)
        monkeypatch.setattr(fb_mod.settings, "FIREBASE_PRIVATE_KEY", None)
        monkeypatch.setattr(fb_mod.settings, "FIREBASE_SERVICE_ACCOUNT_PATH", None)
        monkeypatch.setattr(fb_mod.settings, "FIREBASE_CREDENTIALS_PATH", str(tmp_path / "missing-sa.json"))
        monkeypatch.setattr(fb_mod.settings, "GOOGLE_APPLICATION_CREDENTIALS", None)
        monkeypatch.setattr(fb_mod.settings, "FIREBASE_PROJECT_ID", "sitesecura-staging")
        with pytest.raises(FirebaseConfigurationError, match="was not found"):
            get_firebase_app()
    finally:
        reset_firebase_app_state()


def test_staging_compose_enforces_eight_service_memory_and_cpu_limits():
    res = _render_staging_compose(image_prefix="scanly-staging", release_tag="staging-og6c1234")
    assert res.returncode == 0, res.stderr
    parsed = yaml.safe_load(res.stdout)
    svcs = parsed["services"]

    expected_mib = {
        "postgres": 512,
        "redis": 192,
        "api": 640,
        "worker": 640,
        "email_worker": 320,
        "beat": 256,
        "web": 640,
        "nginx": 128,
    }
    total_bytes = 0
    for name, mib in expected_mib.items():
        actual_bytes = int(svcs[name]["mem_limit"])
        assert actual_bytes == mib * 1024 * 1024, f"{name} mem_limit mismatch"
        assert float(svcs[name]["cpus"]) > 0
        total_bytes += actual_bytes

    # Total container ceiling must stay strictly under 4 GiB physical RAM (leaving ~768 MiB for OS/Nginx/Docker)
    assert total_bytes == 3328 * 1024 * 1024
    assert total_bytes < 4096 * 1024 * 1024


# ==============================================================================
# PHASE 4: STAGING MEDIA VOLUME BACKUP & RESTORE E2E TESTS
# ==============================================================================

def test_staging_media_backup_and_restore_e2e_and_safety_gates(tmp_path):
    suffix = uuid.uuid4().hex[:8]
    vol_name = f"og6c_test_staging_{suffix}_storage_media"
    bkp_dir = tmp_path / "staging-media-backups"
    posix_vol_bkp = _to_posix(bkp_dir)
    posix_root = _to_posix(ROOT_DIR)

    # 1. Negative safety gates (never allow production or non-staging volumes/destinations)
    for bad_vol in ("scanly_storage_media", "sitesecura_prod_storage_media", "random_volume"):
        r_bad_bkp = _run_bash(
            f"bash '{posix_root}/scripts/backup_media.sh' --volume '{bad_vol}' --backup-dir '{posix_vol_bkp}'"
        )
        assert r_bad_bkp.returncode != 0

        r_bad_rst = _run_bash(
            f"bash '{posix_root}/scripts/restore_media.sh' --backup '/tmp/fake.tar.gz' --target-volume '{bad_vol}' --confirm-restore '{bad_vol}' --yes"
        )
        assert r_bad_rst.returncode != 0

    bad_dest = _to_posix(tmp_path / "prod-backups")
    r_bad_dest = _run_bash(
        f"bash '{posix_root}/scripts/backup_media.sh' --volume '{vol_name}' --backup-dir '{bad_dest}'"
    )
    assert r_bad_dest.returncode != 0

    try:
        subprocess.run(["docker", "volume", "create", vol_name], check=True, capture_output=True)

        # Seed synthetic nested media files with specific bytes & executable/readonly permissions
        sample_a = f"hero-webp-{suffix}".encode()
        sample_b = f"thumb-png-{suffix}".encode()
        expected_hash_a = hashlib.sha256(sample_a).hexdigest()
        expected_hash_b = hashlib.sha256(sample_b).hexdigest()

        subprocess.run(
            [
                "docker", "run", "--rm", "-v", f"{vol_name}:/data", "alpine:latest",
                "sh", "-c",
                f"mkdir -p /data/blog/2026/12 && "
                f"printf '%s' '{sample_a.decode()}' > /data/blog/2026/12/hero.webp && chmod 640 /data/blog/2026/12/hero.webp && "
                f"printf '%s' '{sample_b.decode()}' > /data/blog/thumb.png && chmod 600 /data/blog/thumb.png",
            ],
            check=True,
            capture_output=True,
        )

        # 2. Backup #1
        b1 = _run_bash(
            f"bash '{posix_root}/scripts/backup_media.sh' --volume '{vol_name}' --backup-dir '{posix_vol_bkp}' --retention-days 0 --keep-min-backups 2"
        )
        assert b1.returncode == 0, f"backup_media.sh failed:\n{b1.stdout}\n{b1.stderr}"
        archives = sorted(bkp_dir.glob("sitesecura_staging_media_*.tar.gz"))
        assert len(archives) == 1
        arc1 = archives[0]
        assert Path(f"{arc1}.sha256").is_file()
        assert Path(f"{arc1}.meta").is_file()

        # Verify source volume remains untouched after backup
        check_src = subprocess.run(
            ["docker", "run", "--rm", "-v", f"{vol_name}:/data:ro", "alpine:latest", "sha256sum", "/data/blog/2026/12/hero.webp", "/data/blog/thumb.png"],
            check=True, capture_output=True, text=True,
        ).stdout
        assert expected_hash_a in check_src
        assert expected_hash_b in check_src

        # 3. Backup #2 & #3 (>1s apart for unique timestamp names) verifying KEEP_MIN_BACKUPS=2 retention safety
        time.sleep(1.1)
        b2 = _run_bash(
            f"bash '{posix_root}/scripts/backup_media.sh' --volume '{vol_name}' --backup-dir '{posix_vol_bkp}' --retention-days 0 --keep-min-backups 2"
        )
        assert b2.returncode == 0
        assert len(list(bkp_dir.glob("sitesecura_staging_media_*.tar.gz"))) == 2

        # 4. Corrupt checksum negative test for restore
        tamper_arc = bkp_dir / "tampered.tar.gz"
        shutil.copy2(arc1, tamper_arc)
        Path(f"{tamper_arc}.sha256").write_text("0" * 64 + "  tampered.tar.gz\n", encoding="utf-8")
        r_tamper = _run_bash(
            f"bash '{posix_root}/scripts/restore_media.sh' --backup '{_to_posix(tamper_arc)}' --target-volume '{vol_name}' --confirm-restore '{vol_name}' --yes"
        )
        assert r_tamper.returncode != 0
        assert "checksum mismatch" in r_tamper.stderr.lower()

        # Mismatched --confirm-restore negative test
        r_mismatch = _run_bash(
            f"bash '{posix_root}/scripts/restore_media.sh' --backup '{_to_posix(arc1)}' --target-volume '{vol_name}' --confirm-restore 'wrong_vol' --yes"
        )
        assert r_mismatch.returncode != 0

        # 5. Simulate volume data loss/corruption, restore from Backup #1, verify exact hash & permissions
        subprocess.run(
            ["docker", "run", "--rm", "-v", f"{vol_name}:/data", "alpine:latest", "sh", "-c", "rm -rf /data/* && echo corrupted > /data/bad.txt"],
            check=True, capture_output=True,
        )
        r_ok = _run_bash(
            f"bash '{posix_root}/scripts/restore_media.sh' --backup '{_to_posix(arc1)}' --target-volume '{vol_name}' --confirm-restore '{vol_name}' --yes"
        )
        assert r_ok.returncode == 0, f"restore_media.sh failed:\n{r_ok.stdout}\n{r_ok.stderr}"

        restored_info = subprocess.run(
            [
                "docker", "run", "--rm", "-v", f"{vol_name}:/data:ro", "alpine:latest",
                "sh", "-c",
                "test ! -e /data/bad.txt && sha256sum /data/blog/2026/12/hero.webp /data/blog/thumb.png && stat -c '%a' /data/blog/2026/12/hero.webp /data/blog/thumb.png",
            ],
            check=True, capture_output=True, text=True,
        ).stdout
        assert expected_hash_a in restored_info
        assert expected_hash_b in restored_info
        assert "640" in restored_info
        assert "600" in restored_info
    finally:
        subprocess.run(["docker", "volume", "rm", "-f", vol_name], capture_output=True)


# ==============================================================================
# PHASE 5: CLEAN ALLOWLISTED RELEASE EXPORT & CLOSURE TESTS
# ==============================================================================

def test_clean_release_exporter_excludes_secrets_and_is_deterministic(tmp_path):
    out_a = tmp_path / "exp_a"
    out_b = tmp_path / "exp_b"
    meta_a = export_staging_release(output_dir=out_a, release_id="testdet-001", build_images=False)
    meta_b = export_staging_release(output_dir=out_b, release_id="testdet-001", build_images=False)

    assert meta_a["secrets_included"] is False
    assert meta_a["release_tag"] == "staging-testdet-001"
    assert meta_a["archive_sha256"] == meta_b["archive_sha256"]
    assert meta_a["dependency_closure"]["alembic_migrations_verified"] >= 30
    assert meta_a["dependency_closure"]["static_og_assets_verified"] >= 15
    assert (out_a / "src" / "docs" / "releases" / "PRODUCTION_RELEASE_MANIFEST.md").is_file()
    assert not (out_a / "src" / "docs" / "deployment" / "PHASE1J_RELEASE_MANIFEST.csv").exists()
    assert run_exclusion_scan(out_a / "src") == []

    # Simulated leaked secret inside exported src MUST fail exclusion scan
    (out_a / "src" / ".env").write_text("SECRET_KEY=leaked\n", encoding="utf-8")
    violations = run_exclusion_scan(out_a / "src")
    assert any(".env" in v for v in violations)
