"""Append-only SHA-256 hash-chained audit ledger and integrity verifier."""

import hashlib
import json
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from sqlalchemy.orm import Session

from app.models import AuditEvent

GENESIS_HASH = "0" * 64


def canonical_sha256(obj: Any) -> str:
    raw = json.dumps(obj, sort_keys=True, separators=(",", ":"), default=str).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def _compute_chain_hash(
    event_id: str,
    event_type: str,
    app_ref: Optional[str],
    policy_version_tag: str,
    model_version: str,
    actor: str,
    payload_sha256: str,
    prev_chain_hash: str,
) -> str:
    body = {
        "event_id": event_id,
        "event_type": event_type,
        "app_ref": app_ref or "",
        "policy_version_tag": policy_version_tag,
        "model_version": model_version,
        "actor": actor,
        "payload_sha256": payload_sha256,
        "prev_chain_hash": prev_chain_hash,
    }
    return canonical_sha256(body)


def append_audit_event(
    db: Session,
    event_type: str,
    details: Dict[str, Any],
    app_ref: Optional[str] = None,
    policy_version_tag: str = "",
    model_version: str = "pramaan-scorecard",
    actor: str = "SYSTEM_DAG",
) -> AuditEvent:
    last = db.query(AuditEvent).order_by(AuditEvent.id.desc()).first()
    prev_hash = last.chain_hash if last else GENESIS_HASH
    event_id = f"AUD-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:6].upper()}"
    payload_hash = canonical_sha256(details)
    chain_hash = _compute_chain_hash(
        event_id=event_id,
        event_type=event_type,
        app_ref=app_ref,
        policy_version_tag=policy_version_tag,
        model_version=model_version,
        actor=actor,
        payload_sha256=payload_hash,
        prev_chain_hash=prev_hash,
    )
    ev = AuditEvent(
        event_id=event_id,
        app_ref=app_ref,
        event_type=event_type,
        policy_version_tag=policy_version_tag,
        model_version=model_version,
        actor=actor,
        payload_sha256=payload_hash,
        prev_chain_hash=prev_hash,
        chain_hash=chain_hash,
        details_json=details,
    )
    db.add(ev)
    db.flush()
    return ev


def verify_audit_chain(db: Session) -> Dict[str, Any]:
    """Re-verify every single block link & payload hash from Genesis to Head."""
    events: List[AuditEvent] = db.query(AuditEvent).order_by(AuditEvent.id.asc()).all()
    prev_hash = GENESIS_HASH
    broken_events = []

    for ev in events:
        expected_payload_hash = canonical_sha256(ev.details_json)
        expected_chain_hash = _compute_chain_hash(
            event_id=ev.event_id,
            event_type=ev.event_type,
            app_ref=ev.app_ref,
            policy_version_tag=ev.policy_version_tag,
            model_version=ev.model_version,
            actor=ev.actor,
            payload_sha256=ev.payload_sha256,
            prev_chain_hash=ev.prev_chain_hash,
        )
        reasons = []
        if ev.prev_chain_hash != prev_hash:
            reasons.append("Broken previous hash link")
        if ev.payload_sha256 != expected_payload_hash:
            reasons.append("Payload contents modified post-seal")
        if ev.chain_hash != expected_chain_hash:
            reasons.append("Chain hash signature mismatch")
        if reasons:
            broken_events.append({"event_id": ev.event_id, "id": ev.id, "reasons": reasons})
        prev_hash = ev.chain_hash

    return {
        "valid": len(broken_events) == 0,
        "total_events": len(events),
        "head_hash": events[-1].chain_hash if events else GENESIS_HASH,
        "broken_count": len(broken_events),
        "broken_events": broken_events,
    }
