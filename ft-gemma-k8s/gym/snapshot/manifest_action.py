"""Validate one namespace-scoped JSON manifest action for kubectl stdin."""

from __future__ import annotations

import json
import re
from typing import Any

NAMESPACE = "prod-app"
APPLY_COMMAND = "kubectl apply -f -"
MAX_MANIFEST_BYTES = 256 * 1024

_RESOURCE_API_VERSIONS = {
    "ConfigMap": "v1",
    "PersistentVolumeClaim": "v1",
    "Service": "v1",
}
_COMMON_FIELDS = {"apiVersion", "kind", "metadata"}
_KIND_FIELDS = {
    "ConfigMap": {"data", "binaryData", "immutable"},
    "PersistentVolumeClaim": {"spec"},
    "Service": {"spec"},
}
_METADATA_FIELDS = {"name", "namespace", "labels", "annotations"}
_DNS_LABEL = r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?"
_DNS_SUBDOMAIN = rf"{_DNS_LABEL}(?:\.{_DNS_LABEL})*"
_NAME_RE = re.compile(rf"{_DNS_SUBDOMAIN}\Z")
_LABEL_VALUE_RE = re.compile(r"(?:[A-Za-z0-9](?:[-_.A-Za-z0-9]*[A-Za-z0-9])?)?\Z")
_LABEL_KEY_RE = re.compile(
    r"(?:[A-Za-z0-9](?:[-_.A-Za-z0-9]*[A-Za-z0-9])?/)?"
    r"[A-Za-z0-9](?:[-_.A-Za-z0-9]*[A-Za-z0-9])?\Z"
)
_REPLY_RE = re.compile(
    r"\A\s*(?:<thought>.*?</thought>\s*)?"
    r"<manifest>(.*?)</manifest>\s*"
    r"<kubectl>(.*?)</kubectl>\s*\Z",
    re.DOTALL,
)


def _reject_duplicate_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("manifest JSON contains a duplicate key")
        result[key] = value
    return result


def _reject_non_json_constant(value: str) -> None:
    raise ValueError(f"manifest JSON contains invalid numeric constant {value}")


def _validate_object(document: Any) -> dict[str, Any]:
    if not isinstance(document, dict):
        raise ValueError("manifest must be a single JSON object")

    kind = document.get("kind")
    if not isinstance(kind, str) or kind not in _RESOURCE_API_VERSIONS:
        raise ValueError("manifest kind is not an allowed namespaced resource")

    expected_api_version = _RESOURCE_API_VERSIONS[kind]
    if document.get("apiVersion") != expected_api_version:
        raise ValueError(f"{kind} must use apiVersion {expected_api_version}")

    allowed_fields = _COMMON_FIELDS | _KIND_FIELDS[kind]
    if set(document) - allowed_fields:
        raise ValueError("manifest contains unsupported top-level fields")

    metadata = document.get("metadata")
    if not isinstance(metadata, dict):
        raise ValueError("manifest metadata must be an object")
    if set(metadata) - _METADATA_FIELDS:
        raise ValueError("manifest metadata contains unsupported fields")
    if metadata.get("namespace") != NAMESPACE:
        raise ValueError(f"manifest namespace must be {NAMESPACE}")

    name = metadata.get("name")
    if (
        not isinstance(name, str)
        or len(name) > 253
        or not _NAME_RE.fullmatch(name)
        or ".." in name
    ):
        raise ValueError("manifest metadata.name must be a valid DNS subdomain")

    labels = metadata.get("labels", {})
    if not isinstance(labels, dict) or any(
        not isinstance(key, str)
        or len(key) > 317
        or not _LABEL_KEY_RE.fullmatch(key)
        or not isinstance(value, str)
        or len(value) > 63
        or not _LABEL_VALUE_RE.fullmatch(value)
        for key, value in labels.items()
    ):
        raise ValueError("manifest metadata.labels must contain valid string labels")

    annotations = metadata.get("annotations", {})
    if not isinstance(annotations, dict) or any(
        not isinstance(key, str) or not key or not isinstance(value, str)
        for key, value in annotations.items()
    ):
        raise ValueError("manifest metadata.annotations must contain string values")

    for field in _KIND_FIELDS[kind]:
        if field in document and field in {"spec", "data", "binaryData"}:
            if not isinstance(document[field], dict):
                raise ValueError(f"manifest {field} must be an object")
    if kind == "Service":
        spec = document.get("spec", {})
        service_type = spec.get("type", "ClusterIP")
        if service_type not in {"ClusterIP", "NodePort"}:
            raise ValueError("Service type must be ClusterIP or NodePort")

    return document


def parse_manifest_action(reply: str) -> str:
    """Return canonical JSON for a single allowed apply action, or raise ValueError."""
    if not isinstance(reply, str):
        raise ValueError("action reply must be text")
    match = _REPLY_RE.fullmatch(reply)
    if match is None:
        raise ValueError("reply must contain one manifest and one kubectl block")

    manifest_text, command = match.groups()
    if command.strip() != APPLY_COMMAND:
        raise ValueError(f"kubectl block must be exactly {APPLY_COMMAND!r}")
    manifest_text = manifest_text.strip()
    if len(manifest_text.encode("utf-8")) > MAX_MANIFEST_BYTES:
        raise ValueError("manifest exceeds the size limit")

    try:
        document = json.loads(
            manifest_text,
            object_pairs_hook=_reject_duplicate_keys,
            parse_constant=_reject_non_json_constant,
        )
    except (json.JSONDecodeError, UnicodeEncodeError) as exc:
        raise ValueError("manifest must contain valid JSON") from exc

    validated = _validate_object(document)
    return json.dumps(
        validated,
        ensure_ascii=True,
        allow_nan=False,
        separators=(",", ":"),
        sort_keys=True,
    )
