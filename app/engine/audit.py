"""
Stage 8: Immutable Hash-Chained Audit & Lineage Governance.
Logs exact input payload SHA-256, external source hashes, policy/model versions,
decision hash, and cryptographic chain hash for 5+ year RBI/NHB audit readiness.
"""
from __future__ import annotations

import hashlib
import json
import uuid
from datetime import datetime, timezone
from typing import Dict, List

from app.schemas.underwriting import (
    AuditRecord,
    ConnectorTelemetry,
    DecisionOutcome,
    LoanApplicationRequest,
)

_PREVIOUS_CHAIN_HASH = "0" * 64


def create_audit_record(
    req: LoanApplicationRequest,
    connectors: List[ConnectorTelemetry],
    decision: DecisionOutcome,
    sanctioned_amount: float,
    roi_pct: float,
    model_version: str,
    reason_codes: List[str],
    stp_automated: bool,
) -> AuditRecord:
    global _PREVIOUS_CHAIN_HASH

    # Exclude protected offline-audit field from underwriting input hash or mark clearly
    input_dict = req.model_dump()
    input_hash = hashlib.sha256(
        json.dumps(input_dict, sort_keys=True, default=str).encode("utf-8")
    ).hexdigest()

    ext_hashes: Dict[str, str] = {c.source_name: c.payload_hash for c in connectors}
    timestamp = datetime.now(timezone.utc).isoformat()
    audit_id = f"AUD-{req.application_id}-{uuid.uuid4().hex[:8].upper()}"

    decision_payload = {
        "audit_id": audit_id,
        "timestamp_utc": timestamp,
        "application_id": req.application_id,
        "decision": decision,
        "sanctioned_amount": sanctioned_amount,
        "roi_pct": roi_pct,
        "model_version": model_version,
        "policy_version": "NHB-RBI-HFC-2026.1",
        "reason_codes": reason_codes,
        "input_hash": input_hash,
        "ext_hashes": ext_hashes,
    }
    decision_hash = hashlib.sha256(
        json.dumps(decision_payload, sort_keys=True).encode("utf-8")
    ).hexdigest()

    chain_input = f"{_PREVIOUS_CHAIN_HASH}:{decision_hash}".encode("utf-8")
    chain_hash = hashlib.sha256(chain_input).hexdigest()
    _PREVIOUS_CHAIN_HASH = chain_hash

    return AuditRecord(
        audit_id=audit_id,
        timestamp_utc=timestamp,
        engine_version="PramaanUW-1.0.0",
        policy_version="NHB-RBI-HFC-2026.1",
        model_version=model_version,
        input_payload_sha256=input_hash,
        external_sources_hashes=ext_hashes,
        decision_sha256=decision_hash,
        chain_hash_sha256=chain_hash,
        stp_automated=stp_automated,
        decision_outcome=decision,
        reason_codes=reason_codes,
    )

