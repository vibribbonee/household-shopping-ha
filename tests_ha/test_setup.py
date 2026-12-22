"""Setup, the auto-served card, and Reconfigure inside Home Assistant."""
from __future__ import annotations

from homeassistant import config_entries
from homeassistant.components.frontend import DATA_EXTRA_MODULE_URL
from homeassistant.setup import async_setup_component
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    MockModule,
    mock_integration,
)

from custom_components.household_shopping import CARD_URL, DOMAIN

DATA = {"printer_entry": "epson-entry", "shopping_list": "todo.shopping", "satellite": "assist_satellite.kitchen"}


async def _setup(hass):
    mock_integration(hass, MockModule("epson_receipt_printer"))
    assert await async_setup_component(hass, "todo", {})
    entry = MockConfigEntry(domain=DOMAIN, unique_id=DOMAIN, data=dict(DATA), title="Household Shopping")
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


async def test_setup_serves_the_card_without_a_manual_resource(hass, hass_client):
    await _setup(hass)
    assert hass.states.get("sensor.household_shopping") is not None
    urls = hass.data[DATA_EXTRA_MODULE_URL].urls
    assert any(url.startswith(CARD_URL) for url in urls)
    client = await hass_client()
    response = await client.get(CARD_URL)
    assert response.status == 200
    assert "household-shopping-card" in await response.text()


async def test_reconfigure_replaces_settings_and_can_clear_optional_ones(hass):
    entry = await _setup(hass)
    hass.states.async_set("todo.groceries", "0")
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_RECONFIGURE, "entry_id": entry.entry_id}
    )
    assert result["step_id"] == "reconfigure"
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"printer_entry": "epson-entry", "shopping_list": "todo.groceries"}
    )
    assert result["reason"] == "reconfigure_successful"
    await hass.async_block_till_done()
    assert dict(entry.data) == {"printer_entry": "epson-entry", "shopping_list": "todo.groceries"}


async def test_a_fresh_install_has_no_stores_until_you_add_one(hass):
    await _setup(hass)
    state = hass.states.get("sensor.household_shopping")
    assert state.attributes["stores"] == []
    hass.states.async_set("person.alex", "home", {"user_id": "alex", "friendly_name": "Alex"})
    await hass.services.async_call(DOMAIN, "request", {"operation": "save_store", "store": "Corner Shop", "alias": "cs",
                                                       "user_id": "alex"}, blocking=True)
    await hass.async_block_till_done()
    state = hass.states.get("sensor.household_shopping")
    assert state.attributes["stores"] == ["Corner Shop"]
    assert state.attributes["store_aliases"] == {"Corner Shop": "cs"}


async def test_works_without_the_receipt_printer_integration(hass):
    """A fresh install with only a to-do list: no Epson integration installed at all."""
    assert await async_setup_component(hass, "todo", {})
    entry = MockConfigEntry(domain=DOMAIN, unique_id=DOMAIN, data={"shopping_list": "todo.shopping"}, title="Household Shopping")
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    state = hass.states.get("sensor.household_shopping")
    assert state is not None
    assert state.attributes["printer_available"] is False


async def test_setup_form_needs_only_a_shopping_list(hass):
    hass.states.async_set("todo.shopping", "0")
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"shopping_list": "todo.shopping"})
    assert result["type"] == "create_entry"
    assert result["data"] == {"shopping_list": "todo.shopping"}


async def test_set_up_during_boot_then_reloaded_and_unloaded_cleanly(hass, caplog):
    """Set up before Home Assistant has started, as at every boot; then reload and unload."""
    from homeassistant.config_entries import ConfigEntryState
    from homeassistant.const import EVENT_HOMEASSISTANT_STARTED
    from homeassistant.core import CoreState

    hass.set_state(CoreState.not_running)
    assert await async_setup_component(hass, "todo", {})
    entry = MockConfigEntry(domain=DOMAIN, unique_id=DOMAIN, data={"shopping_list": "todo.shopping"}, title="Household Shopping")
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    hass.set_state(CoreState.running)
    hass.bus.async_fire(EVENT_HOMEASSISTANT_STARTED)
    await hass.async_block_till_done()

    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.NOT_LOADED
    assert not hass.services.has_service(DOMAIN, "request")
    assert "Unable to remove unknown job listener" not in caplog.text


async def test_the_card_can_find_the_list_and_knows_about_telegram(hass):
    """The card shows the to-do list itself and hides Telegram until it is set up."""
    from pytest_homeassistant_custom_component.common import MockConfigEntry

    entry = MockConfigEntry(domain="household_shopping", data={"shopping_list": "todo.groceries"})
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    attributes = hass.states.get("sensor.household_shopping").attributes
    assert attributes["shopping_list"] == "todo.groceries"
    assert attributes["telegram_available"] is False
