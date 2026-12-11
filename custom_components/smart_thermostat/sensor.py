"""Sensor platform for Smart Thermostat."""
from __future__ import annotations

from homeassistant.components.sensor import (
    SensorEntity,
    SensorDeviceClass,
    SensorStateClass,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import PERCENTAGE, UnitOfTemperature, UnitOfTime
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity import EntityCategory
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import (
    DOMAIN,
    ENTRY_TYPE_THERMOSTAT,
    ENTRY_TYPE_RADIATOR,
    ENTRY_TYPE_COOLER,
)
from .coordinator import SmartTrvCoordinator

SENSOR_DESCRIPTIONS = {
    ENTRY_TYPE_THERMOSTAT: [
        {
            "key": "temperature_error",
            "name": "temperature_error",
            "device_class": SensorDeviceClass.TEMPERATURE,
            "unit": UnitOfTemperature.CELSIUS,
            "category": EntityCategory.DIAGNOSTIC,
            "state_class": SensorStateClass.MEASUREMENT,
            "precision": 3,
        },
        {
            "key": "p_term",
            "name": "p_term",
            "device_class": None,
            "unit": PERCENTAGE,
            "category": EntityCategory.DIAGNOSTIC,
            "state_class": SensorStateClass.MEASUREMENT,
            "precision": 3,
        },
        {
            "key": "i_term",
            "name": "i_term",
            "device_class": None,
            "unit": PERCENTAGE,
            "category": EntityCategory.DIAGNOSTIC,
            "state_class": SensorStateClass.MEASUREMENT,
            "precision": 3,
        },
        {
            "key": "d_term",
            "name": "d_term",
            "device_class": None,
            "unit": PERCENTAGE,
            "category": EntityCategory.DIAGNOSTIC,
            "state_class": SensorStateClass.MEASUREMENT,
            "precision": 3,
        },
        {
            "key": "pid_output",
            "name": "pid_output",
            "device_class": None,
            "unit": PERCENTAGE,
            "category": EntityCategory.DIAGNOSTIC,
            "state_class": SensorStateClass.MEASUREMENT,
            "precision": 3,
        },
    ],
    ENTRY_TYPE_RADIATOR: [
        {
            "key": "current_position",
            "name": "current_position",
            "device_class": None,
            "unit": PERCENTAGE,
            "category": None,
            "state_class": SensorStateClass.MEASUREMENT,
            "precision": 3,
        },
        {
            "key": "effective_target_position",
            "name": "effective_target_position",
            "device_class": None,
            "unit": PERCENTAGE,
            "category": EntityCategory.DIAGNOSTIC,
            "state_class": SensorStateClass.MEASUREMENT,
            "precision": 3,
        },
        {
            "key": "position_error",
            "name": "position_error",
            "device_class": None,
            "unit": PERCENTAGE,
            "category": EntityCategory.DIAGNOSTIC,
            "state_class": SensorStateClass.MEASUREMENT,
            "precision": 3,
        },
        {
            "key": "current_offset",
            "name": "current_offset",
            "device_class": SensorDeviceClass.TEMPERATURE,
            "unit": UnitOfTemperature.CELSIUS,
            "category": EntityCategory.DIAGNOSTIC,
            "state_class": SensorStateClass.MEASUREMENT,
            "precision": 3,
        },
        {
            "key": "last_command_age",
            "name": "last_command_age",
            "device_class": SensorDeviceClass.DURATION,
            "unit": UnitOfTime.SECONDS,
            "category": EntityCategory.DIAGNOSTIC,
            "state_class": SensorStateClass.MEASUREMENT,
            "precision": 1,
        },
    ],
    ENTRY_TYPE_COOLER: [
        {
            "key": "current_position",
            "name": "current_position",
            "device_class": None,
            "unit": PERCENTAGE,
            "category": None,
            "state_class": SensorStateClass.MEASUREMENT,
            "precision": 1,
        },
        {
            "key": "effective_target_position",
            "name": "effective_target_position",
            "device_class": None,
            "unit": PERCENTAGE,
            "category": EntityCategory.DIAGNOSTIC,
            "state_class": SensorStateClass.MEASUREMENT,
            "precision": 1,
        },
        {
            "key": "position_error",
            "name": "position_error",
            "device_class": None,
            "unit": PERCENTAGE,
            "category": EntityCategory.DIAGNOSTIC,
            "state_class": SensorStateClass.MEASUREMENT,
            "precision": 1,
        },
        {
            "key": "last_command_age",
            "name": "last_command_age",
            "device_class": SensorDeviceClass.DURATION,
            "unit": UnitOfTime.SECONDS,
            "category": EntityCategory.DIAGNOSTIC,
            "state_class": SensorStateClass.MEASUREMENT,
            "precision": 1,
        },
    ],
}


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up sensor entities."""
    entry_data = hass.data[DOMAIN][entry.entry_id]
    thermostat_coordinator: SmartTrvCoordinator = entry_data["thermostat_coordinator"]
    actuator_coordinators: dict[str, SmartTrvCoordinator] = entry_data["radiator_coordinators"]

    entities = []

    # Сенсоры мастер-термостата
    for desc in SENSOR_DESCRIPTIONS[ENTRY_TYPE_THERMOSTAT]:
        entities.append(SmartTrvSensor(thermostat_coordinator, desc, unique_suffix=entry.entry_id))

    # Сенсоры радиаторов и кулеров
    for subentry_id, coord in actuator_coordinators.items():
        descriptions = SENSOR_DESCRIPTIONS.get(coord.entry_type, [])
        for desc in descriptions:
            entities.append(SmartTrvSensor(coord, desc, unique_suffix=f"{entry.entry_id}_{subentry_id}"))

    async_add_entities(entities)


class SmartTrvSensor(CoordinatorEntity, SensorEntity):
    """Representation of a Smart Thermostat sensor."""

    _attr_has_entity_name = True

    def __init__(
        self, coordinator: SmartTrvCoordinator, description: dict, unique_suffix: str
    ) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator)
        self._key = description["key"]
        self._precision = description.get("precision", 3)
        self._attr_translation_key = description["name"]
        self._attr_unique_id = f"{unique_suffix}_{self._key}"
        self._attr_device_class = description.get("device_class")
        self._attr_native_unit_of_measurement = description.get("unit")
        self._attr_entity_category = description.get("category")
        self._attr_state_class = description.get("state_class")
        self._attr_suggested_display_precision = self._precision
        self._attr_device_info = {
            "identifiers": {(DOMAIN, unique_suffix)},
        }

    @property
    def native_value(self) -> float | int | None:
        """Return the state of the sensor rounded to precision."""
        if not self.coordinator.data:
            return None
        raw_val = self.coordinator.data.get(self._key)
        if raw_val is None:
            return None
        try:
            return round(float(raw_val), self._precision)
        except (ValueError, TypeError):
            return raw_val