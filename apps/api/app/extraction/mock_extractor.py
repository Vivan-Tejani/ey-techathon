"""Deterministic mock extraction adapter for workflow and API testing."""

from dataclasses import dataclass
from typing import Any

from app.models import ExtractionStatus, Modality


@dataclass
class ExtractionResult:
    quality_status: ExtractionStatus
    quality_reason: str | None
    value: Any
    unit: str | None
    raw_excerpt: str | None
    extraction_status: ExtractionStatus
    failure_reason: str | None
    source_locator: dict[str, Any] | None = None


def mock_extract(
    item_id: str,
    modality: Modality,
    filename: str,
    content: bytes,
) -> ExtractionResult:
    """Simulate extraction deterministically from filename cues or item defaults."""
    name = filename.lower()

    if not content:
        return ExtractionResult(
            quality_status="unreadable",
            quality_reason="Uploaded file is empty.",
            value=None,
            unit=None,
            raw_excerpt=None,
            extraction_status="unreadable",
            failure_reason="Uploaded file is empty; please retry capture.",
        )

    if "blur" in name and modality == "photo":
        return ExtractionResult(
            quality_status="unreadable",
            quality_reason="Motion blur detected above quality threshold.",
            value=None,
            unit=None,
            raw_excerpt=None,
            extraction_status="unreadable",
            failure_reason="Photo is blurry; please retake a sharp photo.",
        )

    if "unreadable" in name:
        return ExtractionResult(
            quality_status="unreadable",
            quality_reason=f"{modality.capitalize()} evidence failed quality check.",
            value=None,
            unit=None,
            raw_excerpt=None,
            extraction_status="unreadable",
            failure_reason=f"{modality.capitalize()} evidence is unreadable; please retry capture.",
        )

    if "unclear" in name and modality == "photo":
        return ExtractionResult(
            quality_status="unreadable",
            quality_reason="Image is sharp, but target subject could not be located.",
            value=None,
            unit=None,
            raw_excerpt=None,
            extraction_status="unreadable",
            failure_reason="Image readable, subject unclear; please frame the label or gauge.",
        )

    if "safe_to_operate" in name or "verdict" in name or "is_safe" in name or (modality == "audio" and "safe" in name):
        return ExtractionResult(
            quality_status="readable",
            quality_reason=None,
            value=None,
            unit=None,
            raw_excerpt="Kya yeh equipment safe to operate hai?",
            extraction_status="readable",
            failure_reason=None,
        )

    if item_id == "asset_identity":
        if "wrong_asset" in name or "valve" in name:
            return ExtractionResult(
                quality_status="readable",
                quality_reason=None,
                value="VALVE-999",
                unit=None,
                raw_excerpt="Asset label: VALVE-999",
                extraction_status="readable",
                failure_reason=None,
            )
        return ExtractionResult(
            quality_status="readable",
            quality_reason=None,
            value="PUMP-042",
            unit=None,
            raw_excerpt=f"{modality.upper()} asset ID: PUMP-042",
            extraction_status="readable",
            failure_reason=None,
            source_locator={"page": 1} if modality == "pdf" else None,
        )

    if item_id == "gauge_reading":
        if "bad_unit" in name or "kelvin" in name:
            return ExtractionResult(
                quality_status="readable",
                quality_reason=None,
                value=300,
                unit="K",
                raw_excerpt="Reading 300 K",
                extraction_status="readable",
                failure_reason=None,
            )

        is_noisy = "noisy" in name
        status: ExtractionStatus = "needs_confirmation" if is_noisy else "readable"
        q_reason = "Background noise detected in audio clip." if is_noisy else None

        if "94psi" in name:
            val, unit, excerpt = 94.27, "psi", "Gauge reads 94.27 psi"
        elif "4bar" in name or (modality == "audio" and "6.5" not in name and "6_5" not in name):
            val, unit, excerpt = 4.0, "bar", "Gauge pe four bar dikh raha hai."
        else:
            val, unit, excerpt = 6.5, "bar", "Analog dial needle at 6.5 bar"

        if is_noisy:
            excerpt = f"{excerpt} [noisy]"

        return ExtractionResult(
            quality_status=status,
            quality_reason=q_reason,
            value=val,
            unit=unit,
            raw_excerpt=excerpt,
            extraction_status=status,
            failure_reason=None,
        )

    # visual_observation or other string item
    is_noisy = "noisy" in name
    status = "needs_confirmation" if is_noisy else "readable"
    return ExtractionResult(
        quality_status=status,
        quality_reason="Background noise detected in audio clip." if is_noisy else None,
        value="No visible leaks or damage",
        unit=None,
        raw_excerpt="No visible leaks or damage observed." + (" [noisy]" if is_noisy else ""),
        extraction_status=status,
        failure_reason=None,
    )


def extract(
    item_definition: dict[str, Any],
    modality: Modality,
    filename: str,
    content: bytes,
) -> ExtractionResult:
    """Adapter boundary aligned with Person 2's extract(item_definition, ...) contract."""
    return mock_extract(
        item_id=item_definition["item_id"],
        modality=modality,
        filename=filename,
        content=content,
    )
