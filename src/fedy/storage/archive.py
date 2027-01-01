from __future__ import annotations

import gzip
import hashlib
import json
import os
import re
import tempfile
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

_SOURCE_PATTERN = re.compile(r"^[a-zA-Z0-9][a-zA-Z0-9_-]*$")
_SHA256_PATTERN = re.compile(r"^[0-9a-f]{64}$")
_SAFE_TOKEN_PATTERN = re.compile(r"^[a-zA-Z0-9_-]+$")


class ArchiveIntegrityError(ValueError):
    """Raised when an archive file fails path, format, hash, or manifest verification."""


class ArchiveExistsError(FileExistsError):
    """Raised when attempting to overwrite an immutable archive batch file."""


def _ensure_utc(value: datetime) -> datetime:
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("Timestamp must be timezone-aware (UTC ISO-8601)")
    return value.astimezone(UTC)


def _format_utc_compact(value: datetime) -> str:
    return _ensure_utc(value).strftime("%Y%m%dT%H%M%SZ")


def _format_utc_iso(value: datetime) -> str:
    utc_dt = _ensure_utc(value)
    if utc_dt.microsecond:
        return utc_dt.isoformat().replace("+00:00", "Z")
    return utc_dt.strftime("%Y-%m-%dT%H:%M:%SZ")


def _validate_source_name(value: str) -> str:
    if not _SOURCE_PATTERN.fullmatch(value):
        raise ValueError(
            "source must start with an alphanumeric character and contain only "
            "letters, digits, underscores, or hyphens"
        )
    return value


def _validate_relative_path(value: str) -> str:
    if not value or value.startswith("/") or "\\" in value:
        raise ValueError("relative_path must be a non-empty POSIX relative path")
    parts = value.split("/")
    if any(part in ("", ".", "..") for part in parts):
        raise ValueError("relative_path must not contain empty, '.', or '..' segments")
    if not value.endswith(".json.gz"):
        raise ValueError("relative_path must end with '.json.gz'")
    return value


class ArchiveBatchManifest(BaseModel):
    """Immutable manifest metadata for a gzipped raw-data archive batch."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    batch_id: str = Field(min_length=1)
    source: str
    fetched_at: datetime
    relative_path: str
    sha256: str
    record_count: int = Field(ge=0)

    @field_validator("batch_id")
    @classmethod
    def _validate_batch_id(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped or "/" in stripped or "\\" in stripped or ".." in stripped:
            raise ValueError("batch_id must be non-empty and must not contain path separators")
        return stripped

    @field_validator("source")
    @classmethod
    def _validate_source(cls, value: str) -> str:
        return _validate_source_name(value)

    @field_validator("fetched_at")
    @classmethod
    def _validate_fetched_at(cls, value: datetime) -> datetime:
        return _ensure_utc(value)

    @field_validator("relative_path")
    @classmethod
    def _check_relative_path(cls, value: str) -> str:
        return _validate_relative_path(value)

    @field_validator("sha256")
    @classmethod
    def _validate_sha256(cls, value: str) -> str:
        if not _SHA256_PATTERN.fullmatch(value):
            raise ValueError("sha256 must be a 64-character lowercase hexadecimal digest")
        return value


class ArchiveEnvelope(BaseModel):
    """Validated JSON envelope stored inside each `.json.gz` archive batch."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    batch_id: str = Field(min_length=1)
    source: str
    fetched_at: datetime
    record_count: int = Field(ge=0)
    records: list[Any] | dict[str, Any]

    @field_validator("batch_id")
    @classmethod
    def _validate_batch_id(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped or "/" in stripped or "\\" in stripped or ".." in stripped:
            raise ValueError("batch_id must be non-empty and must not contain path separators")
        return stripped

    @field_validator("source")
    @classmethod
    def _validate_source(cls, value: str) -> str:
        return _validate_source_name(value)

    @field_validator("fetched_at")
    @classmethod
    def _validate_fetched_at(cls, value: datetime) -> datetime:
        return _ensure_utc(value)


def compute_sha256(data: bytes) -> str:
    """Return the lowercase SHA-256 hex digest of raw bytes."""
    return hashlib.sha256(data).hexdigest()


def _resolve_archive_path(archive_dir: Path | str, relative_path: str) -> Path:
    safe_relative = _validate_relative_path(relative_path)
    root = Path(archive_dir).resolve()
    resolved = (root / safe_relative).resolve()
    try:
        resolved.relative_to(root)
    except ValueError as exc:
        raise ArchiveIntegrityError(f"Archive path escapes archive root: {relative_path}") from exc
    return resolved


def _infer_record_count(records: list[Any] | dict[str, Any]) -> int:
    if isinstance(records, list):
        return len(records)
    if records and all(isinstance(val, list) for val in records.values()):
        return sum(len(val) for val in records.values())
    return len(records)


def _write_immutable_bytes(target: Path, payload: bytes) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(dir=target.parent, prefix=".tmp_", suffix=".json.gz")
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(payload)
            handle.flush()
            os.fsync(handle.fileno())
        try:
            os.link(tmp_path, target)
        except FileExistsError as exc:
            raise ArchiveExistsError(f"Archive batch already exists: {target}") from exc
    finally:
        tmp_path.unlink(missing_ok=True)


def write_archive_batch(
    archive_dir: Path | str,
    source: str,
    records: list[Any] | dict[str, Any],
    *,
    fetched_at: datetime | None = None,
    batch_id: str | None = None,
    suffix: str | None = None,
    record_count: int | None = None,
) -> ArchiveBatchManifest:
    """Write an immutable gzipped `.json.gz` batch and return its verified manifest."""
    validated_source = _validate_source_name(source)
    utc_fetched_at = _ensure_utc(fetched_at) if fetched_at is not None else datetime.now(UTC)
    utc_compact = _format_utc_compact(utc_fetched_at)

    token = suffix if suffix is not None else uuid.uuid4().hex[:8]
    if not _SAFE_TOKEN_PATTERN.fullmatch(token):
        raise ValueError("suffix must contain only letters, digits, underscores, or hyphens")

    resolved_batch_id = (
        batch_id if batch_id is not None else f"{validated_source}-{utc_compact}-{token}"
    )
    resolved_count = _infer_record_count(records) if record_count is None else record_count

    envelope = ArchiveEnvelope(
        batch_id=resolved_batch_id,
        source=validated_source,
        fetched_at=utc_fetched_at,
        record_count=resolved_count,
        records=records,
    )

    year = utc_fetched_at.strftime("%Y")
    month = utc_fetched_at.strftime("%m")
    relative_path = f"{validated_source}/{year}/{month}/{utc_compact}_{token}.json.gz"
    target = _resolve_archive_path(archive_dir, relative_path)

    envelope_payload = {
        "batch_id": envelope.batch_id,
        "source": envelope.source,
        "fetched_at": _format_utc_iso(envelope.fetched_at),
        "record_count": envelope.record_count,
        "records": envelope.records,
    }
    json_bytes = json.dumps(
        envelope_payload,
        ensure_ascii=False,
        separators=(",", ":"),
        sort_keys=True,
    ).encode("utf-8")
    compressed = gzip.compress(json_bytes, mtime=0)
    digest = compute_sha256(compressed)

    _write_immutable_bytes(target, compressed)

    return ArchiveBatchManifest(
        batch_id=envelope.batch_id,
        source=envelope.source,
        fetched_at=envelope.fetched_at,
        relative_path=relative_path,
        sha256=digest,
        record_count=envelope.record_count,
    )


def verify_file_sha256(path: Path | str, expected_sha256: str) -> bytes:
    """Read a file and verify its SHA-256 hex digest matches `expected_sha256`."""
    if not _SHA256_PATTERN.fullmatch(expected_sha256):
        raise ArchiveIntegrityError("Expected SHA-256 must be a 64-character lowercase hex digest")
    file_path = Path(path)
    if not file_path.is_file():
        raise ArchiveIntegrityError(f"Archive file not found: {file_path}")
    raw_bytes = file_path.read_bytes()
    actual_sha256 = compute_sha256(raw_bytes)
    if actual_sha256 != expected_sha256:
        raise ArchiveIntegrityError(
            f"SHA-256 mismatch for {file_path}: expected {expected_sha256}, got {actual_sha256}"
        )
    return raw_bytes


def verify_archive_batch(
    archive_dir: Path | str,
    manifest: ArchiveBatchManifest,
) -> bytes:
    """Verify the archive batch exists inside `archive_dir` and matches its SHA-256 digest."""
    target = _resolve_archive_path(archive_dir, manifest.relative_path)
    return verify_file_sha256(target, manifest.sha256)


def _decode_envelope(compressed_bytes: bytes, label: str) -> ArchiveEnvelope:
    try:
        json_bytes = gzip.decompress(compressed_bytes)
    except (OSError, EOFError) as exc:
        raise ArchiveIntegrityError(f"Invalid gzip archive {label}: {exc}") from exc
    try:
        raw_obj = json.loads(json_bytes.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ArchiveIntegrityError(f"Invalid JSON payload in archive {label}: {exc}") from exc
    try:
        return ArchiveEnvelope.model_validate(raw_obj)
    except ValidationError as exc:
        raise ArchiveIntegrityError(f"Invalid archive envelope in {label}: {exc}") from exc


def read_archive_file(
    path: Path | str,
    *,
    expected_sha256: str | None = None,
) -> ArchiveEnvelope:
    """Read and validate a `.json.gz` archive file, optionally verifying its SHA-256 digest."""
    file_path = Path(path)
    if expected_sha256 is not None:
        compressed_bytes = verify_file_sha256(file_path, expected_sha256)
    else:
        if not file_path.is_file():
            raise ArchiveIntegrityError(f"Archive file not found: {file_path}")
        compressed_bytes = file_path.read_bytes()
    return _decode_envelope(compressed_bytes, str(file_path))


def read_archive_batch(
    archive_dir: Path | str,
    manifest: ArchiveBatchManifest,
    *,
    verify_sha256: bool = True,
) -> ArchiveEnvelope:
    """Read, optionally SHA-256 verify, and cross-check an archive batch against its manifest."""
    target = _resolve_archive_path(archive_dir, manifest.relative_path)
    if verify_sha256:
        compressed_bytes = verify_file_sha256(target, manifest.sha256)
    else:
        if not target.is_file():
            raise ArchiveIntegrityError(f"Archive file not found: {target}")
        compressed_bytes = target.read_bytes()

    envelope = _decode_envelope(compressed_bytes, manifest.relative_path)
    if (
        envelope.batch_id != manifest.batch_id
        or envelope.source != manifest.source
        or envelope.fetched_at != manifest.fetched_at
        or envelope.record_count != manifest.record_count
    ):
        raise ArchiveIntegrityError(
            f"Archive envelope metadata does not match manifest for batch {manifest.batch_id}"
        )
    return envelope
