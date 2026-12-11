"""PWM / Direct Speed Controller for Coolers and Fans."""
from __future__ import annotations

import logging
from dataclasses import dataclass

_LOGGER = logging.getLogger(__name__)


@dataclass
class PWMResult:
    """Result of PWM calculation."""
    should_send_command: bool
    turn_off: bool
    speed_percent: float
    brightness: int          # 0..255 (for light domain)
    fan_percentage: int      # 0..100 (for fan domain)


class PWMController:
    """Handles direct proportional PWM control for fans, coolers, and dimmers."""

    def __init__(
        self,
        min_speed: float = 20.0,
        max_speed: float = 100.0,
        hold_off: int = 5,
        deadband: float = 2.0,
    ) -> None:
        self.min_speed = min_speed
        self.max_speed = max_speed
        self.hold_off = hold_off
        self.deadband = deadband

    def calculate_pwm(
        self,
        pid_output: float,
        last_sent_speed: float,
        now: float,
        last_command_time: float,
        master_mode: str,
    ) -> PWMResult:
        """Calculate target speed and command requirements."""
        # 1. Если мастер выключен или ПИД выдал 0% — кулер полностью выключается
        if master_mode == "off" or pid_output <= 0.0:
            if last_sent_speed == 0.0:
                # Уже выключен, лишних команд не шлем
                return PWMResult(False, False, 0.0, 0, 0)
            return PWMResult(
                should_send_command=True,
                turn_off=True,
                speed_percent=0.0,
                brightness=0,
                fan_percentage=0,
            )

        # 2. Масштабируем выход ПИД (0..100%) в рабочий диапазон [min_speed .. max_speed]
        clamped_pid = max(0.0, min(100.0, pid_output))
        speed_range = self.max_speed - self.min_speed
        target_speed = self.min_speed + (clamped_pid / 100.0) * speed_range
        target_speed = round(target_speed, 1)

        # 3. Проверка зоны нечувствительности по скорости (deadband)
        speed_diff = abs(target_speed - last_sent_speed)
        if speed_diff < self.deadband:
            return PWMResult(False, False, target_speed, 0, 0)

        # 4. Проверка защитного интервала времени между командами (hold_off)
        # Если кулер только запускается (стоял на 0%), команду шлем немедленно без задержки!
        if last_sent_speed > 0.0 and (now - last_command_time < self.hold_off):
            return PWMResult(False, False, target_speed, 0, 0)

        # 5. Перевод в шкалы Home Assistant
        brightness = int(round((target_speed / 100.0) * 255))
        brightness = max(1, min(255, brightness))
        fan_percentage = int(round(target_speed))
        fan_percentage = max(1, min(100, fan_percentage))

        return PWMResult(
            should_send_command=True,
            turn_off=False,
            speed_percent=target_speed,
            brightness=brightness,
            fan_percentage=fan_percentage,
        )