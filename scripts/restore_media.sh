#!/usr/bin/env bash
# ==============================================================================
# SiteSecura - Operator-Authorized Staging CMS Media Restore Script (Phase OG6C)
# Requires explicit --backup, --target-volume, --confirm-restore <target_volume>,
# mandatory SHA-256 verification, gzip/tar integrity check, and strictly refuses
# production or non-staging volume names.
# ==============================================================================

set -euo pipefail

BACKUP_FILE=""
TARGET_VOLUME=""
CONFIRM_VOLUME=""
AUTO_YES=0
HELPER_IMAGE="${HELPER_IMAGE:-alpine:latest}"

usage() {
    cat <<EOF
Usage: $0 --backup <archive.tar.gz> --target-volume <staging_volume> --confirm-restore <staging_volume> [--yes] [--helper-image <image>]

Strict safety rules:
  - Requires --confirm-restore matching --target-volume identically.
  - Never permits restoring into production volumes ('scanly_storage_media' or '*prod*').
  - Target volume must follow explicit staging pattern '*staging*storage_media' and already exist.
  - Verifies mandatory <archive>.sha256, gzip integrity, and tar listing before extracting.
EOF
}

while [[ $# -gt 0 ]]; do
    case "$1" in
        --backup)
            BACKUP_FILE="${2:-}"
            shift 2
            ;;
        --target-volume)
            TARGET_VOLUME="${2:-}"
            shift 2
            ;;
        --confirm-restore)
            CONFIRM_VOLUME="${2:-}"
            shift 2
            ;;
        -y|--yes)
            AUTO_YES=1
            shift
            ;;
        --helper-image)
            HELPER_IMAGE="${2:-}"
            shift 2
            ;;
        -h|--help)
            usage
            exit 0
            ;;
        *)
            echo "[ERROR] Unknown argument: $1" >&2
            usage >&2
            exit 1
            ;;
    esac
done

if [[ -z "${BACKUP_FILE}" || -z "${TARGET_VOLUME}" || -z "${CONFIRM_VOLUME}" ]]; then
    echo "[ERROR] Missing required arguments (--backup, --target-volume, --confirm-restore)." >&2
    usage >&2
    exit 1
fi

VOLUME_LOWER="$(printf '%s' "${TARGET_VOLUME}" | tr '[:upper:]' '[:lower:]')"
if [[ "${VOLUME_LOWER}" == "scanly_storage_media" || "${VOLUME_LOWER}" == *"prod"* ]]; then
    echo "[ERROR] Production volume restore ('${TARGET_VOLUME}') is strictly prohibited." >&2
    exit 1
fi
if [[ ! "${VOLUME_LOWER}" =~ staging.*storage_media$ ]]; then
    echo "[ERROR] Refusing unexpected target volume '${TARGET_VOLUME}'. Must match explicit staging '*staging*storage_media' pattern." >&2
    exit 1
fi

if [[ "${CONFIRM_VOLUME}" != "${TARGET_VOLUME}" ]]; then
    echo "[ERROR] --confirm-restore '${CONFIRM_VOLUME}' does not match --target-volume '${TARGET_VOLUME}'. Aborting." >&2
    exit 1
fi

if [[ ! -f "${BACKUP_FILE}" ]]; then
    echo "[ERROR] Backup archive '${BACKUP_FILE}' does not exist." >&2
    exit 1
fi

CHECKSUM_FILE="${BACKUP_FILE}.sha256"
if [[ ! -f "${CHECKSUM_FILE}" ]]; then
    echo "[ERROR] Mandatory checksum file '${CHECKSUM_FILE}' not found. Refusing unverified restore." >&2
    exit 1
fi

EXPECTED_HASH="$(awk '{print $1}' "${CHECKSUM_FILE}")"
if command -v sha256sum >/dev/null 2>&1; then
    ACTUAL_HASH="$(sha256sum "${BACKUP_FILE}" | awk '{print $1}')"
elif command -v shasum >/dev/null 2>&1; then
    ACTUAL_HASH="$(shasum -a 256 "${BACKUP_FILE}" | awk '{print $1}')"
else
    ACTUAL_HASH="$(openssl dgst -sha256 "${BACKUP_FILE}" | awk '{print $NF}')"
fi

if [[ -z "${EXPECTED_HASH}" || "${ACTUAL_HASH}" != "${EXPECTED_HASH}" ]]; then
    echo "[ERROR] SHA-256 checksum mismatch! Expected '${EXPECTED_HASH}', got '${ACTUAL_HASH}'." >&2
    exit 1
fi

if ! gzip -t "${BACKUP_FILE}" 2>/dev/null || ! tar -tzf "${BACKUP_FILE}" >/dev/null 2>&1; then
    echo "[ERROR] Archive '${BACKUP_FILE}' failed gzip/tar integrity verification." >&2
    exit 1
fi

if ! docker volume inspect "${TARGET_VOLUME}" >/dev/null 2>&1; then
    echo "[ERROR] Target staging volume '${TARGET_VOLUME}' does not exist." >&2
    exit 1
fi

if [[ "${AUTO_YES}" -ne 1 ]]; then
    EXPECTED_PHRASE="RESTORE MEDIA ${TARGET_VOLUME}"
    echo "CRITICAL: About to restore media archive '${BACKUP_FILE}' into staging volume '${TARGET_VOLUME}'."
    read -r -p "Type exact phrase '${EXPECTED_PHRASE}' to continue: " USER_PHRASE
    if [[ "${USER_PHRASE}" != "${EXPECTED_PHRASE}" ]]; then
        echo "Restore cancelled."
        exit 1
    fi
fi

BACKUP_DIR_ABS="$(cd "$(dirname "${BACKUP_FILE}")" && pwd)"
ARCHIVE_BASENAME="$(basename "${BACKUP_FILE}")"
BACKUP_DIR_DOCKER="${BACKUP_DIR_ABS}"
if command -v cygpath >/dev/null 2>&1; then
    BACKUP_DIR_DOCKER="$(cygpath -m "${BACKUP_DIR_ABS}")"
fi

echo "=== SiteSecura Staging Media Restore Starting ==="
MSYS2_ARG_CONV_EXCL="/target:/backup:${TARGET_VOLUME}:" \
MSYS_NO_PATHCONV=1 \
docker run --rm \
    -v "${TARGET_VOLUME}:/target" \
    -v "${BACKUP_DIR_DOCKER}:/backup:ro" \
    "${HELPER_IMAGE}" \
    sh -c "find /target -mindepth 1 -maxdepth 1 -exec rm -rf {} + && tar -xzpf \"/backup/${ARCHIVE_BASENAME}\" -C /target"

echo "=== Staging Media Restore Completed Successfully: volume='${TARGET_VOLUME}', sha256='${ACTUAL_HASH}' ==="
