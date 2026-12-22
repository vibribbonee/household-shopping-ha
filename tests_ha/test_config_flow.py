"""Setup on a fresh Home Assistant: an existing list is offered, a missing one is refused."""
from __future__ import annotations

from homeassistant import config_entries
from homeassistant.config_entries import ConfigEntryState

import custom_components.household_shopping  # noqa: F401  (loads this checkout)

DOMAIN = "household_shopping"


async def _start(hass):
    return await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})


async def test_no_list_at_all_says_what_to_add(hass):
    result = await _start(hass)
    assert result["type"] == "abort" and result["reason"] == "no_list"


async def test_offers_the_list_that_exists_and_sets_up(hass):
    hass.states.async_set("todo.groceries", "0")
    hass.states.async_set("todo.chores", "0")
    result = await _start(hass)
    default = next(k.default() for k in result["data_schema"].schema if k == "shopping_list")
    assert default == "todo.groceries"
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"shopping_list": default})
    assert result["type"] == "create_entry"
    await hass.async_block_till_done()
    assert hass.config_entries.async_entries(DOMAIN)[0].state is ConfigEntryState.LOADED


async def test_a_missing_list_is_refused(hass):
    hass.states.async_set("todo.groceries", "0")
    result = await _start(hass)
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"shopping_list": "todo.gone"})
    assert result["type"] == "form" and result["errors"] == {"shopping_list": "list_missing"}
