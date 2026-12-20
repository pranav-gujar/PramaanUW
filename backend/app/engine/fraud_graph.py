"""Live Database Fraud-Ring Relationship Graph Builder.

Builds real nodes and edges linking an application to any other persisted applications
sharing the same Collateral Asset ID, Mobile Number, or Device Fingerprint.
"""

from typing import Any, Dict, List
from sqlalchemy.orm import Session

from app.models import Application


def build_fraud_graph(db: Session, app: Application) -> Dict[str, Any]:
    nodes: List[Dict[str, Any]] = []
    edges: List[Dict[str, Any]] = []
    seen_nodes = set()

    def add_node(nid: str, label: str, ntype: str, highlight: bool = False):
        if nid not in seen_nodes:
            seen_nodes.add(nid)
            nodes.append({"id": nid, "label": label, "type": ntype, "highlight": highlight})

    center_id = f"APP:{app.app_ref}"
    add_node(center_id, f"{app.applicant_name}\n({app.app_ref[-5:]})", "current_app", True)

    prop_id = f"PROP:{app.collateral_asset_id}"
    add_node(prop_id, app.collateral_asset_id, "property", False)
    edges.append({"from": center_id, "to": prop_id, "label": "Pledged Property", "risk": False})

    phone_id = f"PHONE:{app.phone}"
    add_node(phone_id, app.phone, "phone", False)
    edges.append({"from": center_id, "to": phone_id, "label": "Mobile", "risk": False})

    dev_id = f"DEV:{app.device_fingerprint}" if app.device_fingerprint else ""
    if dev_id:
        add_node(dev_id, app.device_fingerprint[:20], "device", False)
        edges.append({"from": center_id, "to": dev_id, "label": "Device", "risk": False})

    others = db.query(Application).filter(Application.id != app.id).all()
    collision_count = 0

    for o in others:
        o_id = f"APP:{o.app_ref}"
        matched = False
        if o.collateral_asset_id == app.collateral_asset_id:
            add_node(o_id, f"{o.applicant_name}\n({o.app_ref[-5:]})", "linked_app", True)
            edges.append({"from": o_id, "to": prop_id, "label": "SAME PROPERTY", "risk": True})
            matched = True
        if o.phone == app.phone and o.pan != app.pan:
            add_node(o_id, f"{o.applicant_name}\n({o.app_ref[-5:]})", "linked_app", True)
            edges.append({"from": o_id, "to": phone_id, "label": "SHARED PHONE", "risk": True})
            matched = True
        if app.device_fingerprint and o.device_fingerprint == app.device_fingerprint and o.pan != app.pan:
            add_node(o_id, f"{o.applicant_name}\n({o.app_ref[-5:]})", "linked_app", True)
            edges.append({"from": o_id, "to": dev_id, "label": "SHARED DEVICE", "risk": True})
            matched = True
        if matched:
            collision_count += 1

    # Flag property/phone/device nodes in red if linked to another app
    risk_targets = {e["to"] for e in edges if e["risk"]}
    for n in nodes:
        if n["id"] in risk_targets:
            n["highlight"] = True

    return {
        "has_collision": collision_count > 0,
        "collision_apps": collision_count,
        "nodes": nodes,
        "edges": edges,
    }
