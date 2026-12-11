"""Nudge step-control logic for Radiator actuators."""
from __future__ import annotations

import logging
from dataclasses import dataclass

_LOGGER = logging.getLogger(__name__)


@dataclass
class NudgeResult:
    """Result of nudge calculation."""
    should_send_command: bool
    new_target: float
    current_offset: float
    new_offset: float
    position_error: float
    hvac_mode: str | None = None


class NudgeController:
    """Handles step-wise offset nudging for a physical TRV."""

    def __init__(
        self,
        step: float = 0.5,
        deadband: float = 5.0,
        hold_off: int = 60,
    ) -> None:
        self.step = step
        self.deadband = deadband
        self.hold_off = hold_off

    def calculate_nudge(
        self,
        target_position: float,
        current_position: float,
        current_trv_temp: float,
        current_trv_target: float,
        now: float,
        last_command_time: float,
        master_mode: str,
        min_temp: float = 5.0,
        max_temp: float = 35.0,
    ) -> NudgeResult:
        """Calculate next temperature target for physical TRV."""
        current_offset = current_trv_target - current_trv_temp
        position_error = target_position - current_position

        # 1. Если мастер выключен (master_mode == "off") — держим текущую температуру TRV
        if master_mode == "off":
            target_offset_zero = round(current_trv_temp / self.step) * self.step
            target_offset_zero = max(min_temp, min(max_temp, target_offset_zero))

            if abs(current_trv_target - target_offset_zero) < 0.1:
                return NudgeResult(
                    should_send_command=False,
                    new_target=current_trv_target,
                    current_offset=current_offset,
                    new_offset=0.0,
                    position_error=position_error,
                )

            return NudgeResult(
                should_send_command=True,
                new_target=target_offset_zero,
                current_offset=current_offset,
                new_offset=0.0,
                position_error=position_error,
                hvac_mode=None,
            )

        # 2. Мастер включен (heat / cool / idle): режим всегда "auto"
        if abs(position_error) <= (self.deadband / 2.0):
            return NudgeResult(
                should_send_command=False,
                new_target=current_trv_target,
                current_offset=current_offset,
                new_offset=current_offset,
                position_error=position_error,
            )

        if now - last_command_time < self.hold_off:
            return NudgeResult(
                should_send_command=False,
                new_target=current_trv_target,
                current_offset=current_offset,
                new_offset=current_offset,
                position_error=position_error,
            )

        if position_error > (self.deadband / 2.0):
            desired_offset = self.step
        else:
            desired_offset = -self.step

        # Плавный реверс через нейтраль 0.0
        if desired_offset > current_offset:
            new_offset = current_offset + self.step
        elif desired_offset < current_offset:
            new_offset = current_offset - self.step
        else:
            new_offset = current_offset

        new_target = current_trv_temp + new_offset
        new_target = round(new_target / self.step) * self.step
        new_target = max(min_temp, min(max_temp, new_target))

        return NudgeResult(
            should_send_command=True,
            new_target=new_target,
            current_offset=current_offset,
            new_offset=new_offset,
            position_error=position_error,
            hvac_mode="auto",
        )