"""Number platform for Smart Thermostat."""
from __future__ import annotations

import logging
from typing import Any

from homeassistant.components.number import NumberEntity, NumberMode
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import (
    DOMAIN,
    CONF_KP,
    CONF_KI,
    CONF_KD,
    ENTRY_TYPE_THERMOSTAT,
    ENTRY_TYPE_RADIATOR,
    ENTRY_TYPE_COOLER,
)
from .coordinator import SmartTrvCoordinator

_LOGGER = logging.getLogger(__name__)

NUMBER_DESCRIPTIONS = {
    ENTRY_TYPE_THERMOSTAT: [
        {"key": "manual_position", "name": "manual_position", "min": 0, "max": 100, "step": 1, "mode": NumberMode.SLIDER},
        {"key": CONF_KP, "name": "kp", "min": 0, "max": 500, "step": 1, "mode": NumberMode.BOX},
        {"key": CONF_KI, "name": "ki", "min": 0, "max": 50, "step": 0.1, "mode": NumberMode.BOX},
        {"key": CONF_KD, "name": "kd", "min": 0, "max": 50, "step": 0.1, "mode": NumberMode.BOX},
        {"key": "d_filter", "name": "d_filter", "min": 0.0, "max": 0.99, "step": 0.05, "mode": NumberMode.SLIDER},
        {"key": "error_deadband", "name": "error_deadband", "min": 0.001, "max": 1.0, "step": 0.001, "mode": NumberMode.BOX},
    ],
    ENTRY_TYPE_RADIATOR: [
        {"key": "max_position", "name": "max_position", "min": 0, "max": 100, "step": 1, "mode": NumberMode.SLIDER},
        {"key": "deadband", "name": "deadband", "min": 1, "max": 20, "step": 1, "mode": NumberMode.BOX},
        {"key": "step", "name": "step", "min": 0.1, "max": 2.0, "step": 0.1, "mode": NumberMode.BOX},
        {"key": "hold_off", "name": "hold_off", "min": 10, "max": 300, "step": 5, "mode": NumberMode.BOX},
        {"key": "debounce", "name": "debounce", "min": 0, "max": 60, "step": 1, "mode": NumberMode.BOX},
    ],
    ENTRY_TYPE_COOLER: [
        {"key": "min_speed", "name": "min_speed", "min": 0, "max": 50, "step": 1, "mode": NumberMode.SLIDER},
        {"key": "max_speed", "name": "max_speed", "min": 50, "max": 100, "step": 1, "mode": NumberMode.SLIDER},
        {"key": "hold_off", "name": "hold_off", "min": 1, "max": 60, "step": 1, "mode": NumberMode.BOX},
        {"key": "deadband", "name": "deadband", "min": 0.5, "max": 10.0, "step": 0.5, "mode": NumberMode.BOX},
    ],
}


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up number entities."""
    entry_data = hass.data[DOMAIN][entry.entry_id]
    thermostat_coordinator: SmartTrvCoordinator = entry_data["thermostat_coordinator"]
    actuator_coordinators: dict[str, SmartTrvCoordinator] = entry_data["radiator_coordinators"]

    entities = []

    for desc in NUMBER_DESCRIPTIONS[ENTRY_TYPE_THERMOSTAT]:
        entities.append(SmartTrvNumber(thermostat_coordinator, desc, unique_suffix=entry.entry_id))

    for subentry_id, coord in actuator_coordinators.items():
        descriptions = NUMBER_DESCRIPTIONS.get(coord.entry_type, [])
        for desc in descriptions:
            entities.append(SmartTrvNumber(coord, desc, unique_suffix=f"{entry.entry_id}_{subentry_id}"))

    async_add_entities(entities)


class SmartTrvNumber(CoordinatorEntity, NumberEntity):
    """Representation of a Smart Thermostat number setting."""

    _attr_has_entity_name = True

    def __init__(
        self, coordinator: SmartTrvCoordinator, description: dict, unique_suffix: str
    ) -> None:
        super().__init__(coordinator)
        self._key = description["key"]
        self._attr_translation_key = description["name"]
        self._attr_unique_id = f"{unique_suffix}_{self._key}"
        self._attr_native_min_value = description["min"]
        self._attr_native_max_value = description["max"]
        self._attr_native_step = description["step"]
        self._attr_mode = description["mode"]
        self._attr_device_info = {
            "identifiers": {(DOMAIN, unique_suffix)},
        }

    @property
    def native_value(self) -> float | None:
        if self._key == "manual_position":
            return self.coordinator.manual_position
        if self._key == CONF_KP:
            return self.coordinator.pid.kp
        if self._key == CONF_KI:
            return self.coordinator.pid.ki
        if self._key == CONF_KD:
            return self.coordinator.pid.kd
        if self._key == "d_filter":
            return self.coordinator.pid.d_filter
        if self._key == "error_deadband":
            return self.coordinator.pid.error_deadband
        if self._key == "deadband":
            return self.coordinator.pwm.deadband if self.coordinator.entry_type == ENTRY_TYPE_COOLER else self.coordinator.nudge.deadband
        if self._key == "step":
            return self.coordinator.nudge.step
        if self._key == "hold_off":
            return self.coordinator.pwm.hold_off if self.coordinator.entry_type == ENTRY_TYPE_COOLER else self.coordinator.nudge.hold_off
        if self._key == "min_speed":
            return self.coordinator.pwm.min_speed
        if self._key == "max_speed":
            return self.coordinator.pwm.max_speed
        return getattr(self.coordinator, self._key, None)

    async def async_set_native_value(self, value: float) -> None:
        if self._key == "manual_position":
            self.coordinator.set_manual_position(value)
        else:
            self.coordinator.update_runtime_params(self._key, value)
            if self.coordinator.subentry:
                new_data = {**self.coordinator.subentry.data, self._key: value}
                self.hass.config_entries.async_update_subentry(
                    self.coordinator.entry, self.coordinator.subentry, data=new_data
                )
            else:
                new_data = {**self.coordinator.entry.data, self._key: value}
                self.hass.config_entries.async_update_entry(
                    self.coordinator.entry, data=new_data
                )

        self.async_write_ha_state()