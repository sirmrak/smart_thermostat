"""Config flow for Smart Thermostat: Thermostat is Root Entry, Actuators are Subentries. New"""
from __future__ import annotations

import logging
from typing import Any

import voluptuous as vol

from homeassistant import config_entries
from homeassistant.config_entries import ConfigSubentryFlow, SubentryFlowResult
from homeassistant.data_entry_flow import FlowResult
from homeassistant.helpers import selector

from .const import (
    DOMAIN,
    CONF_PHYSICAL_TRVS,
    CONF_TEMP_SENSORS,
    CONF_LOG_LEVEL,
    CONF_POSITION_SENSOR,
    CONF_ACTUATOR_ENTITY,
    CONF_MIN_SPEED,
    CONF_MAX_SPEED,
    CONF_MIN_MAX_ENTRY_ID,
    CONF_HVAC_MODES,
    CONF_MIN_TEMP,
    CONF_MAX_TEMP,
    CONF_TARGET_TEMP_STEP,
    HVAC_MODE_OPTION_BOTH,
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
    DEFAULT_DEADBAND,
    DEFAULT_STEP,
    DEFAULT_MAX_POSITION,
    DEFAULT_MIN_SPEED,
    DEFAULT_MAX_SPEED,
    DEFAULT_COOLER_HOLD_OFF,
    DEFAULT_COOLER_DEADBAND,
    DEFAULT_HOLD_OFF,
    DEFAULT_DEBOUNCE,
    DEFAULT_LOG_LEVEL,
    DEFAULT_PRESET_HOME,
    DEFAULT_PRESET_COMFORT,
    DEFAULT_PRESET_SLEEP,
    DEFAULT_PRESET_AWAY,
    DEFAULT_PRESET_BOOST,
    SUBENTRY_RADIATOR,
    SUBENTRY_COOLER,
    ENTRY_TYPE_COOLER,
    ENTRY_TYPE_RADIATOR,
)

_LOGGER = logging.getLogger(__name__)

THERMOSTAT_SCHEMA = vol.Schema(
    {
        vol.Required("name"): selector.TextSelector(),
        vol.Required(CONF_TEMP_SENSORS): selector.EntitySelector(
            selector.EntitySelectorConfig(
                domain="sensor", device_class="temperature", multiple=True
            )
        ),
        vol.Optional(CONF_HVAC_MODES, default=HVAC_MODE_OPTION_BOTH): selector.SelectSelector(
            selector.SelectSelectorConfig(
                options=[
                    HVAC_MODE_OPTION_BOTH,
                    HVAC_MODE_OPTION_HEAT_ONLY,
                    HVAC_MODE_OPTION_COOL_ONLY,
                ],
                mode=selector.SelectSelectorMode.DROPDOWN,
                translation_key="hvac_modes_option",
            )
        ),
        vol.Optional(CONF_MIN_TEMP, default=DEFAULT_MIN_TEMP): selector.NumberSelector(
            selector.NumberSelectorConfig(min=0.0, max=25.0, step=0.5, mode=selector.NumberSelectorMode.BOX)
        ),
        vol.Optional(CONF_MAX_TEMP, default=DEFAULT_MAX_TEMP): selector.NumberSelector(
            selector.NumberSelectorConfig(min=20.0, max=50.0, step=0.5, mode=selector.NumberSelectorMode.BOX)
        ),
        vol.Optional(CONF_TARGET_TEMP_STEP, default=DEFAULT_TARGET_TEMP_STEP): selector.SelectSelector(
            selector.SelectSelectorConfig(
                options=["0.1", "0.2", "0.5", "1.0"],
                mode=selector.SelectSelectorMode.DROPDOWN,
            )
        ),
        vol.Optional(CONF_LOG_LEVEL, default=DEFAULT_LOG_LEVEL): selector.SelectSelector(
            selector.SelectSelectorConfig(
                options=["debug", "info", "warning", "error"],
                mode=selector.SelectSelectorMode.DROPDOWN,
            )
        ),
        vol.Optional(CONF_PRESET_HOME, default=DEFAULT_PRESET_HOME): selector.NumberSelector(
            selector.NumberSelectorConfig(min=5.0, max=35.0, step=0.5, mode=selector.NumberSelectorMode.BOX)
        ),
        vol.Optional(CONF_PRESET_COMFORT, default=DEFAULT_PRESET_COMFORT): selector.NumberSelector(
            selector.NumberSelectorConfig(min=5.0, max=35.0, step=0.5, mode=selector.NumberSelectorMode.BOX)
        ),
        vol.Optional(CONF_PRESET_SLEEP, default=DEFAULT_PRESET_SLEEP): selector.NumberSelector(
            selector.NumberSelectorConfig(min=5.0, max=35.0, step=0.5, mode=selector.NumberSelectorMode.BOX)
        ),
        vol.Optional(CONF_PRESET_AWAY, default=DEFAULT_PRESET_AWAY): selector.NumberSelector(
            selector.NumberSelectorConfig(min=5.0, max=35.0, step=0.5, mode=selector.NumberSelectorMode.BOX)
        ),
        vol.Optional(CONF_PRESET_BOOST, default=DEFAULT_PRESET_BOOST): selector.NumberSelector(
            selector.NumberSelectorConfig(min=5.0, max=35.0, step=0.5, mode=selector.NumberSelectorMode.BOX)
        ),
    }
)

RADIATOR_SCHEMA = vol.Schema(
    {
        vol.Required("name"): selector.TextSelector(),
        vol.Required(CONF_PHYSICAL_TRVS): selector.EntitySelector(
            selector.EntitySelectorConfig(domain="climate", multiple=False)
        ),
        vol.Required(CONF_POSITION_SENSOR): selector.EntitySelector(
            selector.EntitySelectorConfig(domain="sensor")
        ),
        vol.Optional("max_position", default=DEFAULT_MAX_POSITION): selector.NumberSelector(
            selector.NumberSelectorConfig(min=0.0, max=100.0, step=1.0, mode=selector.NumberSelectorMode.BOX)
        ),
        vol.Optional("deadband", default=DEFAULT_DEADBAND): selector.NumberSelector(
            selector.NumberSelectorConfig(min=1.0, max=20.0, step=1.0, mode=selector.NumberSelectorMode.BOX)
        ),
        vol.Optional("step", default=DEFAULT_STEP): selector.NumberSelector(
            selector.NumberSelectorConfig(min=0.1, max=2.0, step=0.1, mode=selector.NumberSelectorMode.BOX)
        ),
        vol.Optional("hold_off", default=DEFAULT_HOLD_OFF): selector.NumberSelector(
            selector.NumberSelectorConfig(min=10, max=300, step=5, mode=selector.NumberSelectorMode.BOX)
        ),
        vol.Optional("debounce", default=DEFAULT_DEBOUNCE): selector.NumberSelector(
            selector.NumberSelectorConfig(min=0, max=60, step=1, mode=selector.NumberSelectorMode.BOX)
        ),
        vol.Optional(CONF_LOG_LEVEL, default=DEFAULT_LOG_LEVEL): selector.SelectSelector(
            selector.SelectSelectorConfig(
                options=["debug", "info", "warning", "error"],
                mode=selector.SelectSelectorMode.DROPDOWN,
            )
        ),
    }
)

COOLER_SCHEMA = vol.Schema(
    {
        vol.Required("name"): selector.TextSelector(),
        vol.Required(CONF_ACTUATOR_ENTITY): selector.EntitySelector(
            selector.EntitySelectorConfig(domain=["light", "fan", "number"])
        ),
        vol.Optional(CONF_MIN_SPEED, default=DEFAULT_MIN_SPEED): selector.NumberSelector(
            selector.NumberSelectorConfig(min=0.0, max=50.0, step=1.0, mode=selector.NumberSelectorMode.BOX)
        ),
        vol.Optional(CONF_MAX_SPEED, default=DEFAULT_MAX_SPEED): selector.NumberSelector(
            selector.NumberSelectorConfig(min=50.0, max=100.0, step=1.0, mode=selector.NumberSelectorMode.BOX)
        ),
        vol.Optional("hold_off", default=DEFAULT_COOLER_HOLD_OFF): selector.NumberSelector(
            selector.NumberSelectorConfig(min=1, max=60, step=1, mode=selector.NumberSelectorMode.BOX)
        ),
        vol.Optional("deadband", default=DEFAULT_COOLER_DEADBAND): selector.NumberSelector(
            selector.NumberSelectorConfig(min=0.5, max=10.0, step=0.5, mode=selector.NumberSelectorMode.BOX)
        ),
        vol.Optional(CONF_LOG_LEVEL, default=DEFAULT_LOG_LEVEL): selector.SelectSelector(
            selector.SelectSelectorConfig(
                options=["debug", "info", "warning", "error"],
                mode=selector.SelectSelectorMode.DROPDOWN,
            )
        ),
    }
)


class SmartTrvConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle creating a Virtual Room Thermostat."""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        if user_input is not None:
            min_max_entry_id = None
            try:
                min_max_data = {
                    "name": f"{user_input['name']} Avg Temp",
                    "type": "mean",
                    "entity_ids": user_input[CONF_TEMP_SENSORS],
                    "round_digits": 2,
                }
                flow_result = await self.hass.config_entries.flow.async_init(
                    "min_max", context={"source": "user"}, data=min_max_data
                )
                if flow_result["type"] == "create_entry":
                    min_max_entry_id = flow_result["result"].entry_id
                    _LOGGER.info("Created min_max helper: %s", min_max_entry_id)
            except Exception as err:
                _LOGGER.error("Failed to create min_max helper: %s", err)

            return self.async_create_entry(
                title=user_input["name"],
                data={
                    CONF_TEMP_SENSORS: user_input[CONF_TEMP_SENSORS],
                    CONF_MIN_MAX_ENTRY_ID: min_max_entry_id,
                    CONF_HVAC_MODES: user_input.get(CONF_HVAC_MODES, HVAC_MODE_OPTION_BOTH),
                    CONF_MIN_TEMP: float(user_input.get(CONF_MIN_TEMP, DEFAULT_MIN_TEMP)),
                    CONF_MAX_TEMP: float(user_input.get(CONF_MAX_TEMP, DEFAULT_MAX_TEMP)),
                    CONF_TARGET_TEMP_STEP: float(user_input.get(CONF_TARGET_TEMP_STEP, DEFAULT_TARGET_TEMP_STEP)),
                    CONF_LOG_LEVEL: user_input.get(CONF_LOG_LEVEL, DEFAULT_LOG_LEVEL),
                    CONF_PRESET_HOME: user_input.get(CONF_PRESET_HOME, DEFAULT_PRESET_HOME),
                    CONF_PRESET_COMFORT: user_input.get(CONF_PRESET_COMFORT, DEFAULT_PRESET_COMFORT),
                    CONF_PRESET_SLEEP: user_input.get(CONF_PRESET_SLEEP, DEFAULT_PRESET_SLEEP),
                    CONF_PRESET_AWAY: user_input.get(CONF_PRESET_AWAY, DEFAULT_PRESET_AWAY),
                    CONF_PRESET_BOOST: user_input.get(CONF_PRESET_BOOST, DEFAULT_PRESET_BOOST),
                },
            )

        return self.async_show_form(
            step_id="user",
            data_schema=THERMOSTAT_SCHEMA,
        )

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        entry = self._get_reconfigure_entry()

        if user_input is not None:
            return self.async_update_reload_and_abort(
                entry,
                title=user_input.get("name", entry.title),
                data={
                    **entry.data,
                    CONF_TEMP_SENSORS: user_input.get(
                        CONF_TEMP_SENSORS, entry.data.get(CONF_TEMP_SENSORS, [])
                    ),
                    CONF_HVAC_MODES: user_input.get(
                        CONF_HVAC_MODES, entry.data.get(CONF_HVAC_MODES, HVAC_MODE_OPTION_BOTH)
                    ),
                    CONF_MIN_TEMP: float(
                        user_input.get(CONF_MIN_TEMP, entry.data.get(CONF_MIN_TEMP, DEFAULT_MIN_TEMP))
                    ),
                    CONF_MAX_TEMP: float(
                        user_input.get(CONF_MAX_TEMP, entry.data.get(CONF_MAX_TEMP, DEFAULT_MAX_TEMP))
                    ),
                    CONF_TARGET_TEMP_STEP: float(
                        user_input.get(CONF_TARGET_TEMP_STEP, entry.data.get(CONF_TARGET_TEMP_STEP, DEFAULT_TARGET_TEMP_STEP))
                    ),
                    CONF_LOG_LEVEL: user_input.get(
                        CONF_LOG_LEVEL, entry.data.get(CONF_LOG_LEVEL, DEFAULT_LOG_LEVEL)
                    ),
                    CONF_PRESET_HOME: user_input.get(
                        CONF_PRESET_HOME, entry.data.get(CONF_PRESET_HOME, DEFAULT_PRESET_HOME)
                    ),
                    CONF_PRESET_COMFORT: user_input.get(
                        CONF_PRESET_COMFORT,
                        entry.data.get(CONF_PRESET_COMFORT, DEFAULT_PRESET_COMFORT),
                    ),
                    CONF_PRESET_SLEEP: user_input.get(
                        CONF_PRESET_SLEEP, entry.data.get(CONF_PRESET_SLEEP, DEFAULT_PRESET_SLEEP)
                    ),
                    CONF_PRESET_AWAY: user_input.get(
                        CONF_PRESET_AWAY, entry.data.get(CONF_PRESET_AWAY, DEFAULT_PRESET_AWAY)
                    ),
                    CONF_PRESET_BOOST: user_input.get(
                        CONF_PRESET_BOOST, entry.data.get(CONF_PRESET_BOOST, DEFAULT_PRESET_BOOST)
                    ),
                },
            )

        suggested = {
            "name": entry.title,
            CONF_TEMP_SENSORS: entry.data.get(CONF_TEMP_SENSORS, []),
            CONF_HVAC_MODES: entry.data.get(CONF_HVAC_MODES, HVAC_MODE_OPTION_BOTH),
            CONF_MIN_TEMP: entry.data.get(CONF_MIN_TEMP, DEFAULT_MIN_TEMP),
            CONF_MAX_TEMP: entry.data.get(CONF_MAX_TEMP, DEFAULT_MAX_TEMP),
            CONF_TARGET_TEMP_STEP: str(entry.data.get(CONF_TARGET_TEMP_STEP, DEFAULT_TARGET_TEMP_STEP)),
            CONF_LOG_LEVEL: entry.data.get(CONF_LOG_LEVEL, DEFAULT_LOG_LEVEL),
            CONF_PRESET_HOME: entry.data.get(CONF_PRESET_HOME, DEFAULT_PRESET_HOME),
            CONF_PRESET_COMFORT: entry.data.get(CONF_PRESET_COMFORT, DEFAULT_PRESET_COMFORT),
            CONF_PRESET_SLEEP: entry.data.get(CONF_PRESET_SLEEP, DEFAULT_PRESET_SLEEP),
            CONF_PRESET_AWAY: entry.data.get(CONF_PRESET_AWAY, DEFAULT_PRESET_AWAY),
            CONF_PRESET_BOOST: entry.data.get(CONF_PRESET_BOOST, DEFAULT_PRESET_BOOST),
        }

        return self.async_show_form(
            step_id="reconfigure",
            data_schema=self.add_suggested_values_to_schema(THERMOSTAT_SCHEMA, suggested),
        )

    @classmethod
    def async_get_supported_subentry_types(
        cls, config_entry: config_entries.ConfigEntry
    ) -> dict[str, type[ConfigSubentryFlow]]:
        """Supported subentry types: Radiator and Cooler."""
        return {
            SUBENTRY_RADIATOR: RadiatorSubentryFlow,
            SUBENTRY_COOLER: CoolerSubentryFlow,
        }


class RadiatorSubentryFlow(ConfigSubentryFlow):
    """Add or reconfigure a radiator actuator inside a thermostat."""

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        if user_input is not None:
            return self.async_create_entry(
                title=user_input["name"],
                data={
                    "entry_type": ENTRY_TYPE_RADIATOR,
                    CONF_PHYSICAL_TRVS: user_input[CONF_PHYSICAL_TRVS],
                    CONF_POSITION_SENSOR: user_input[CONF_POSITION_SENSOR],
                    "max_position": user_input.get("max_position", DEFAULT_MAX_POSITION),
                    "deadband": user_input.get("deadband", DEFAULT_DEADBAND),
                    "step": user_input.get("step", DEFAULT_STEP),
                    "hold_off": user_input.get("hold_off", DEFAULT_HOLD_OFF),
                    "debounce": user_input.get("debounce", DEFAULT_DEBOUNCE),
                    CONF_LOG_LEVEL: user_input.get(CONF_LOG_LEVEL, DEFAULT_LOG_LEVEL),
                },
            )

        return self.async_show_form(
            step_id="user",
            data_schema=RADIATOR_SCHEMA,
        )

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        subentry = self._get_reconfigure_subentry()

        if user_input is not None:
            return self.async_update_and_abort(
                self._get_entry(),
                subentry,
                title=user_input.get("name", subentry.title),
                data={
                    **subentry.data,
                    "name": user_input.get("name", subentry.data.get("name", subentry.title)),
                    CONF_PHYSICAL_TRVS: user_input.get(
                        CONF_PHYSICAL_TRVS, subentry.data.get(CONF_PHYSICAL_TRVS)
                    ),
                    CONF_POSITION_SENSOR: user_input.get(
                        CONF_POSITION_SENSOR, subentry.data.get(CONF_POSITION_SENSOR)
                    ),
                    "max_position": user_input.get(
                        "max_position", subentry.data.get("max_position", DEFAULT_MAX_POSITION)
                    ),
                    "deadband": user_input.get(
                        "deadband", subentry.data.get("deadband", DEFAULT_DEADBAND)
                    ),
                    "step": user_input.get(
                        "step", subentry.data.get("step", DEFAULT_STEP)
                    ),
                    "hold_off": user_input.get(
                        "hold_off", subentry.data.get("hold_off", DEFAULT_HOLD_OFF)
                    ),
                    "debounce": user_input.get(
                        "debounce", subentry.data.get("debounce", DEFAULT_DEBOUNCE)
                    ),
                    CONF_LOG_LEVEL: user_input.get(
                        CONF_LOG_LEVEL, subentry.data.get(CONF_LOG_LEVEL, DEFAULT_LOG_LEVEL)
                    ),
                },
            )

        suggested = {
            "name": subentry.title,
            CONF_PHYSICAL_TRVS: subentry.data.get(CONF_PHYSICAL_TRVS),
            CONF_POSITION_SENSOR: subentry.data.get(CONF_POSITION_SENSOR),
            "max_position": subentry.data.get("max_position", DEFAULT_MAX_POSITION),
            "deadband": subentry.data.get("deadband", DEFAULT_DEADBAND),
            "step": subentry.data.get("step", DEFAULT_STEP),
            "hold_off": subentry.data.get("hold_off", DEFAULT_HOLD_OFF),
            "debounce": subentry.data.get("debounce", DEFAULT_DEBOUNCE),
            CONF_LOG_LEVEL: subentry.data.get(CONF_LOG_LEVEL, DEFAULT_LOG_LEVEL),
        }

        return self.async_show_form(
            step_id="reconfigure",
            data_schema=self.add_suggested_values_to_schema(RADIATOR_SCHEMA, suggested),
        )


class CoolerSubentryFlow(ConfigSubentryFlow):
    """Add or reconfigure a cooler PWM actuator inside a thermostat."""

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        if user_input is not None:
            return self.async_create_entry(
                title=user_input["name"],
                data={
                    "entry_type": ENTRY_TYPE_COOLER,
                    CONF_ACTUATOR_ENTITY: user_input[CONF_ACTUATOR_ENTITY],
                    CONF_MIN_SPEED: user_input.get(CONF_MIN_SPEED, DEFAULT_MIN_SPEED),
                    CONF_MAX_SPEED: user_input.get(CONF_MAX_SPEED, DEFAULT_MAX_SPEED),
                    "hold_off": user_input.get("hold_off", DEFAULT_COOLER_HOLD_OFF),
                    "deadband": user_input.get("deadband", DEFAULT_COOLER_DEADBAND),
                    CONF_LOG_LEVEL: user_input.get(CONF_LOG_LEVEL, DEFAULT_LOG_LEVEL),
                },
            )

        return self.async_show_form(
            step_id="user",
            data_schema=COOLER_SCHEMA,
        )

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        subentry = self._get_reconfigure_subentry()

        if user_input is not None:
            return self.async_update_and_abort(
                self._get_entry(),
                subentry,
                title=user_input.get("name", subentry.title),
                data={
                    **subentry.data,
                    "name": user_input.get("name", subentry.data.get("name", subentry.title)),
                    CONF_ACTUATOR_ENTITY: user_input.get(
                        CONF_ACTUATOR_ENTITY, subentry.data.get(CONF_ACTUATOR_ENTITY)
                    ),
                    CONF_MIN_SPEED: user_input.get(
                        CONF_MIN_SPEED, subentry.data.get(CONF_MIN_SPEED, DEFAULT_MIN_SPEED)
                    ),
                    CONF_MAX_SPEED: user_input.get(
                        CONF_MAX_SPEED, subentry.data.get(CONF_MAX_SPEED, DEFAULT_MAX_SPEED)
                    ),
                    "hold_off": user_input.get(
                        "hold_off", subentry.data.get("hold_off", DEFAULT_COOLER_HOLD_OFF)
                    ),
                    "deadband": user_input.get(
                        "deadband", subentry.data.get("deadband", DEFAULT_COOLER_DEADBAND)
                    ),
                    CONF_LOG_LEVEL: user_input.get(
                        CONF_LOG_LEVEL, subentry.data.get(CONF_LOG_LEVEL, DEFAULT_LOG_LEVEL)
                    ),
                },
            )

        suggested = {
            "name": subentry.title,
            CONF_ACTUATOR_ENTITY: subentry.data.get(CONF_ACTUATOR_ENTITY),
            CONF_MIN_SPEED: subentry.data.get(CONF_MIN_SPEED, DEFAULT_MIN_SPEED),
            CONF_MAX_SPEED: subentry.data.get(CONF_MAX_SPEED, DEFAULT_MAX_SPEED),
            "hold_off": subentry.data.get("hold_off", DEFAULT_COOLER_HOLD_OFF),
            "deadband": subentry.data.get("deadband", DEFAULT_COOLER_DEADBAND),
            CONF_LOG_LEVEL: subentry.data.get(CONF_LOG_LEVEL, DEFAULT_LOG_LEVEL),
        }

        return self.async_show_form(
            step_id="reconfigure",
            data_schema=self.add_suggested_values_to_schema(COOLER_SCHEMA, suggested),
        )