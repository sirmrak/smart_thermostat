"""Coordinator for Smart Thermostat."""
from __future__ import annotations

import logging
import time
from datetime import timedelta
from typing import Any

from homeassistant.config_entries import ConfigEntry, ConfigSubentry
from homeassistant.const import STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.helpers.event import (
    async_track_state_change_event,
    async_track_time_interval,
)

from .const import (
    DOMAIN,
    CONF_PHYSICAL_TRVS,
    CONF_POSITION_SENSOR,
    CONF_ACTUATOR_ENTITY,
    CONF_MIN_SPEED,
    CONF_MAX_SPEED,
    CONF_KP,
    CONF_KI,
    CONF_KD,
    CONF_MIN_MAX_ENTRY_ID,
    CONF_LOG_LEVEL,
    DEFAULT_KP,
    DEFAULT_KI,
    DEFAULT_KD,
    DEFAULT_D_FILTER,
    DEFAULT_DEADBAND,
    DEFAULT_STEP,
    DEFAULT_HOLD_OFF,
    DEFAULT_DEBOUNCE,
    DEFAULT_MAX_POSITION,
    DEFAULT_MIN_SPEED,
    DEFAULT_MAX_SPEED,
    DEFAULT_COOLER_HOLD_OFF,
    DEFAULT_COOLER_DEADBAND,
    DEFAULT_LOG_LEVEL,
    DEFAULT_ERROR_DEADBAND,
    ENTRY_TYPE_THERMOSTAT,
    ENTRY_TYPE_RADIATOR,
    ENTRY_TYPE_COOLER,
)
from .pid import PIDController
from .nudge import NudgeController
from .pwm import PWMController

_LOGGER = logging.getLogger(__name__)

PID_TICK_INTERVAL = timedelta(seconds=1)
ACTUATOR_TICK_INTERVAL = timedelta(seconds=2)


class SmartTrvCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """Coordinator for Room Thermostat, Radiator or Cooler."""

    def __init__(
        self,
        hass: HomeAssistant,
        entry: ConfigEntry,
        subentry: ConfigSubentry | None = None,
    ) -> None:
        self.entry = entry
        self.subentry = subentry
        self.subentry_id = subentry.subentry_id if subentry else None

        if subentry is None:
            self.entry_type = ENTRY_TYPE_THERMOSTAT
            self.name = entry.title
            cfg_data = entry.data
            coord_name = f"{DOMAIN}_{entry.entry_id}"
        else:
            self.entry_type = subentry.data.get("entry_type", ENTRY_TYPE_RADIATOR)
            self.name = subentry.title
            cfg_data = subentry.data
            coord_name = f"{DOMAIN}_{entry.entry_id}_{subentry.subentry_id}"

        super().__init__(hass, _LOGGER, name=coord_name, update_interval=None)

        self.log_level = cfg_data.get(CONF_LOG_LEVEL, DEFAULT_LOG_LEVEL)
        numeric_level = getattr(logging, self.log_level.upper(), logging.WARNING)
        logging.getLogger("custom_components.smart_thermostat").setLevel(numeric_level)
        _LOGGER.setLevel(numeric_level)

        # Состояния термостата (Контур 1)
        self.hvac_mode = "off"
        self.target_temperature = 20.0
        self.manual_mode = False
        self.manual_position = 0.0
        self.position = 0.0

        # Состояния радиатора (Контур 2)
        self.enabled = cfg_data.get("enabled", True)
        self.max_position = cfg_data.get("max_position", DEFAULT_MAX_POSITION)
        self.debounce = cfg_data.get("debounce", DEFAULT_DEBOUNCE)
        self.last_command_time = 0.0

        # Состояния кулера (PWM)
        self.last_sent_speed = 0.0

        self._last_pid_time = 0.0
        self._unsub_state_changes = None
        self._unsub_pid_timer = None
        self._unsub_actuator_timer = None
        self._min_max_entity_id: str | None = None

        # Инициализация контроллеров
        self.pid = PIDController(
            kp=cfg_data.get(CONF_KP, DEFAULT_KP),
            ki=cfg_data.get(CONF_KI, DEFAULT_KI),
            kd=cfg_data.get(CONF_KD, DEFAULT_KD),
            d_filter=cfg_data.get("d_filter", DEFAULT_D_FILTER),
            error_deadband=cfg_data.get("error_deadband", DEFAULT_ERROR_DEADBAND),
        )


        self.nudge = NudgeController(
            step=cfg_data.get("step", DEFAULT_STEP),
            deadband=cfg_data.get("deadband", DEFAULT_DEADBAND),
            hold_off=cfg_data.get("hold_off", DEFAULT_HOLD_OFF),
        )

        self.pwm = PWMController(
            min_speed=cfg_data.get(CONF_MIN_SPEED, DEFAULT_MIN_SPEED),
            max_speed=cfg_data.get(CONF_MAX_SPEED, DEFAULT_MAX_SPEED),
            hold_off=cfg_data.get("hold_off", DEFAULT_COOLER_HOLD_OFF),
            deadband=cfg_data.get("deadband", DEFAULT_COOLER_DEADBAND),
        )

        _LOGGER.debug("Coordinator initialized for %s (%s)", self.name, self.entry_type)

    async def async_setup(self) -> None:
        """Set up listeners and timers."""
        if self.entry_type == ENTRY_TYPE_THERMOSTAT:
            min_max_entry_id = self.entry.data.get(CONF_MIN_MAX_ENTRY_ID)
            if min_max_entry_id:
                ent_reg = er.async_get(self.hass)
                entities = er.async_entries_for_config_entry(ent_reg, min_max_entry_id)
                if entities:
                    self._min_max_entity_id = entities[0].entity_id
                    _LOGGER.debug("Thermostat %s bound to min_max: %s", self.name, self._min_max_entity_id)

            if self.hvac_mode != "off":
                self._start_pid_timer()
        elif self.entry_type == ENTRY_TYPE_RADIATOR:
            master_climate = self._get_master_climate_entity_id()
            trv_entity = self._get_trv_entity_id()
            pos_sensor = self.subentry.data.get(CONF_POSITION_SENSOR) if self.subentry else None

            tracked = []
            if master_climate:
                tracked.append(master_climate)
            if trv_entity:
                tracked.append(trv_entity)
            if pos_sensor:
                tracked.append(pos_sensor)

            if tracked:
                self.async_register_state_listener(tracked)

            if self.enabled:
                self._start_actuator_timer()
        elif self.entry_type == ENTRY_TYPE_COOLER:
            master_climate = self._get_master_climate_entity_id()
            actuator = self._get_actuator_entity_id()

            tracked = []
            if master_climate:
                tracked.append(master_climate)
            if actuator:
                tracked.append(actuator)

            if tracked:
                self.async_register_state_listener(tracked)

            if self.enabled:
                self._start_actuator_timer()

    async def async_teardown(self) -> None:
        """Teardown coordinator."""
        self._stop_pid_timer()
        self._stop_actuator_timer()
        if self._unsub_state_changes:
            self._unsub_state_changes()
            self._unsub_state_changes = None

    def _get_master_climate_entity_id(self) -> str | None:
        """Get entity_id of the parent thermostat climate."""
        ent_reg = er.async_get(self.hass)
        unique_id = f"{self.entry.entry_id}_climate"
        return ent_reg.async_get_entity_id("climate", DOMAIN, unique_id)

    def _get_trv_entity_id(self) -> str | None:
        """Get the physical TRV entity ID."""
        if not self.subentry:
            return None
        trvs = self.subentry.data.get(CONF_PHYSICAL_TRVS)
        if isinstance(trvs, list) and trvs:
            return trvs[0]
        if isinstance(trvs, str):
            return trvs
        return None

    def _get_actuator_entity_id(self) -> str | None:
        """Get cooler actuator entity ID."""
        if not self.subentry:
            return None
        return self.subentry.data.get(CONF_ACTUATOR_ENTITY)

    def update_runtime_params(self, key: str, value: Any) -> None:
        """Update runtime parameters on the fly without reloading."""
        if key == CONF_KP:
            self.pid.kp = value
        elif key == CONF_KI:
            self.pid.ki = value
        elif key == CONF_KD:
            self.pid.kd = value
        elif key == "d_filter":
            self.pid.d_filter = max(0.0, min(0.99, float(value)))
        elif key == "error_deadband":
            self.pid.error_deadband = value
        elif key == "deadband":
            self.nudge.deadband = float(value)
            self.pwm.deadband = float(value)
        elif key == "step":
            self.nudge.step = float(value)
        elif key == "hold_off":
            self.nudge.hold_off = int(value)
            self.pwm.hold_off = int(value)
        elif key == "debounce":
            self.debounce = int(value)
        elif key == "max_position":
            self.max_position = float(value)
            if self.entry_type == ENTRY_TYPE_RADIATOR and self.enabled:
                self.hass.async_create_task(self._check_and_execute_actuator())
        elif key == "min_speed":
            self.pwm.min_speed = float(value)
            if self.entry_type == ENTRY_TYPE_COOLER and self.enabled:
                self.hass.async_create_task(self._check_and_execute_actuator())
        elif key == "max_speed":
            self.pwm.max_speed = float(value)
            if self.entry_type == ENTRY_TYPE_COOLER and self.enabled:
                self.hass.async_create_task(self._check_and_execute_actuator())
        elif key == CONF_LOG_LEVEL:
            self.log_level = value
            num_level = getattr(logging, str(value).upper(), logging.WARNING)
            logging.getLogger("custom_components.smart_thermostat").setLevel(num_level)
            _LOGGER.setLevel(num_level)

        _LOGGER.debug("Runtime param updated: %s = %s for %s", key, value, self.name)

    # ------------------------------------------------------------------
    # ПИД-ТАЙМЕР ТЕРМОСТАТА (Контур 1)
    # ------------------------------------------------------------------
    def _start_pid_timer(self) -> None:
        if self._unsub_pid_timer is None:
            self._last_pid_time = time.monotonic()
            self._unsub_pid_timer = async_track_time_interval(
                self.hass, self._async_pid_tick, PID_TICK_INTERVAL
            )

    def _stop_pid_timer(self) -> None:
        if self._unsub_pid_timer is not None:
            self._unsub_pid_timer()
            self._unsub_pid_timer = None

    @callback
    def _async_pid_tick(self, _now) -> None:
        self.hass.async_create_task(self._run_pid_calculation())

    def _get_room_temperature(self) -> float:
        if self._min_max_entity_id:
            state = self.hass.states.get(self._min_max_entity_id)
            if state and state.state not in (STATE_UNAVAILABLE, STATE_UNKNOWN):
                try:
                    return float(state.state)
                except (ValueError, TypeError):
                    pass
        return 20.0

    async def _run_pid_calculation(self) -> None:
        if self.entry_type != ENTRY_TYPE_THERMOSTAT:
            return

        room_temp = self._get_room_temperature()

        if self.hvac_mode == "off":
            self.pid.reset()
            self.position = 0.0
            error = 0.0
        else:
            now = time.monotonic()
            dt = now - self._last_pid_time if self._last_pid_time > 0 else 1.0
            self._last_pid_time = now

            output = self.pid.compute(
                self.target_temperature,
                room_temp,
                dt,
                mode=self.hvac_mode,
            )
            self.position = max(0.0, min(100.0, output))
            error = (room_temp - self.target_temperature) if self.hvac_mode == "cool" else (self.target_temperature - room_temp)

            _LOGGER.debug(
                "PID [%s]: Target=%.1f°C, Room=%.2f°C, Err=%.2f, Out=%.1f%% (P=%.1f, I=%.1f, D=%.1f)",
                self.name, self.target_temperature, room_temp, error,
                self.position, self.pid.p_term, self.pid.i_term, self.pid.d_term
            )

        self.data = {
            "room_temp": room_temp,
            "target_temp": self.target_temperature,
            "position": self.position,
            "pid_output": self.position,
            "desired_position": self.position,
            "temperature_error": error,
            "p_term": self.pid.p_term,
            "i_term": self.pid.i_term,
            "d_term": self.pid.d_term,
        }
        self.async_set_updated_data(self.data)

    async def set_hvac_mode(self, mode: str) -> None:
        self.hvac_mode = mode
        if mode == "off":
            self._stop_pid_timer()
            self.pid.reset()
            self.position = 0.0
            self.data = {
                "room_temp": self._get_room_temperature(),
                "target_temp": self.target_temperature,
                "position": 0.0,
                "pid_output": 0.0,
                "desired_position": 0.0,
                "temperature_error": 0.0,
                "p_term": 0.0,
                "i_term": 0.0,
                "d_term": 0.0,
            }
            self.async_set_updated_data(self.data)
            _LOGGER.info("Thermostat %s turned OFF: PID reset, position=0.0", self.name)
        else:
            self._start_pid_timer()
            await self._run_pid_calculation()
            _LOGGER.info("Thermostat %s turned ON (mode=%s)", self.name, mode)

    async def set_target_temperature(self, temperature: float) -> None:
        self.target_temperature = temperature
        await self._run_pid_calculation()

    def set_manual_mode(self, enabled: bool) -> None:
        self.manual_mode = enabled
        if enabled:
            self.manual_position = self.position
            self.pid.set_mode(auto=False, manual_output=self.manual_position)
            _LOGGER.info("Manual mode ON for %s: position=%.1f%%", self.name, self.manual_position)
        else:
            # Безударный переход зафиксирует manual_output в первом же тике compute()
            self.pid.set_mode(auto=True, manual_output=self.manual_position)
            self._last_pid_time = time.monotonic()
            _LOGGER.info("Manual mode OFF for %s: engaging true bumpless transfer from %.1f%%", self.name, self.manual_position)

        self.hass.async_create_task(self._run_pid_calculation())

    def set_manual_position(self, value: float) -> None:
        self.manual_position = value
        if self.manual_mode:
            self.pid.manual_output = value
            self.position = value
            self.hass.async_create_task(self._run_pid_calculation())

    async def restore_state(self, hvac_mode: str, target_temperature: float) -> None:
        self.hvac_mode = hvac_mode
        self.target_temperature = target_temperature

        if self.entry_type == ENTRY_TYPE_THERMOSTAT:
            if self.hvac_mode != "off":
                self._start_pid_timer()
            await self._run_pid_calculation()

    # ------------------------------------------------------------------
    # АВТОНОМНЫЙ ЦИКЛ ИСПОЛНИТЕЛЕЙ (Радиатор / Кулер)
    # ------------------------------------------------------------------
    def set_enabled(self, enabled: bool) -> None:
        self.enabled = enabled
        _LOGGER.info("%s %s %s", self.entry_type.capitalize(), self.name, "ENABLED" if enabled else "DISABLED")

        if self.subentry:
            new_data = {**self.subentry.data, "enabled": enabled}
            self.hass.config_entries.async_update_subentry(
                self.entry, self.subentry, data=new_data
            )

        if enabled:
            self._start_actuator_timer()
            self.hass.async_create_task(self._check_and_execute_actuator())
        else:
            self._stop_actuator_timer()
            if self.entry_type == ENTRY_TYPE_RADIATOR:
                self.hass.async_create_task(self._turn_off_physical_trv())
            elif self.entry_type == ENTRY_TYPE_COOLER:
                self.hass.async_create_task(self._turn_off_cooler())

    async def _turn_off_physical_trv(self) -> None:
        trv_id = self._get_trv_entity_id()
        if not trv_id:
            return

        _LOGGER.info("Turning OFF physical TRV %s (slave disabled)", trv_id)
        await self.hass.services.async_call(
            "climate",
            "set_hvac_mode",
            {"hvac_mode": "off"},
            target={"entity_id": trv_id},
        )

        if self.data:
            self.data["is_actuating"] = False
            self.async_set_updated_data(self.data)

    async def _turn_off_cooler(self) -> None:
        actuator_id = self._get_actuator_entity_id()
        if not actuator_id:
            return

        domain = actuator_id.split(".")[0]
        service = "turn_off" if domain in ("light", "fan", "switch") else None

        _LOGGER.info("Turning OFF cooler actuator %s", actuator_id)
        if service:
            await self.hass.services.async_call(
                domain,
                service,
                {},
                target={"entity_id": actuator_id},
            )
        self.last_sent_speed = 0.0
        if self.data:
            self.data["current_position"] = 0.0
            self.data["effective_target_position"] = 0.0
            self.data["is_actuating"] = False
            self.async_set_updated_data(self.data)

    def _start_actuator_timer(self) -> None:
        if self._unsub_actuator_timer is None:
            self._unsub_actuator_timer = async_track_time_interval(
                self.hass, self._async_actuator_tick, ACTUATOR_TICK_INTERVAL
            )

    def _stop_actuator_timer(self) -> None:
        if self._unsub_actuator_timer is not None:
            self._unsub_actuator_timer()
            self._unsub_actuator_timer = None

    @callback
    def _async_actuator_tick(self, _now) -> None:
        self.hass.async_create_task(self._check_and_execute_actuator())

    async def _check_and_execute_actuator(self) -> None:
        if not self.enabled:
            return
        if self.entry_type == ENTRY_TYPE_RADIATOR:
            await self._execute_nudge()
            updated = await self._update_radiator()
        else:
            await self._execute_cooler()
            updated = await self._update_cooler()
        self.async_set_updated_data(updated)

    async def _async_update_data(self) -> dict[str, Any]:
        """Fetch data."""
        if self.entry_type == ENTRY_TYPE_THERMOSTAT:
            return self.data or {}
        if self.entry_type == ENTRY_TYPE_RADIATOR:
            return await self._update_radiator()
        return await self._update_cooler()

    # ------------------------------------------------------------------
    # РАДИАТОР (NUDGE)
    # ------------------------------------------------------------------
    def _get_trv_position(self) -> float:
        if self.subentry:
            position_sensor = self.subentry.data.get(CONF_POSITION_SENSOR)
            if position_sensor:
                state = self.hass.states.get(position_sensor)
                if state and state.state not in (STATE_UNAVAILABLE, STATE_UNKNOWN):
                    try:
                        return float(state.state)
                    except (ValueError, TypeError):
                        pass

        trv_id = self._get_trv_entity_id()
        if trv_id:
            state = self.hass.states.get(trv_id)
            if state:
                return float(state.attributes.get("current_position", 0.0))

        return 0.0

    async def _update_radiator(self) -> dict[str, Any]:
        master_climate = self._get_master_climate_entity_id()
        master_state = self.hass.states.get(master_climate) if master_climate else None
        master_mode = master_state.state if master_state else "off"

        if not self.enabled or master_mode == "off":
            effective_target = 0.0
        else:
            raw_pos = master_state.attributes.get("position") if master_state else None
            try:
                master_pos = float(raw_pos) if raw_pos is not None else 0.0
            except (ValueError, TypeError):
                master_pos = 0.0
            effective_target = round(master_pos * (self.max_position / 100.0), 1)

        trv_id = self._get_trv_entity_id()
        current_trv_temp = 20.0
        current_trv_target = 20.0

        if trv_id:
            trv_state = self.hass.states.get(trv_id)
            if trv_state and trv_state.state not in (STATE_UNAVAILABLE, STATE_UNKNOWN):
                raw_temp = trv_state.attributes.get("current_temperature")
                raw_target = trv_state.attributes.get("temperature")
                try:
                    if raw_temp is not None:
                        current_trv_temp = float(raw_temp)
                except (ValueError, TypeError):
                    pass
                try:
                    if raw_target is not None:
                        current_trv_target = float(raw_target)
                except (ValueError, TypeError):
                    pass

        current_pos = self._get_trv_position()
        current_offset = round(current_trv_target - current_trv_temp, 2)
        position_error = round(effective_target - current_pos, 1)

        is_actuating = self.enabled and (abs(position_error) > (self.nudge.deadband / 2.0))
        age = time.monotonic() - self.last_command_time if self.last_command_time > 0 else 0.0

        return {
            "master_mode": master_mode,
            "current_position": current_pos,
            "effective_target_position": effective_target,
            "position_error": position_error,
            "current_offset": current_offset,
            "is_actuating": is_actuating,
            "last_command_age": round(age, 1),
        }

    async def _execute_nudge(self) -> None:
        if not self.enabled:
            return

        trv_id = self._get_trv_entity_id()
        if not trv_id:
            return

        trv_state = self.hass.states.get(trv_id)
        if not trv_state or trv_state.state in (STATE_UNAVAILABLE, STATE_UNKNOWN):
            return

        raw_temp = trv_state.attributes.get("current_temperature")
        raw_target = trv_state.attributes.get("temperature")
        raw_min = trv_state.attributes.get("min_temp")
        raw_max = trv_state.attributes.get("max_temp")

        if raw_temp is None or raw_target is None:
            return

        try:
            current_trv_temp = float(raw_temp)
            current_trv_target = float(raw_target)
            min_temp = float(raw_min) if raw_min is not None else 5.0
            max_temp = float(raw_max) if raw_max is not None else 35.0
        except (ValueError, TypeError):
            return

        master_climate = self._get_master_climate_entity_id()
        master_state = self.hass.states.get(master_climate) if master_climate else None
        master_mode = master_state.state if master_state else "off"

        target_pos = 0.0
        if master_mode != "off" and master_state:
            raw_pos = master_state.attributes.get("position")
            try:
                master_pos = float(raw_pos) if raw_pos is not None else 0.0
                target_pos = round(master_pos * (self.max_position / 100.0), 1)
            except (ValueError, TypeError):
                target_pos = 0.0

        current_pos = self._get_trv_position()
        now = time.monotonic()

        result = self.nudge.calculate_nudge(
            target_position=target_pos,
            current_position=current_pos,
            current_trv_temp=current_trv_temp,
            current_trv_target=current_trv_target,
            now=now,
            last_command_time=self.last_command_time,
            master_mode=master_mode,
            min_temp=min_temp,
            max_temp=max_temp,
        )

        if not result.should_send_command:
            return

        _LOGGER.info(
            "Nudge command for %s: Target=%.1f°C (TRV Temp=%.1f, TRV Target=%.1f, Offset: %.2f -> %.2f, Pos Error: %.1f%%)",
            trv_id, result.new_target, current_trv_temp, current_trv_target,
            result.current_offset, result.new_offset, result.position_error
        )

        service_data: dict[str, Any] = {"temperature": result.new_target}
        if result.hvac_mode:
            service_data["hvac_mode"] = result.hvac_mode

        await self.hass.services.async_call(
            "climate",
            "set_temperature",
            service_data,
            target={"entity_id": trv_id},
        )
        self.last_command_time = now

    # ------------------------------------------------------------------
    # КУЛЕР / ВЕНТИЛЯТОР (PWM)
    # ------------------------------------------------------------------
    async def _update_cooler(self) -> dict[str, Any]:
        master_climate = self._get_master_climate_entity_id()
        master_state = self.hass.states.get(master_climate) if master_climate else None
        master_mode = master_state.state if master_state else "off"

        pid_output = float(master_state.attributes.get("position", 0.0)) if master_state and master_mode != "off" else 0.0

        target_speed = 0.0
        if pid_output > 0.0 and self.enabled:
            speed_range = self.pwm.max_speed - self.pwm.min_speed
            target_speed = round(self.pwm.min_speed + (pid_output / 100.0) * speed_range, 1)

        age = time.monotonic() - self.last_command_time if self.last_command_time > 0 else 0.0
        is_actuating = self.enabled and abs(target_speed - self.last_sent_speed) > (self.pwm.deadband / 2.0)

        return {
            "master_mode": master_mode,
            "current_position": self.last_sent_speed,
            "effective_target_position": target_speed,
            "position_error": round(target_speed - self.last_sent_speed, 1),
            "current_offset": 0.0,
            "is_actuating": is_actuating,
            "last_command_age": round(age, 1),
        }

    async def _execute_cooler(self) -> None:
        if not self.enabled:
            return

        actuator_id = self._get_actuator_entity_id()
        if not actuator_id:
            return

        master_climate = self._get_master_climate_entity_id()
        master_state = self.hass.states.get(master_climate) if master_climate else None
        master_mode = master_state.state if master_state else "off"

        pid_output = float(master_state.attributes.get("position", 0.0)) if master_state else 0.0
        now = time.monotonic()

        result = self.pwm.calculate_pwm(
            pid_output=pid_output,
            last_sent_speed=self.last_sent_speed,
            now=now,
            last_command_time=self.last_command_time,
            master_mode=master_mode,
        )

        if not result.should_send_command:
            return

        domain = actuator_id.split(".")[0]

        if result.turn_off:
            _LOGGER.info("Cooler %s: turning OFF (PID output=0)", actuator_id)
            if domain in ("light", "fan", "switch"):
                await self.hass.services.async_call(
                    domain, "turn_off", {}, target={"entity_id": actuator_id}
                )
            elif domain == "number":
                await self.hass.services.async_call(
                    "number", "set_value", {"value": 0.0}, target={"entity_id": actuator_id}
                )
            self.last_sent_speed = 0.0
            self.last_command_time = now
            return

        _LOGGER.info(
            "Cooler %s: setting speed to %.1f%% (PID: %.1f%%)",
            actuator_id, result.speed_percent, pid_output
        )

        if domain == "light":
            await self.hass.services.async_call(
                "light",
                "turn_on",
                {"brightness": result.brightness},
                target={"entity_id": actuator_id},
            )
        elif domain == "fan":
            await self.hass.services.async_call(
                "fan",
                "set_percentage",
                {"percentage": result.fan_percentage},
                target={"entity_id": actuator_id},
            )
        elif domain == "number":
            await self.hass.services.async_call(
                "number",
                "set_value",
                {"value": result.speed_percent},
                target={"entity_id": actuator_id},
            )

        self.last_sent_speed = result.speed_percent
        self.last_command_time = now

    @callback
    def async_register_state_listener(self, entity_ids: list[str]) -> None:
        if self._unsub_state_changes:
            self._unsub_state_changes()

        @callback
        def _handle_state_change(event) -> None:
            if not self.enabled:
                return
            self.hass.async_create_task(self._check_and_execute_actuator())

        self._unsub_state_changes = async_track_state_change_event(
            self.hass, entity_ids, _handle_state_change
        )