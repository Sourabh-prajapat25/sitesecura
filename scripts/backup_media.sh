#!/usr/bin/env bash
# ==============================================================================
# SiteSecura - Isolated Staging CMS Media Backup Script (Phase OG6C)
# Archives an explicit staging `storage_media` Docker volume read-only into
# timestamped compressed tarballs preserving directory structure & permissions,
# with SHA-256 verification and safe KEEP_MIN_BACKUPS retention pruning.
# Strictly refuses production or unexpected volume names and requires an
# explicit staging backup directory.
# ==============================================================================

set -euo pipefail

MEDIA_VOLUME="${MEDIA_VOLUME:-}"
BACKUP_DIR="${BACKUP_DIR:-}"
RETENTION_DAYS="${RETENTION_DAYS:-14}"
KEEP_MIN_BACKUPS="${KEEP_MIN_BACKUPS:-3}"
HELPER_IMAGE="${HELPER_IMAGE:-alpine:latest}"

usage() {
    cat <<EOF
Usage: $0 --volume <staging_storage_media_volume> --backup-dir <explicit_staging_dir> [--retention-days <N>] [--keep-min-backups <N>]

Safety rules:
  - Production volume names (e.g. 'scanly_storage_media' or '*prod*') are strictly refused.
  - Unexpected volume names not matching '*staging*storage_media' are refused.
  - Requires an explicit staging destination directory containing 'staging'.
  - Mounts volume read-only; never mutates or deletes the source volume.
EOF
}

while [[ $# -gt 0 ]]; do
    case "$1" in
        --volume)
            MEDIA_VOLUME="${2:-}"
            shift 2
            ;;
        --backup-dir)
            BACKUP_DIR="${2:-}"
            shift 2
            ;;
        --retention-days)
            RETENTION_DAYS="${2:-}"
            shift 2
            ;;
        --keep-min-backups)
            KEEP_MIN_BACKUPS="${2:-}"
            shift 2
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

if [[ -z "${MEDIA_VOLUME}" ]]; then
    echo "[ERROR] --volume (or MEDIA_VOLUME) is required." >&2
    exit 1
fi

VOLUME_LOWER="$(printf '%s' "${MEDIA_VOLUME}" | tr '[:upper:]' '[:lower:]')"
if [[ "${VOLUME_LOWER}" == "scanly_storage_media" || "${VOLUME_LOWER}" == *"prod"* ]]; then
    echo "[ERROR] Refusing production volume '${MEDIA_VOLUME}'. Only isolated staging volumes are permitted." >&2
    exit 1
fi
if [[ ! "${VOLUME_LOWER}" =~ staging.*storage_media$ ]]; then
    echo "[ERROR] Unexpected volume name '${MEDIA_VOLUME}'. Expected explicit staging media volume ending in 'storage_media' (e.g. 'sitesecura-staging_storage_media')." >&2
    exit 1
fi

if [[ -z "${BACKUP_DIR}" ]]; then
    echo "[ERROR] Explicit --backup-dir (or BACKUP_DIR) staging destination is required." >&2
    exit 1
fi

BACKUP_DIR_LOWER="$(printf '%s' "${BACKUP_DIR}" | tr '[:upper:]' '[:lower:]')"
if [[ "${BACKUP_DIR_LOWER}" == *"prod"* || "${BACKUP_DIR_LOWER}" != *"staging"* ]]; then
    echo "[ERROR] Backup destination '${BACKUP_DIR}' must be an explicit staging directory path (containing 'staging' and not 'prod')." >&2
    exit 1
fi

if ! docker volume inspect "${MEDIA_VOLUME}" >/dev/null 2>&1; then
    echo "[ERROR] Staging Docker volume '${MEDIA_VOLUME}' does not exist." >&2
    exit 1
fi

mkdir -p "${BACKUP_DIR}"
chmod 700 "${BACKUP_DIR}" || true
if [[ ! -w "${BACKUP_DIR}" ]]; then
    echo "[ERROR] Backup directory '${BACKUP_DIR}' is not writable." >&2
    exit 1
fi

BACKUP_DIR_ABS="$(cd "${BACKUP_DIR}" && pwd)"
BACKUP_DIR_DOCKER="${BACKUP_DIR_ABS}"
if command -v cygpath >/dev/null 2>&1; then
    BACKUP_DIR_DOCKER="$(cygpath -m "${BACKUP_DIR_ABS}")"
fi

TIMESTAMP="$(date -u '+%Y%m%d_%H%M%SZ')"
TIMESTAMP_UTC="$(date -u '+%Y-%m-%dT%H:%M:%SZ')"
ARCHIVE_BASENAME="sitesecura_staging_media_${TIMESTAMP}.tar.gz"
ARCHIVE_FILE="${BACKUP_DIR_ABS}/${ARCHIVE_BASENAME}"
ARCHIVE_TMP_BASENAME="${ARCHIVE_BASENAME}.tmp.$$"
ARCHIVE_TMP="${BACKUP_DIR_ABS}/${ARCHIVE_TMP_BASENAME}"

cleanup_tmp() {
    rm -f "${ARCHIVE_TMP}"
}
trap cleanup_tmp EXIT

echo "=== SiteSecura Staging Media Backup Starting: ${TIMESTAMP_UTC} ==="
echo "Source Volume : ${MEDIA_VOLUME} (read-only)"
echo "Destination   : ${ARCHIVE_FILE}"

MSYS2_ARG_CONV_EXCL="/source:/backup:${MEDIA_VOLUME}:" \
MSYS_NO_PATHCONV=1 \
docker run --rm \
    -v "${MEDIA_VOLUME}:/source:ro" \
    -v "${BACKUP_DIR_DOCKER}:/backup" \
    "${HELPER_IMAGE}" \
    tar -czpf "/backup/${ARCHIVE_TMP_BASENAME}" -C /source .

if [[ ! -f "${ARCHIVE_TMP}" ]]; then
    echo "[ERROR] Archive creation failed: '${ARCHIVE_TMP}' not produced." >&2
    exit 1
fi

if ! gzip -t "${ARCHIVE_TMP}" 2>/dev/null || ! tar -tzf "${ARCHIVE_TMP}" >/dev/null 2>&1; then
    echo "[ERROR] Archive integrity check failed for '${ARCHIVE_TMP}'." >&2
    exit 1
fi

FILE_COUNT="$(tar -tzf "${ARCHIVE_TMP}" | grep -cv '/$' || true)"
mv "${ARCHIVE_TMP}" "${ARCHIVE_FILE}"
chmod 600 "${ARCHIVE_FILE}" || true

if command -v sha256sum >/dev/null 2>&1; then
    CHECKSUM_VALUE="$(sha256sum "${ARCHIVE_FILE}" | awk '{print $1}')"
elif command -v shasum >/dev/null 2>&1; then
    CHECKSUM_VALUE="$(shasum -a 256 "${ARCHIVE_FILE}" | awk '{print $1}')"
else
    CHECKSUM_VALUE="$(openssl dgst -sha256 "${ARCHIVE_FILE}" | awk '{print $NF}')"
fi

SIZE_BYTES="$(wc -c < "${ARCHIVE_FILE}" | tr -d '[:space:]')"
printf '%s  %s\n' "${CHECKSUM_VALUE}" "${ARCHIVE_BASENAME}" > "${ARCHIVE_FILE}.sha256"
chmod 600 "${ARCHIVE_FILE}.sha256" || true

cat > "${ARCHIVE_FILE}.meta" <<EOF
ARCHIVE_FILE='${ARCHIVE_BASENAME}'
TIMESTAMP_UTC='${TIMESTAMP_UTC}'
MEDIA_VOLUME='${MEDIA_VOLUME}'
ARCHIVE_FORMAT='tar_gz_preserve_perms'
FILE_COUNT='${FILE_COUNT}'
SIZE_BYTES='${SIZE_BYTES}'
SHA256='${CHECKSUM_VALUE}'
EOF
chmod 600 "${ARCHIVE_FILE}.meta" || true

echo "Backup verified: ${ARCHIVE_FILE} (${SIZE_BYTES} bytes, files=${FILE_COUNT}, sha256=${CHECKSUM_VALUE})"

# Safe retention pruning: ALWAYS preserve at least KEEP_MIN_BACKUPS newest archives
if [[ "${RETENTION_DAYS}" =~ ^[0-9]+$ && "${KEEP_MIN_BACKUPS}" =~ ^[0-9]+$ ]]; then
    mapfile -t ALL_BACKUPS < <(ls -1t "${BACKUP_DIR_ABS}"/sitesecura_staging_media_*.tar.gz 2>/dev/null || true)
    TOTAL_COUNT="${#ALL_BACKUPS[@]}"
    if [[ "${TOTAL_COUNT}" -gt "${KEEP_MIN_BACKUPS}" ]]; then
        for ((idx=KEEP_MIN_BACKUPS; idx<TOTAL_COUNT; idx++)); do
            candidate="${ALL_BACKUPS[$idx]}"
            if find "${candidate}" -maxdepth 0 -type f -mtime +"${RETENTION_DAYS}" | grep -q .; then
                echo "Pruning expired media backup beyond retention (${RETENTION_DAYS}d, keeping >=${KEEP_MIN_BACKUPS}): $(basename "${candidate}")"
                rm -f "${candidate}" "${candidate}.sha256" "${candidate}.meta"
            fi
        done
    fi
fi

echo "=== Staging Media Backup Completed Successfully ==="
