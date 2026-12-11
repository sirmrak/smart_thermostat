"""Switch platform for Smart Thermostat."""
from __future__ import annotations

import logging
from typing import Any

from homeassistant.components.switch import SwitchEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import SmartTrvCoordinator

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up switch entities."""
    entry_data = hass.data[DOMAIN][entry.entry_id]
    thermostat_coordinator: SmartTrvCoordinator = entry_data["thermostat_coordinator"]
    radiator_coordinators: dict[str, SmartTrvCoordinator] = entry_data["radiator_coordinators"]

    entities = [
        SmartTrvSwitch(thermostat_coordinator, "manual_mode", unique_suffix=entry.entry_id)
    ]

    for subentry_id, coord in radiator_coordinators.items():
        entities.append(
            SmartTrvSwitch(coord, "slave_enabled", unique_suffix=f"{entry.entry_id}_{subentry_id}")
        )

    async_add_entities(entities)


class SmartTrvSwitch(CoordinatorEntity, SwitchEntity):
    """Representation of a Smart Thermostat switch."""

    _attr_has_entity_name = True

    def __init__(
        self, coordinator: SmartTrvCoordinator, key: str, unique_suffix: str
    ) -> None:
        """Initialize the switch entity."""
        super().__init__(coordinator)
        self._key = key
        self._attr_translation_key = key
        self._attr_unique_id = f"{unique_suffix}_{key}"
        self._attr_device_info = {
            "identifiers": {(DOMAIN, unique_suffix)},
        }

    @property
    def is_on(self) -> bool:
        if self._key == "manual_mode":
            return self.coordinator.manual_mode
        if self._key == "slave_enabled":
            return self.coordinator.enabled
        return False

    async def async_turn_on(self, **kwargs: Any) -> None:
        if self._key == "manual_mode":
            self.coordinator.set_manual_mode(True)
        elif self._key == "slave_enabled":
            self.coordinator.set_enabled(True)
        self.async_write_ha_state()

    async def async_turn_off(self, **kwargs: Any) -> None:
        if self._key == "manual_mode":
            self.coordinator.set_manual_mode(False)
        elif self._key == "slave_enabled":
            self.coordinator.set_enabled(False)
        self.async_write_ha_state()