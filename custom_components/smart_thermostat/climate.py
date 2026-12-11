"""Climate platform for Smart Thermostat."""
from __future__ import annotations

import logging
from typing import Any

from homeassistant.components.climate import (
    ClimateEntity,
    ClimateEntityFeature,
    HVACAction,
    HVACMode,
)
from homeassistant.components.climate.const import (
    PRESET_AWAY,
    PRESET_BOOST,
    PRESET_COMFORT,
    PRESET_HOME,
    PRESET_SLEEP,
    PRESET_NONE,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import UnitOfTemperature
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.restore_state import RestoreEntity
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import (
    DOMAIN,
    CONF_HVAC_MODES,
    CONF_MIN_TEMP,
    CONF_MAX_TEMP,
    CONF_TARGET_TEMP_STEP,
    HVAC_MODE_OPTION_HEAT_ONLY,
    HVAC_MODE_OPTION_COOL_ONLY,
    CONF_PRESET_HOME,
    CONF_PRESET_COMFORT,
    CONF_PRESET_SLEEP,
    CONF_PRESET_AWAY,
    CONF_PRESET_BOOST,
    DEFAULT_MIN_TEMP,
    DEFAULT_MAX_TEMP,
    DEFAULT_TARGET_TEMP_STEP,
    DEFAULT_PRESET_HOME,
    DEFAULT_PRESET_COMFORT,
    DEFAULT_PRESET_SLEEP,
    DEFAULT_PRESET_AWAY,
    DEFAULT_PRESET_BOOST,
)
from .coordinator import SmartTrvCoordinator

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the climate entity for the Thermostat entry."""
    entry_data = hass.data[DOMAIN][entry.entry_id]
    thermostat_coordinator: SmartTrvCoordinator = entry_data["thermostat_coordinator"]

    async_add_entities([SmartTrvClimate(thermostat_coordinator, entry)])


class SmartTrvClimate(CoordinatorEntity, RestoreEntity, ClimateEntity):
    """Representation of the Smart Thermostat virtual climate entity."""

    _attr_has_entity_name = True
    _attr_translation_key = "master_thermostat"
    _attr_supported_features = (
        ClimateEntityFeature.TARGET_TEMPERATURE | ClimateEntityFeature.PRESET_MODE
    )
    _attr_native_temperature_unit = UnitOfTemperature.CELSIUS
    _attr_preset_modes = [
        PRESET_NONE,
        PRESET_HOME,
        PRESET_COMFORT,
        PRESET_SLEEP,
        PRESET_AWAY,
        PRESET_BOOST,
    ]

    def __init__(self, coordinator: SmartTrvCoordinator, entry: ConfigEntry) -> None:
        """Initialize the climate entity."""
        super().__init__(coordinator)
        self._entry = entry
        self._attr_unique_id = f"{entry.entry_id}_climate"
        self._attr_device_info = {
            "identifiers": {(DOMAIN, entry.entry_id)},
        }

        # Настраиваемые границы температур и шаг
        self._attr_min_temp = float(entry.data.get(CONF_MIN_TEMP, DEFAULT_MIN_TEMP))
        self._attr_max_temp = float(entry.data.get(CONF_MAX_TEMP, DEFAULT_MAX_TEMP))
        self._attr_target_temperature_step = float(entry.data.get(CONF_TARGET_TEMP_STEP, DEFAULT_TARGET_TEMP_STEP))

        # Формирование поддерживаемых режимов работы (heat, cool или оба)
        modes_cfg = entry.data.get(CONF_HVAC_MODES)
        if modes_cfg == HVAC_MODE_OPTION_HEAT_ONLY:
            self._attr_hvac_modes = [HVACMode.OFF, HVACMode.HEAT]
        elif modes_cfg == HVAC_MODE_OPTION_COOL_ONLY:
            self._attr_hvac_modes = [HVACMode.OFF, HVACMode.COOL]
        else:
            self._attr_hvac_modes = [HVACMode.OFF, HVACMode.HEAT, HVACMode.COOL]

        self._target_temperature = coordinator.target_temperature
        self._hvac_mode = HVACMode.OFF
        self._preset_mode = PRESET_NONE

    async def async_added_to_hass(self) -> None:
        """Restore previous state on startup."""
        await super().async_added_to_hass()
        last_state = await self.async_get_last_state()

        if last_state:
            # Восстанавливаем только разрешённый режим
            if last_state.state in self._attr_hvac_modes:
                self._hvac_mode = HVACMode(last_state.state)

            target = last_state.attributes.get("temperature")
            if target is not None:
                try:
                    val = float(target)
                    self._target_temperature = max(self._attr_min_temp, min(self._attr_max_temp, val))
                except (ValueError, TypeError):
                    pass

            preset = last_state.attributes.get("preset_mode")
            if preset in self._attr_preset_modes:
                self._preset_mode = preset

            _LOGGER.info(
                "Restored thermostat %s state: mode=%s, target=%.1f°C, preset=%s",
                self.coordinator.name, self._hvac_mode, self._target_temperature, self._preset_mode
            )

            await self.coordinator.restore_state(
                hvac_mode=self._hvac_mode.value,
                target_temperature=self._target_temperature,
            )

    @property
    def native_current_temperature(self) -> float | None:
        if self.coordinator.data and "room_temp" in self.coordinator.data:
            return self.coordinator.data["room_temp"]
        return None

    @property
    def native_target_temperature(self) -> float | None:
        return self._target_temperature

    @property
    def hvac_mode(self) -> HVACMode | None:
        return self._hvac_mode

    @property
    def hvac_action(self) -> HVACAction:
        if self._hvac_mode == HVACMode.OFF:
            return HVACAction.OFF

        position = self.coordinator.position
        if position > 0.0:
            return HVACAction.HEATING if self._hvac_mode == HVACMode.HEAT else HVACAction.COOLING

        return HVACAction.IDLE

    @property
    def preset_mode(self) -> str | None:
        return self._preset_mode

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return entity specific state attributes with only clean 'position' and 'status'."""
        pos = round(self.coordinator.position, 1)
        return {
            "position": pos,
            "status": self.hvac_action.value,
        }

    @callback
    def _handle_coordinator_update(self) -> None:
        self._target_temperature = self.coordinator.target_temperature
        self._hvac_mode = HVACMode(self.coordinator.hvac_mode)
        self.async_write_ha_state()

    async def async_set_hvac_mode(self, hvac_mode: HVACMode) -> None:
        self._hvac_mode = hvac_mode
        await self.coordinator.set_hvac_mode(hvac_mode.value)
        self.async_write_ha_state()

    async def async_set_temperature(self, **kwargs: Any) -> None:
        if (temperature := kwargs.get("temperature")) is not None:
            clamped_temp = max(self._attr_min_temp, min(self._attr_max_temp, float(temperature)))
            self._target_temperature = clamped_temp
            self._preset_mode = PRESET_NONE
            await self.coordinator.set_target_temperature(clamped_temp)
            self.async_write_ha_state()

    async def async_set_preset_mode(self, preset_mode: str) -> None:
        self._preset_mode = preset_mode
        target_temp = self._target_temperature

        preset_map = {
            PRESET_HOME: CONF_PRESET_HOME,
            PRESET_COMFORT: CONF_PRESET_COMFORT,
            PRESET_SLEEP: CONF_PRESET_SLEEP,
            PRESET_AWAY: CONF_PRESET_AWAY,
            PRESET_BOOST: CONF_PRESET_BOOST,
        }
        default_map = {
            PRESET_HOME: DEFAULT_PRESET_HOME,
            PRESET_COMFORT: DEFAULT_PRESET_COMFORT,
            PRESET_SLEEP: DEFAULT_PRESET_SLEEP,
            PRESET_AWAY: DEFAULT_PRESET_AWAY,
            PRESET_BOOST: DEFAULT_PRESET_BOOST,
        }

        if preset_mode in preset_map:
            raw_target = self.coordinator.entry.data.get(
                preset_map[preset_mode], default_map[preset_mode]
            )
            target_temp = max(self._attr_min_temp, min(self._attr_max_temp, float(raw_target)))

        if target_temp != self._target_temperature:
            self._target_temperature = target_temp
            await self.coordinator.set_target_temperature(target_temp)

        self.async_write_ha_state()