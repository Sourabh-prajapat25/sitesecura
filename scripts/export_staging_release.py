#!/usr/bin/env python3
"""
SiteSecura OG6C — Clean Allowlisted Staging Release Exporter, Dependency Closure
Validator, Exclusion Scanner & Isolated Docker Image Builder (Approach A).

Assembles a clean staging release directory OUTSIDE the primary Git working tree,
verifies zero forbidden/secret/WIP artifacts, proves dependency closure across
Dockerfiles, Compose, Next.js build inputs, static OG assets, Python/scanner
sources, and Alembic migrations, produces deterministic SHA-256 manifests and a
reproducible tarball, and optionally builds all three staging Docker images
strictly from the clean exported source tree.
"""
from __future__ import annotations

import argparse
import ast
import gzip
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


DEFAULT_REPO_ROOT = Path(__file__).resolve().parent.parent

ALLOWLIST_ROOT_FILES: tuple[str, ...] = (
    "docker-compose.prod.yml",
    "docker-compose.staging.override.yml",
    ".env.staging.example",
    "docs/releases/PRODUCTION_RELEASE_MANIFEST.md",
)

ALLOWLIST_INFRA_FILES: tuple[str, ...] = (
    "infra/Dockerfile.api",
    "infra/Dockerfile.worker",
    "infra/Dockerfile.web",
    "infra/nginx.staging.conf",
    "infra/nginx.prod.conf",
)

ALLOWLIST_SCRIPT_FILES: tuple[str, ...] = (
    "scripts/deploy.sh",
    "scripts/rollback.sh",
    "scripts/backup_postgres.sh",
    "scripts/restore_postgres.sh",
    "scripts/backup_reports.sh",
    "scripts/backup_media.sh",
    "scripts/restore_media.sh",
    "scripts/healthcheck.sh",
    "scripts/validate_staging_config.py",
)

ALLOWLIST_WEB_ROOT_FILES: tuple[str, ...] = (
    "apps/web/package.json",
    "apps/web/package-lock.json",
    "apps/web/next.config.mjs",
    "apps/web/tsconfig.json",
    "apps/web/tailwind.config.ts",
    "apps/web/postcss.config.js",
    "apps/web/.eslintrc.json",
)

ALLOWLIST_API_ROOT_FILES: tuple[str, ...] = (
    "apps/api/main.py",
    "apps/api/requirements.txt",
    "apps/api/alembic.ini",
)

ALLOWLIST_DIR_PREFIXES: tuple[str, ...] = (
    "apps/api/app",
    "apps/api/alembic",
    "apps/web/src",
    "apps/web/public",
    "scanner",
)

SKIP_DIR_NAMES: frozenset[str] = frozenset(
    {
        "__pycache__",
        ".pytest_cache",
        "node_modules",
        ".next",
        ".git",
        "test-results",
        "artifacts",
        "scratch",
        "storage",
    }
)

FORBIDDEN_EXACT_NAMES: frozenset[str] = frozenset(
    {
        ".env",
        ".env.local",
        ".env.production",
        ".env.staging",
        ".env.development",
        "firebase-service-account.json",
        "firebase-staging-sa.json",
        "scanly_backup.sql",
    }
)

FORBIDDEN_SUBSTRINGS: tuple[str, ...] = (
    "sitesecura-github-cleanup",
    "phase_5_article_drafts",
    "celerybeat-schedule",
    "compose.badge-",
)

FORBIDDEN_SUFFIXES: tuple[str, ...] = (
    ".sqlite3",
    ".sqlite",
    ".db",
    ".log",
    ".bak",
    ".dat",
    ".dir",
)

EXECUTABLE_SUFFIXES: tuple[str, ...] = (".sh",)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def is_forbidden_relpath(rel_posix: str) -> Optional[str]:
    low = rel_posix.lower()
    parts = [p.lower() for p in Path(rel_posix).parts]
    name = parts[-1] if parts else ""

    if any(p in SKIP_DIR_NAMES for p in parts):
        return f"forbidden cache/build/runtime directory in '{rel_posix}'"
    if name in FORBIDDEN_EXACT_NAMES:
        return f"forbidden secret or dump filename '{name}' at '{rel_posix}'"
    if name.startswith(".env") and name not in (".env.staging.example",):
        return f"forbidden env file '{rel_posix}'"
    if "firebase" in name and name.endswith(".json"):
        return f"forbidden Firebase credential JSON '{rel_posix}'"
    for sub in FORBIDDEN_SUBSTRINGS:
        if sub in low:
            return f"forbidden workspace artifact marker '{sub}' in '{rel_posix}'"
    for suf in FORBIDDEN_SUFFIXES:
        if low.endswith(suf):
            return f"forbidden suffix '{suf}' in '{rel_posix}'"
    return None


def collect_allowlisted_files(repo_root: Path) -> List[str]:
    selected: set[str] = set()

    for rel in (
        *ALLOWLIST_ROOT_FILES,
        *ALLOWLIST_INFRA_FILES,
        *ALLOWLIST_SCRIPT_FILES,
        *ALLOWLIST_WEB_ROOT_FILES,
        *ALLOWLIST_API_ROOT_FILES,
    ):
        candidate = repo_root / rel
        if not candidate.is_file():
            raise FileNotFoundError(f"Required allowlisted file missing in repository: {rel}")
        selected.add(rel)

    for dir_rel in ALLOWLIST_DIR_PREFIXES:
        base = repo_root / dir_rel
        if not base.is_dir():
            raise FileNotFoundError(f"Required allowlisted directory missing in repository: {dir_rel}")
        for root, dirs, files in os.walk(base):
            dirs[:] = sorted(d for d in dirs if d not in SKIP_DIR_NAMES and not d.startswith("."))
            for fname in sorted(files):
                fpath = Path(root) / fname
                rel_posix = fpath.relative_to(repo_root).as_posix()
                reason = is_forbidden_relpath(rel_posix)
                if reason:
                    raise ValueError(f"Allowlisted tree contains forbidden file ({reason})")
                selected.add(rel_posix)

    return sorted(selected)


def run_exclusion_scan(export_src_dir: Path) -> List[str]:
    violations: List[str] = []
    for root, dirs, files in os.walk(export_src_dir):
        for d in sorted(dirs):
            rel_d = (Path(root) / d).relative_to(export_src_dir).as_posix()
            if d.lower() in SKIP_DIR_NAMES or any(sub in rel_d.lower() for sub in FORBIDDEN_SUBSTRINGS):
                violations.append(f"Forbidden directory present: {rel_d}")
        for fname in sorted(files):
            rel_f = (Path(root) / fname).relative_to(export_src_dir).as_posix()
            reason = is_forbidden_relpath(rel_f)
            if reason:
                violations.append(reason)
    return violations


def _resolve_ts_import(base_src: Path, importer: Path, spec: str) -> Optional[Path]:
    if spec.startswith("@/"):
        target_base = base_src / "apps" / "web" / "src" / spec[2:]
    elif spec.startswith("."):
        target_base = importer.parent / spec
    else:
        return Path("__external__")

    candidates = [
        target_base,
        Path(f"{target_base}.ts"),
        Path(f"{target_base}.tsx"),
        Path(f"{target_base}.js"),
        Path(f"{target_base}.jsx"),
        Path(f"{target_base}.mjs"),
        Path(f"{target_base}.css"),
        target_base / "index.ts",
        target_base / "index.tsx",
        target_base / "index.js",
    ]
    for cand in candidates:
        if cand.is_file():
            return cand
    return None


def validate_dependency_closure(export_src_dir: Path) -> Dict[str, Any]:
    errors: List[str] = []
    checks: Dict[str, Any] = {}

    # 1. Dockerfile COPY sources exist
    dockerfile_checks: List[str] = []
    for df_rel in ("infra/Dockerfile.api", "infra/Dockerfile.worker", "infra/Dockerfile.web"):
        df_path = export_src_dir / df_rel
        if not df_path.is_file():
            errors.append(f"Missing Dockerfile: {df_rel}")
            continue
        for line in df_path.read_text(encoding="utf-8").splitlines():
            m = re.match(r"^\s*COPY(?:\s+--from=\S+)?\s+([^\s]+)\s+([^\s]+)", line)
            if not m or "--from=" in line:
                continue
            src_pattern = m.group(1)
            matches = list(export_src_dir.glob(src_pattern))
            if not matches:
                errors.append(f"{df_rel}: COPY source pattern '{src_pattern}' resolved to nothing in export")
            else:
                dockerfile_checks.append(f"{df_rel}:{src_pattern}")
    checks["dockerfile_copy_sources_verified"] = len(dockerfile_checks)

    # 2. Compose & Script references
    compose_required = [
        "docker-compose.prod.yml",
        "docker-compose.staging.override.yml",
        "infra/nginx.staging.conf",
        ".env.staging.example",
        *ALLOWLIST_SCRIPT_FILES,
    ]
    missing_compose_refs = [p for p in compose_required if not (export_src_dir / p).is_file()]
    if missing_compose_refs:
        errors.append(f"Missing Compose/script files: {missing_compose_refs}")
    checks["compose_and_script_refs"] = len(compose_required) - len(missing_compose_refs)

    # 3. Alembic linear revision chain check
    versions_dir = export_src_dir / "apps" / "api" / "alembic" / "versions"
    revisions: Dict[str, Optional[str]] = {}
    for mig in sorted(versions_dir.glob("*.py")):
        txt = mig.read_text(encoding="utf-8")
        rev_m = re.search(r"^revision(?:\s*:\s*[^=]+)?\s*=\s*['\"]([^'\"]+)['\"]", txt, re.M)
        down_m = re.search(r"^down_revision(?:\s*:\s*[^=]+)?\s*=\s*(None|['\"][^'\"]+['\"])", txt, re.M)
        if not rev_m:
            errors.append(f"Alembic migration missing revision identifier: {mig.name}")
            continue
        rev = rev_m.group(1)
        down_raw = down_m.group(1) if down_m else "MISSING"
        down_val = None if down_raw == "None" else down_raw.strip("'\"")
        revisions[rev] = down_val
    for rev, down_val in revisions.items():
        if down_val is not None and down_val not in revisions:
            errors.append(f"Alembic migration '{rev}' references missing down_revision '{down_val}'")
    checks["alembic_migrations_verified"] = len(revisions)

    # 4. Static OG image & brand references
    seo_path = export_src_dir / "apps" / "web" / "src" / "lib" / "seo.ts"
    seo_txt = seo_path.read_text(encoding="utf-8")
    og_paths = sorted(set(re.findall(r'path:\s*"(/og/[^"]+)"', seo_txt)))
    missing_og = [p for p in og_paths if not (export_src_dir / "apps" / "web" / "public" / p.lstrip("/")).is_file()]
    if missing_og:
        errors.append(f"Missing static OG assets referenced in seo.ts: {missing_og}")
    checks["static_og_assets_verified"] = len(og_paths)

    # 5. Next.js build inputs + internal TS/TSX import closure
    pkg_json = json.loads((export_src_dir / "apps" / "web" / "package.json").read_text(encoding="utf-8"))
    if "build" not in pkg_json.get("scripts", {}):
        errors.append("apps/web/package.json missing 'build' script")

    import_pattern = re.compile(r"""(?:from|import)\s+['"]([^'"]+)['"]""")
    missing_ts_imports: List[str] = []
    ts_files_checked = 0
    for ts_file in sorted((export_src_dir / "apps" / "web" / "src").rglob("*")):
        if ts_file.suffix not in (".ts", ".tsx"):
            continue
        ts_files_checked += 1
        content = ts_file.read_text(encoding="utf-8")
        for match in import_pattern.findall(content):
            resolved = _resolve_ts_import(export_src_dir, ts_file, match)
            if resolved is None:
                rel_importer = ts_file.relative_to(export_src_dir).as_posix()
                missing_ts_imports.append(f"{rel_importer} -> {match}")
    if missing_ts_imports:
        errors.append(f"Unresolved Next.js local imports: {missing_ts_imports[:10]}")
    checks["web_ts_files_checked"] = ts_files_checked

    # 6. Python AST parse check for all API + scanner modules
    py_checked = 0
    for root_rel in ("apps/api", "scanner"):
        for py_file in sorted((export_src_dir / root_rel).rglob("*.py")):
            py_checked += 1
            try:
                ast.parse(py_file.read_text(encoding="utf-8"), filename=str(py_file))
            except SyntaxError as exc:
                errors.append(f"Python syntax error in {py_file.relative_to(export_src_dir).as_posix()}: {exc}")
    checks["python_files_ast_verified"] = py_checked

    if errors:
        raise ValueError("Dependency closure verification failed:\n- " + "\n- ".join(errors))
    return checks


def write_deterministic_tarball(export_src_dir: Path, archive_path: Path, files: List[str]) -> str:
    archive_path.parent.mkdir(parents=True, exist_ok=True)
    fixed_mtime = 1766500000
    with archive_path.open("wb") as raw_fh:
        with gzip.GzipFile(filename=archive_path.name, mode="wb", compresslevel=9, fileobj=raw_fh, mtime=fixed_mtime) as gz_fh:
            with tarfile.open(fileobj=gz_fh, mode="w") as tar:
                for rel in sorted(files):
                    src_file = export_src_dir / rel
                    data = src_file.read_bytes()
                    if rel.endswith(EXECUTABLE_SUFFIXES) or (rel.endswith(".py") and rel.startswith("scripts/")):
                        mode = 0o755
                    else:
                        mode = 0o644
                    info = tarfile.TarInfo(name=rel)
                    info.size = len(data)
                    info.mode = mode
                    info.uid = 0
                    info.gid = 0
                    info.uname = "root"
                    info.gname = "root"
                    info.mtime = fixed_mtime
                    tar.addfile(info, io.BytesIO(data))
    digest = sha256_file(archive_path)
    Path(f"{archive_path}.sha256").write_text(f"{digest}  {archive_path.name}\n", encoding="utf-8")
    return digest


def _git_info(repo_root: Path) -> Tuple[str, str]:
    try:
        branch = subprocess.check_output(["git", "rev-parse", "--abbrev-ref", "HEAD"], cwd=str(repo_root), text=True).strip()
        commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=str(repo_root), text=True).strip()
        return branch, commit
    except Exception:
        return "unknown", "nogit"


def build_staging_images(export_src_dir: Path, image_prefix: str, release_tag: str) -> Dict[str, Any]:
    build_env_file = export_src_dir / ".env.staging.example"
    cmd_env = os.environ.copy()
    cmd_env["IMAGE_PREFIX"] = image_prefix
    cmd_env["RELEASE_TAG"] = release_tag
    cmd_env["ENV_FILE"] = str(build_env_file)
    cmd_env["COMPOSE_PROJECT_NAME"] = "sitesecura-staging-build"

    compose_cmd = [
        "docker", "compose",
        "-p", "sitesecura-staging-build",
        "--env-file", str(build_env_file),
        "-f", str(export_src_dir / "docker-compose.prod.yml"),
        "-f", str(export_src_dir / "docker-compose.staging.override.yml"),
    ]
    subprocess.run([*compose_cmd, "build", "api", "worker", "web"], cwd=str(export_src_dir), env=cmd_env, check=True)

    records: Dict[str, Any] = {}
    for component in ("api", "worker", "web"):
        ref = f"{image_prefix}-{component}:{release_tag}"
        inspect_raw = subprocess.check_output(["docker", "image", "inspect", ref], text=True)
        info = json.loads(inspect_raw)[0]
        records[component] = {
            "image_ref": ref,
            "image_id": info.get("Id", ""),
            "size_bytes": info.get("Size", 0),
            "architecture": info.get("Architecture", ""),
            "os": info.get("Os", ""),
            "repo_digests": info.get("RepoDigests", []),
        }
    return records


def export_staging_release(
    *,
    repo_root: Path = DEFAULT_REPO_ROOT,
    output_dir: Optional[Path] = None,
    release_id: Optional[str] = None,
    image_prefix: str = "scanly-staging",
    build_images: bool = False,
) -> Dict[str, Any]:
    branch, commit = _git_info(repo_root)
    short_sha = commit[:7] if commit != "nogit" else "nogit"
    ts_compact = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")

    clean_release_id = (release_id or f"{short_sha}-{ts_compact}").strip()
    if clean_release_id in ("", "staging", "latest"):
        raise ValueError(f"Forbidden floating release_id: {clean_release_id!r}")
    release_tag = f"staging-{clean_release_id}" if not clean_release_id.startswith("staging-") else clean_release_id

    target_root = output_dir or (repo_root.parent / "scanly-staging-release" / release_tag)
    export_src_dir = target_root / "src"
    if export_src_dir.exists():
        shutil.rmtree(export_src_dir)
    export_src_dir.mkdir(parents=True, exist_ok=True)

    included_files = collect_allowlisted_files(repo_root)
    file_manifest: List[Dict[str, Any]] = []
    sha_lines: List[str] = []
    for rel in included_files:
        src = repo_root / rel
        dst = export_src_dir / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
        digest = sha256_file(dst)
        size = dst.stat().st_size
        file_manifest.append({"path": rel, "sha256": digest, "size_bytes": size})
        sha_lines.append(f"{digest}  {rel}")

    exclusion_violations = run_exclusion_scan(export_src_dir)
    if exclusion_violations:
        raise ValueError("Exclusion scan failed:\n- " + "\n- ".join(exclusion_violations))

    closure_checks = validate_dependency_closure(export_src_dir)

    archive_path = target_root / f"sitesecura-{release_tag}.tar.gz"
    archive_sha256 = write_deterministic_tarball(export_src_dir, archive_path, included_files)

    (target_root / "file-manifest.json").write_text(json.dumps(file_manifest, indent=2), encoding="utf-8")
    (target_root / "file-manifest.sha256").write_text("\n".join(sha_lines) + "\n", encoding="utf-8")
    (target_root / "dependency-closure-report.json").write_text(
        json.dumps({"exclusion_violations": 0, "checks": closure_checks}, indent=2),
        encoding="utf-8",
    )

    docker_images: Dict[str, Any] = {}
    if build_images:
        docker_images = build_staging_images(export_src_dir, image_prefix, release_tag)

    metadata = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "git_branch": branch,
        "git_commit": commit,
        "image_prefix": image_prefix,
        "release_id": clean_release_id,
        "release_tag": release_tag,
        "included_file_count": len(file_manifest),
        "archive_file": archive_path.name,
        "archive_sha256": archive_sha256,
        "archive_size_bytes": archive_path.stat().st_size,
        "dependency_closure": closure_checks,
        "docker_images": docker_images,
        "secrets_included": False,
    }
    (target_root / "release-metadata.json").write_text(json.dumps(metadata, indent=2), encoding="utf-8")
    return metadata


def main() -> int:
    parser = argparse.ArgumentParser(description="Export clean allowlisted SiteSecura staging release artifact.")
    parser.add_argument("--release-id", help="Immutable release identifier suffix (e.g. b68fa8a-20261223)")
    parser.add_argument("--output-dir", type=Path, help="Detached output directory outside Git tree")
    parser.add_argument("--image-prefix", default="scanly-staging", help="Staging Docker image prefix (default: scanly-staging)")
    parser.add_argument("--build-images", action="store_true", help="Build api, worker, and web Docker images strictly from clean export")
    args = parser.parse_args()

    result = export_staging_release(
        output_dir=args.output_dir,
        release_id=args.release_id,
        image_prefix=args.image_prefix,
        build_images=args.build_images,
    )
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
