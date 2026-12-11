"""PID Controller logic for Smart Thermostat."""
from __future__ import annotations

import logging
from .const import DEFAULT_ERROR_DEADBAND, DEFAULT_D_FILTER

_LOGGER = logging.getLogger(__name__)


class PIDController:
    """PID Controller with derivative-on-measurement, tunable low-pass filter, and guaranteed bumpless transfer."""

    def __init__(
        self,
        kp: float,
        ki: float,
        kd: float,
        d_filter: float = DEFAULT_D_FILTER,
        min_output: float = 0.0,
        max_output: float = 100.0,
        error_deadband: float = DEFAULT_ERROR_DEADBAND,
    ) -> None:
        self.kp = kp
        self.ki = ki
        self.kd = kd
        self.d_filter = max(0.0, min(0.99, d_filter))
        self.min_output = min_output
        self.max_output = max_output
        self.error_deadband = error_deadband

        self.auto_mode = True
        self.manual_output = 0.0

        self.integral = 0.0
        self.last_pv: float | None = None
        self.filtered_d = 0.0
        self._just_switched_to_auto = False

        # Diagnostic terms
        self.p_term = 0.0
        self.i_term = 0.0
        self.d_term = 0.0
        self.output = 0.0

    def set_mode(self, auto: bool, manual_output: float = 0.0) -> None:
        """Switch between auto and manual mode."""
        if self.auto_mode and not auto:
            # Переход в ручной режим: фиксируем выход
            self.manual_output = self._clamp(manual_output)
            self.p_term = 0.0
            self.i_term = 0.0
            self.d_term = 0.0
            self.output = self.manual_output
            self._just_switched_to_auto = False
        elif not self.auto_mode and auto:
            # Переход в автоматический режим: взводим флаг безударного выравнивания
            self._just_switched_to_auto = True

        self.auto_mode = auto

    def reset(self) -> None:
        """Reset integral, derivative filter, and all diagnostic terms."""
        self.integral = 0.0
        self.last_pv = None
        self.filtered_d = 0.0
        self._just_switched_to_auto = False
        self.p_term = 0.0
        self.i_term = 0.0
        self.d_term = 0.0
        self.output = 0.0

    def compute(self, setpoint: float, pv: float, dt: float, mode: str = "heat") -> float:
        """Calculate PID output."""
        if not self.auto_mode:
            self.p_term = 0.0
            self.i_term = 0.0
            self.d_term = 0.0
            self.output = self.manual_output
            return self.output

        if dt <= 0:
            dt = 1e-3

        # Ошибка регулирования
        if mode == "cool":
            error = pv - setpoint
        else:
            error = setpoint - pv

        # 1. Пропорциональная составляющая (P)
        p_term = self.kp * error

        # -------------------------------------------------------------
        # ИСТИННЫЙ БЕЗУДАРНЫЙ ПЕРЕХОД (Первый цикл после выхода из ручного)
        # -------------------------------------------------------------
        if self._just_switched_to_auto:
            self._just_switched_to_auto = False
            # Подбираем I так, чтобы P + I ровно равнялось manual_output
            needed_i = self.manual_output - p_term
            if self.ki > 0:
                self.integral = needed_i / self.ki
            else:
                self.integral = 0.0

            self.last_pv = pv
            self.filtered_d = 0.0
            self.p_term = p_term
            self.i_term = needed_i
            self.d_term = 0.0
            self.output = self._clamp(self.manual_output)
            return self.output

        # 2. Дифференциальная составляющая (D) по изменению процесса (dPV/dt)
        if self.last_pv is not None and dt > 0:
            delta_pv = pv - self.last_pv
            # Для heat: рост температуры замедляет нагрев (-delta_pv)
            # Для cool: рост температуры ускоряет охлаждение (+delta_pv)
            rate = (-delta_pv / dt) if mode != "cool" else (delta_pv / dt)
            raw_d = self.kd * rate

            # Фильтрация производной фильтром низких частот (d_filter)
            self.filtered_d = (self.d_filter * self.filtered_d) + ((1.0 - self.d_filter) * raw_d)
            d_term = self.filtered_d
        else:
            d_term = 0.0

        self.last_pv = pv

        # 3. Интегральная составляющая (I)
        if abs(error) < self.error_deadband:
            potential_integral = self.integral
        else:
            potential_integral = self.integral + error * dt

        i_term = self.ki * potential_integral

        # Суммарный выход регулятора
        output = p_term + i_term + d_term

        # Conditional anti-windup clamping
        if output < self.min_output:
            if error > 0:
                self.integral = potential_integral
            output = self.min_output
        elif output > self.max_output:
            if error < 0:
                self.integral = potential_integral
            output = self.max_output
        else:
            self.integral = potential_integral

        self.p_term = p_term
        self.i_term = self.ki * self.integral
        self.d_term = d_term
        self.output = output

        return output

    def _clamp(self, value: float) -> float:
        return max(self.min_output, min(self.max_output, value))