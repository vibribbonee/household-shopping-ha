"""Choose the household's existing printers and communication endpoints."""
import voluptuous as vol
from homeassistant import config_entries
from homeassistant.helpers import selector

DOMAIN = "household_shopping"
OPTIONAL_KEYS = ("printer_entry", "label_entry", "telegram_entity", "satellite")


def _default_list(hass) -> str | None:
    """The shopping list to offer: the usual one, one named like it, else any list."""
    lists = sorted(hass.states.async_entity_ids("todo"))
    for wanted in ("todo.shopping_list", *(e for e in lists if any(w in e for w in ("shopping", "grocer", "boodschap")))):
        if wanted in lists:
            return wanted
    return lists[0] if lists else None


def _schema(current: dict | None = None, default_list: str | None = None) -> vol.Schema:
    """One form for setup and Reconfigure; optional fields can be cleared."""
    current = current or {}
    shopping_list = current.get("shopping_list", default_list)

    def suggested(key):
        return {"suggested_value": current.get(key)} if current.get(key) else {}

    return vol.Schema({
        vol.Optional("printer_entry", description=suggested("printer_entry")): selector.ConfigEntrySelector(
            selector.ConfigEntrySelectorConfig(integration="epson_receipt_printer")),
        vol.Optional("label_entry", description=suggested("label_entry")): selector.ConfigEntrySelector(
            selector.ConfigEntrySelectorConfig(integration="brother_label_printer")),
        vol.Required("shopping_list", **({"default": shopping_list} if shopping_list else {})): selector.EntitySelector(
            selector.EntitySelectorConfig(domain="todo")),
        vol.Optional("telegram_entity", description=suggested("telegram_entity")): selector.EntitySelector(
            selector.EntitySelectorConfig(domain="notify", integration="telegram_bot")),
        vol.Optional("satellite", description=suggested("satellite")): selector.EntitySelector(
            selector.EntitySelectorConfig(domain="assist_satellite")),
    })


def _check(hass, user_input) -> dict:
    """A list that is gone (renamed or removed) would make every trip fail."""
    if user_input and hass.states.get(user_input["shopping_list"]) is None:
        return {"shopping_list": "list_missing"}
    return {}


class HouseholdShoppingConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_user(self, user_input=None):
        await self.async_set_unique_id(DOMAIN)
        self._abort_if_unique_id_configured()
        default_list = _default_list(self.hass)
        if default_list is None:
            return self.async_abort(reason="no_list")
        errors = _check(self.hass, user_input)
        if user_input is not None and not errors:
            return self.async_create_entry(title="Household Shopping", data=user_input)
        return self.async_show_form(step_id="user", data_schema=_schema(user_input, default_list), errors=errors)

    async def async_step_reconfigure(self, user_input=None):
        """Change printers, the list, or notifications without losing trip history."""
        entry = self._get_reconfigure_entry()
        errors = _check(self.hass, user_input)
        if user_input is not None and not errors:
            # Replace rather than merge, so a cleared optional field is removed.
            return self.async_update_reload_and_abort(entry, data=user_input)
        return self.async_show_form(step_id="reconfigure", data_schema=_schema(user_input or dict(entry.data)), errors=errors)
