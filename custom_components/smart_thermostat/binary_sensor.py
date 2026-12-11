"""Binary sensor platform for Smart Thermostat."""
from __future__ import annotations

from homeassistant.components.binary_sensor import BinarySensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import SmartTrvCoordinator


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up binary sensors for Radiators."""
    entry_data = hass.data[DOMAIN][entry.entry_id]
    radiator_coordinators: dict[str, SmartTrvCoordinator] = entry_data["radiator_coordinators"]

    entities = [
        SmartTrvBinarySensor(coord, unique_suffix=f"{entry.entry_id}_{subentry_id}")
        for subentry_id, coord in radiator_coordinators.items()
    ]
    async_add_entities(entities)


class SmartTrvBinarySensor(CoordinatorEntity, BinarySensorEntity):
    """Representation of a Smart Thermostat radiator actuating binary sensor."""

    _attr_has_entity_name = True
    _attr_translation_key = "is_actuating"

    def __init__(self, coordinator: SmartTrvCoordinator, unique_suffix: str) -> None:
        """Initialize binary sensor."""
        super().__init__(coordinator)
        self._attr_unique_id = f"{unique_suffix}_is_actuating"
        self._attr_device_info = {
            "identifiers": {(DOMAIN, unique_suffix)},
        }

    @property
    def is_on(self) -> bool:
        if not self.coordinator.data:
            return False
        return self.coordinator.data.get("is_actuating", False)