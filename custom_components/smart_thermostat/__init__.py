"""The Smart Thermostat integration."""
from __future__ import annotations

import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er

from .const import (
    DOMAIN,
    PLATFORMS,
    CONF_MIN_MAX_ENTRY_ID,
    ENTRY_TYPE_COOLER,
)
from .coordinator import SmartTrvCoordinator

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up Smart Thermostat (Root) and its Actuators (Subentries)."""
    device_registry = dr.async_get(hass)
    ent_reg = er.async_get(hass)

    # 1. Родительское устройство: сам Термостат комнаты
    parent_device = device_registry.async_get_or_create(
        config_entry_id=entry.entry_id,
        identifiers={(DOMAIN, entry.entry_id)},
        name=entry.title,
        model="Virtual Room Thermostat",
        manufacturer="Smart Thermostat",
    )

    # 2. Создаем координатор для мастер-термостата
    thermostat_coordinator = SmartTrvCoordinator(hass, entry, subentry=None)
    await thermostat_coordinator.async_config_entry_first_refresh()
    await thermostat_coordinator.async_setup()

    min_max_id = entry.data.get(CONF_MIN_MAX_ENTRY_ID)
    if min_max_id:
        for ent in er.async_entries_for_config_entry(ent_reg, min_max_id):
            ent_reg.async_update_entity(ent.entity_id, device_id=parent_device.id)

    # 3. Создаем координаторы для дочерних радиаторов и кулеров (Subentries)
    actuator_coordinators: dict[str, SmartTrvCoordinator] = {}
    for subentry in entry.subentries.values():
        entry_type = subentry.data.get("entry_type")
        model_name = "Cooler PWM Actuator" if entry_type == ENTRY_TYPE_COOLER else "Radiator Actuator"

        device_registry.async_get_or_create(
            config_entry_id=entry.entry_id,
            identifiers={(DOMAIN, f"{entry.entry_id}_{subentry.subentry_id}")},
            name=subentry.title,
            model=model_name,
            manufacturer="Smart Thermostat",
            via_device_id=parent_device.id,
        )

        coord = SmartTrvCoordinator(hass, entry, subentry=subentry)
        await coord.async_config_entry_first_refresh()
        await coord.async_setup()
        actuator_coordinators[subentry.subentry_id] = coord

    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = {
        "parent_device_id": parent_device.id,
        "thermostat_coordinator": thermostat_coordinator,
        "radiator_coordinators": actuator_coordinators,
        "subentry_count": len(entry.subentries),
    }

    entry.async_on_unload(entry.add_update_listener(async_check_reload_entry))

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_check_reload_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Reload entry only when actuators count changes."""
    entry_data = hass.data.get(DOMAIN, {}).get(entry.entry_id)
    if not entry_data:
        return

    old_count = entry_data.get("subentry_count", 0)
    new_count = len(entry.subentries)

    if old_count != new_count:
        _LOGGER.debug("Actuators count changed (%d -> %d), reloading %s", old_count, new_count, entry.title)
        await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload thermostat and its actuators."""
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unload_ok:
        entry_data = hass.data[DOMAIN].pop(entry.entry_id, None)
        if entry_data:
            await entry_data["thermostat_coordinator"].async_teardown()
            for coord in entry_data["radiator_coordinators"].values():
                await coord.async_teardown()
    return unload_ok


async def async_remove_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Clean up associated min_max entries when thermostat is deleted."""
    min_max_id = entry.data.get(CONF_MIN_MAX_ENTRY_ID)
    if min_max_id:
        _LOGGER.info("Cleaning up min_max helper for deleted thermostat %s", entry.title)
        await hass.config_entries.async_remove(min_max_id)