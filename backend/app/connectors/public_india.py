"""100% Real, Free, Keyless Official Indian Public APIs (with graceful offline fallback).

1. India Post PIN Code Lookup: https://api.postalpincode.in/pincode/{pin}
2. Razorpay IFSC Bank Lookup: https://ifsc.razorpay.com/{ifsc}
"""

from typing import Any, Dict
import httpx

OFFLINE_PIN_MAP = {
    "411045": {"city": "Pune", "district": "Pune", "state": "Maharashtra", "tier": "tier2"},
    "400001": {"city": "Mumbai", "district": "Mumbai", "state": "Maharashtra", "tier": "tier1"},
    "110001": {"city": "New Delhi", "district": "Central Delhi", "state": "Delhi", "tier": "tier1"},
    "302017": {"city": "Jaipur", "district": "Jaipur", "state": "Rajasthan", "tier": "tier2"},
    "452010": {"city": "Indore", "district": "Indore", "state": "Madhya Pradesh", "tier": "tier2"},
    "395007": {"city": "Surat", "district": "Surat", "state": "Gujarat", "tier": "tier2"},
    "422001": {"city": "Nashik", "district": "Nashik", "state": "Maharashtra", "tier": "tier3"},
}

TIER1_DISTRICTS = {"mumbai", "delhi", "central delhi", "new delhi", "bengaluru", "bangalore", "hyderabad", "chennai", "kolkata", "ahmedabad"}
TIER2_DISTRICTS = {"pune", "jaipur", "indore", "lucknow", "surat", "nagpur", "bhopal", "vadodara", "coimbatore", "kochi", "chandigarh", "kanpur"}


def _infer_tier(city_or_district: str) -> str:
    low = city_or_district.lower().strip()
    if any(t in low for t in TIER1_DISTRICTS):
        return "tier1"
    if any(t in low for t in TIER2_DISTRICTS):
        return "tier2"
    return "tier3"


async def lookup_pincode(pincode: str) -> Dict[str, Any]:
    pin = pincode.strip()
    if len(pin) != 6 or not pin.isdigit():
        return {"found": False, "source": "VALIDATION", "error": "Enter a valid 6-digit Indian PIN code."}
    try:
        async with httpx.AsyncClient(timeout=4.0) as client:
            res = await client.get(f"https://api.postalpincode.in/pincode/{pin}")
            if res.status_code == 200:
                data = res.json()
                if data and data[0].get("Status") == "Success" and data[0].get("PostOffice"):
                    po = data[0]["PostOffice"][0]
                    district = po.get("District") or po.get("Name") or ""
                    state = po.get("State") or ""
                    return {
                        "found": True,
                        "source": "LIVE_INDIA_POST_API",
                        "pincode": pin,
                        "post_office": po.get("Name", ""),
                        "city": district,
                        "district": district,
                        "state": state,
                        "city_tier": _infer_tier(district),
                    }
    except Exception:
        pass

    if pin in OFFLINE_PIN_MAP:
        return {"found": True, "source": "OFFLINE_CACHE", "pincode": pin, **OFFLINE_PIN_MAP[pin]}
    return {"found": False, "source": "OFFLINE", "error": "Could not reach India Post API (network unavailable or PIN not found)."}


async def lookup_ifsc(ifsc: str) -> Dict[str, Any]:
    code = ifsc.strip().upper()
    if len(code) != 11:
        return {"found": False, "source": "VALIDATION", "error": "Enter a valid 11-character IFSC code."}
    try:
        async with httpx.AsyncClient(timeout=4.0) as client:
            res = await client.get(f"https://ifsc.razorpay.com/{code}")
            if res.status_code == 200:
                d = res.json()
                return {
                    "found": True,
                    "source": "LIVE_IFSC_API",
                    "ifsc": code,
                    "bank_name": d.get("BANK", ""),
                    "branch": d.get("BRANCH", ""),
                    "city": d.get("CITY", ""),
                    "state": d.get("STATE", ""),
                    "address": d.get("ADDRESS", ""),
                }
            if res.status_code == 404:
                return {"found": False, "source": "LIVE_IFSC_API", "error": "IFSC code not found in RBI registry."}
    except Exception:
        pass

    return {"found": False, "source": "OFFLINE", "error": "Could not reach live IFSC lookup service."}
