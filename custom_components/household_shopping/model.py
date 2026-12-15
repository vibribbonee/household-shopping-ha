"""Pure receipt and item helpers, independent of Home Assistant."""
from collections import OrderedDict
from decimal import Decimal, InvalidOperation
import re

# Stores before 1.3 were built in. They are only used once, to carry an
# existing install's stores into its saved settings; new installs start empty.
LEGACY_STORES = {
    "Albert Heijn": {"alias": "ah", "tag": "AH-Tag", "card": "input_text.bonuskaart_ah"},
    "Vomar": {"alias": "vm", "tag": "VM-Tag", "card": "input_text.bonuskaart_vm"},
    "Action": {"alias": "ac", "tag": "AC-Tag", "card": "input_text.bonuskaart_ac"},
    "DekaMarkt": {"alias": "dk", "tag": "DK-Tag"},
    "Hema": {"alias": "hm", "tag": "HM-Tag"},
    "Kruidvat": {"alias": "kv", "tag": "KV-Tag"},
}
MISSING = ("", "None", "none", "unknown", "unavailable")


def store_name(value, stores, active_only=False):
    """The store a name or short name refers to.

    ``stores`` maps each store name to its settings. Removed stores still
    resolve unless ``active_only`` is set, so old list items keep parsing.
    """
    key = str(value).strip().casefold()
    candidates = {name: store for name, store in stores.items() if not active_only or store.get("active", True)}
    for name, store in candidates.items():
        if key and key in (name.casefold(), str(store.get("alias", "")).casefold()):
            return name
    choices = [name for name, store in stores.items() if store.get("active", True)]
    if not choices:
        raise ValueError("No stores yet. Add one under Stores in the shopping card.")
    raise ValueError("Choose one of your stores: " + ", ".join(choices))


def check_alias(alias, name, stores):
    """A short name is optional, one word, and must not point at another store."""
    alias = str(alias or "").strip()
    if not alias:
        return ""
    if len(alias) > 12 or not all(ch.isalnum() or ch in "-_" for ch in alias):
        raise ValueError("Use a short name of up to 12 letters or digits, without spaces.")
    for other, store in stores.items():
        if other == name or not store.get("active", True):
            continue
        if alias.casefold() in (other.casefold(), str(store.get("alias", "")).casefold()):
            raise ValueError(f"{other} already uses that short name.")
    return alias


def migrate_stores(store_settings, card_state=lambda entity: ""):
    """Turn a pre-1.3 install's built-in stores and overrides into saved stores.

    ``card_state`` returns a loyalty helper's value, or None while it is not loaded.
    """
    stores = {}
    for name, legacy in LEGACY_STORES.items():
        override = store_settings.get(name, {})
        if not override.get("active", True):
            continue
        if "loyalty" in override:
            loyalty = override["loyalty"]
        else:
            loyalty = card_state(legacy["card"]) if "card" in legacy else ""
        stores[name] = {
            "active": True,
            "alias": legacy["alias"],
            "loyalty": "" if loyalty is None or loyalty in MISSING else loyalty,
            "tag": override["tag"] if "tag" in override else legacy["tag"],
        }
        if loyalty is None:
            # The helper has not loaded yet: read it once it has.
            stores[name]["loyalty_from"] = legacy["card"]
    for name, override in store_settings.items():
        if name in LEGACY_STORES:
            continue
        stores[name] = {"active": override.get("active", True), "alias": "",
                        "loyalty": override.get("loyalty", ""), "tag": override.get("tag", "")}
    return stores

def parse_item(item, stores):
    """Keep the original UID and summary for precise completion and rollback."""
    summary = item.get("summary", "")
    match = re.fullmatch(r"\[([^\]]+)\]\s*(?:(\d+)x\s+)?(.+?)(?:\s+\(([^()]*)\))?", summary)
    if not match:
        # Added without a store (Assist's "add milk to my shopping list", the to-do card): any store will
        # do, so it goes on the next trip's first receipt. Store is None.
        plain = re.fullmatch(r"\s*(?:(\d+)\s*x\s+)?([^\[\]].*?)\s*", summary)
        if not plain or not plain[2].strip():
            return None
        return {"uid": item["uid"], "summary": summary, "store": None,
                "quantity": int(plain[1] or 1), "item": plain[2].strip(), "requester": "Household"}
    try:
        store = store_name(match[1], stores)
    except ValueError:
        return None
    return {"uid": item["uid"], "summary": summary, "store": store,
            "quantity": int(match[2] or 1), "item": match[3].strip(),
            "requester": match[4] or "Household"}

def receipt_lines(items):
    grouped = OrderedDict()
    for item in items:
        group = grouped.setdefault(item["item"].casefold(), {"name": item["item"], "quantity": 0, "people": OrderedDict()})
        group["quantity"] += item["quantity"]
        person = item["requester"]
        group["people"][person] = group["people"].get(person, 0) + item["quantity"]
    lines = []
    for group in grouped.values():
        people = group["people"]
        if len(people) == 1:
            requesters = next(iter(people))
        else:
            requesters = ", ".join(f"{quantity} {person}" for person, quantity in people.items())
        lines.append(f"[ ] {group['quantity']}x {group['name']} ({requesters})")
    return "\n".join(lines)


def cents(value):
    if value in (None, ""):
        return None
    try:
        number = Decimal(str(value).replace(",", "."))
        if not number.is_finite() or number < 0 or number > 100000 or number != number.quantize(Decimal("0.01")):
            raise ValueError("Enter a non-negative amount with at most two decimals.")
        return int(number * 100)
    except InvalidOperation as err:
        raise ValueError("Enter a valid amount.") from err

def loyalty_block(value):
    value = str(value).strip()
    if value in MISSING:
        return None
    if value.startswith("image:"):
        return {"type": "image", "image_path": value[6:].strip(), "image_width_mm": 50, "alignment": "center"}
    if value.startswith("_") or value.startswith("qr:"):
        return {"type": "qr", "data": value[1:] if value.startswith("_") else value[3:], "alignment": "center", "qr_size": 6}
    kind = "ean13" if value.isascii() and value.isdigit() and len(value) in (12, 13) else "code128"
    return {"type": "barcode", "data": value, "code_type": kind, "alignment": "center", "barcode_height": 90}
