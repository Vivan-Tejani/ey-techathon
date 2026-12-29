"""Deterministic rule evaluation for checklist items and pack calculations."""

import math
import re
from typing import Any

from app.models import (
    CalculationSummary,
    ItemResult,
    Modality,
    ObservationCandidate,
    RuleResult,
)


def _normalize_id(value: Any) -> str:
    if value is None:
        return ""
    return re.sub(r"[^A-Za-z0-9]", "", str(value)).upper()


def _active_by_modality(
    observations: list[ObservationCandidate],
) -> dict[Modality, ObservationCandidate]:
    """Keep the latest observation per modality, preserving history in full list."""
    active: dict[Modality, ObservationCandidate] = {}
    for obs in observations:
        active[obs.modality] = obs
    return active


def _contains_escalation_keyword(
    observations: list[ObservationCandidate], keywords: list[str]
) -> str | None:
    if not keywords:
        return None
    for obs in observations:
        text = (obs.raw_excerpt or "").lower()
        for kw in keywords:
            if kw.lower() in text:
                return f"Worker asked for a professional verdict ('{obs.raw_excerpt}')."
    return None


def _is_usable(obs: ObservationCandidate) -> bool:
    return obs.extraction_status == "readable" or (
        obs.extraction_status == "needs_confirmation" and obs.is_confirmed
    )


def _gate_active_observations(
    item_id: str,
    title: str,
    candidate_ids: list[str],
    observations: list[ObservationCandidate],
    active: dict[Modality, ObservationCandidate],
    required: list[str],
    any_of: list[str],
) -> ItemResult | None:
    """Check unreadable/needs_confirmation gates before running comparison rules."""
    # For required_any_of_modalities (e.g., audio OR note), if the latest observation
    # across the whole any_of group is usable, it supersedes an earlier failed modality.
    latest_any_of: ObservationCandidate | None = None
    if any_of:
        for obs in observations:
            if obs.modality in any_of:
                latest_any_of = obs

    modalities_to_check: list[ObservationCandidate] = [
        obs for mod, obs in active.items() if mod in required or mod not in any_of
    ]
    if latest_any_of is not None and not _is_usable(latest_any_of):
        modalities_to_check.append(latest_any_of)

    for obs in modalities_to_check:
        if obs.extraction_status == "unreadable":
            return ItemResult(
                item_id=item_id,
                title=title,
                status="retry",
                reason=obs.failure_reason or f"{obs.modality} evidence is unreadable.",
                candidate_ids=candidate_ids,
                next_action="retake_or_reupload",
                rule_result=None,
                escalation_reason=None,
            )
        if obs.extraction_status == "needs_confirmation" and not obs.is_confirmed:
            val_label = (
                f" ({obs.value} {obs.unit or ''})".strip()
                if obs.value is not None
                else ""
            )
            return ItemResult(
                item_id=item_id,
                title=title,
                status="needs_review",
                reason=f"{obs.modality} reading{val_label} needs worker confirmation.",
                candidate_ids=candidate_ids,
                next_action="confirm_or_correct",
                rule_result=None,
                escalation_reason=None,
            )
    return None


def evaluate_item(
    item_def: dict[str, Any],
    observations: list[ObservationCandidate],
    authority_boundary: dict[str, Any],
    explicit_escalation_reason: str | None = None,
) -> ItemResult:
    """Evaluate one checklist item deterministically from its observation history."""
    item_id: str = item_def["item_id"]
    title: str = item_def["title"]
    candidate_ids = [o.id for o in observations]

    # 1. Authority boundary / explicit escalation check
    escalation_reason = explicit_escalation_reason or _contains_escalation_keyword(
        observations, authority_boundary.get("escalation_keywords", [])
    )
    if escalation_reason:
        return ItemResult(
            item_id=item_id,
            title=title,
            status="escalated",
            reason="Decision requires a qualified reviewer.",
            candidate_ids=candidate_ids,
            next_action="await_qualified_reviewer",
            rule_result=None,
            escalation_reason=escalation_reason,
        )

    active = _active_by_modality(observations)
    required: list[str] = item_def.get("required_modalities", [])
    any_of: list[str] = item_def.get("required_any_of_modalities", [])

    # 2. Check quality and confirmation gates on active evidence
    gated = _gate_active_observations(
        item_id, title, candidate_ids, observations, active, required, any_of
    )
    if gated is not None:
        return gated

    # 3. Check missing required modalities
    missing = [m for m in required if m not in active or not _is_usable(active[m])]
    if any_of and not any(m in active and _is_usable(active[m]) for m in any_of):
        missing.append(" or ".join(any_of))

    if missing:
        return ItemResult(
            item_id=item_id,
            title=title,
            status="pending",
            reason=f"Missing required evidence: {', '.join(missing)}.",
            candidate_ids=candidate_ids,
            next_action="capture_required_evidence",
            rule_result=None,
            escalation_reason=None,
        )

    # 4. Run item-specific deterministic rule
    rule_id: str = item_def["rule_id"]
    comparable_obs = [
        active[m]
        for m in required
        if m in active and _is_usable(active[m])
    ]
    if not comparable_obs:
        comparable_obs = [o for o in active.values() if _is_usable(o)]

    if rule_id == "exact_id_match":
        normalized: dict[str, str] = {}
        for obs in comparable_obs:
            norm = _normalize_id(obs.value)
            if not norm:
                return ItemResult(
                    item_id=item_id,
                    title=title,
                    status="needs_review",
                    reason=f"Empty or missing asset ID on {obs.modality}; comparison skipped.",
                    candidate_ids=candidate_ids,
                    next_action="correct_or_retake",
                    rule_result=None,
                )
            normalized[obs.modality] = norm

        unique_ids = set(normalized.values())
        if len(unique_ids) == 1:
            matched = next(iter(unique_ids))
            return ItemResult(
                item_id=item_id,
                title=title,
                status="consistent",
                reason=f"All sources identify {matched}.",
                candidate_ids=candidate_ids,
                next_action="none",
                rule_result=RuleResult(
                    rule_id=rule_id,
                    passed=True,
                    summary=f"Normalized IDs match: {matched}",
                ),
            )
        details = ", ".join(f"{m}: {v}" for m, v in normalized.items())
        return ItemResult(
            item_id=item_id,
            title=title,
            status="conflict",
            reason=f"Asset ID mismatch ({details}).",
            candidate_ids=candidate_ids,
            next_action="retake_correct_asset_or_escalate",
            rule_result=RuleResult(
                rule_id=rule_id,
                passed=False,
                summary=f"Normalized IDs do not match ({details}).",
            ),
        )

    if rule_id == "cross_source_numeric_agreement":
        supported_units: list[str] = item_def.get("supported_units", [])
        base_unit: str = item_def.get("base_unit", "bar")
        conversions: dict[str, float] = {
            base_unit: 1.0,
            **item_def.get("unit_conversions_to_base", {}),
        }
        tolerance: float = float(item_def.get("tolerance_in_base_unit", 0.0))

        converted: list[tuple[str, float, Any, str]] = []
        for obs in comparable_obs:
            if (
                obs.value is None
                or isinstance(obs.value, bool)
                or obs.unit not in supported_units
                or obs.unit not in conversions
            ):
                return ItemResult(
                    item_id=item_id,
                    title=title,
                    status="needs_review",
                    reason=f"Unsupported or missing unit '{obs.unit}' on {obs.modality}; comparison skipped.",
                    candidate_ids=candidate_ids,
                    next_action="correct_or_retake",
                    rule_result=None,
                )
            try:
                numeric = float(obs.value)
            except (TypeError, ValueError):
                return ItemResult(
                    item_id=item_id,
                    title=title,
                    status="needs_review",
                    reason=f"Non-numeric value '{obs.value}' on {obs.modality}; comparison skipped.",
                    candidate_ids=candidate_ids,
                    next_action="correct_or_retake",
                    rule_result=None,
                )
            if not math.isfinite(numeric):
                return ItemResult(
                    item_id=item_id,
                    title=title,
                    status="needs_review",
                    reason=f"Non-finite value '{obs.value}' on {obs.modality}; comparison skipped.",
                    candidate_ids=candidate_ids,
                    next_action="correct_or_retake",
                    rule_result=None,
                )
            in_base = numeric * conversions[obs.unit]
            converted.append((obs.modality, in_base, obs.value, obs.unit))

        base_values = [c[1] for c in converted]
        diff = max(base_values) - min(base_values)
        summary_parts = [f"{m}: {v} {u}" for m, _, v, u in converted]
        if diff <= tolerance:
            return ItemResult(
                item_id=item_id,
                title=title,
                status="consistent",
                reason=f"Readings agree ({', '.join(summary_parts)}).",
                candidate_ids=candidate_ids,
                next_action="none",
                rule_result=RuleResult(
                    rule_id=rule_id,
                    passed=True,
                    summary=f"Difference {diff:.3f} {base_unit} within tolerance {tolerance} {base_unit}.",
                ),
            )
        return ItemResult(
            item_id=item_id,
            title=title,
            status="conflict",
            reason=f"Readings disagree ({' vs '.join(summary_parts)}).",
            candidate_ids=candidate_ids,
            next_action="confirm_or_retake_or_escalate",
            rule_result=RuleResult(
                rule_id=rule_id,
                passed=False,
                summary=f"Difference of {diff:.2f} {base_unit} exceeds tolerance of {tolerance} {base_unit}.",
            ),
        )

    # Default: observation_present
    return ItemResult(
        item_id=item_id,
        title=title,
        status="consistent",
        reason="Required observation is present.",
        candidate_ids=candidate_ids,
        next_action="none",
        rule_result=RuleResult(
            rule_id=rule_id,
            passed=True,
            summary="Observation recorded with provenance.",
        ),
    )


def evaluate_calculation_summary(
    pack: dict[str, Any], item_results: list[ItemResult]
) -> CalculationSummary:
    """Evaluate pack-level calculation rule (open mandatory items count)."""
    mandatory_ids = {
        item["item_id"] for item in pack["items"] if item.get("mandatory", True)
    }
    open_count = sum(
        1
        for r in item_results
        if r.item_id in mandatory_ids and r.status != "consistent"
    )
    rule_id = pack.get("calculation_rules", [{}])[0].get(
        "rule_id", "open_required_items_count"
    )
    return CalculationSummary(
        rule_id=rule_id,
        open_items_count=open_count,
        total_mandatory_items=len(mandatory_ids),
    )
