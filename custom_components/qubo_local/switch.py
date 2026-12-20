"""Switch platform for QUBO smart plugs."""
from __future__ import annotations

from typing import Any

from homeassistant.components.switch import SwitchEntity
from homeassistant.const import STATE_ON
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.restore_state import RestoreEntity

from . import protocol
from .device import QuboConfigEntry
from .entity import QuboEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: QuboConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the plug's switch."""
    async_add_entities([QuboSwitch(entry.runtime_data, "switch")])


class QuboSwitch(QuboEntity, SwitchEntity, RestoreEntity):
    """The plug's power relay.

    The plug reports its relay only when it changes, so after a restart the state is
    restored, and corrected to on if the plug's metering shows a load before the plug
    has reported its relay.
    """

    _attr_name = None  # Use the device name
    _attr_is_on = False
    services = (protocol.SERVICE_SWITCH, protocol.SERVICE_METERING)

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        # Whether the plug has reported its relay since setup; until then the state
        # is a guess that metering may correct
        self._relay_reported = False

    async def async_added_to_hass(self) -> None:
        if (last := await self.async_get_last_state()) is not None:
            self._attr_is_on = last.state == STATE_ON
        await super().async_added_to_hass()

    def _handle_values(self, service: str, values: dict[str, Any]) -> None:
        if service == protocol.SERVICE_SWITCH:
            if isinstance(power := values.get("power"), str):
                self._attr_is_on = power.lower() == "on"
                self._relay_reported = True
        # Metering values are merged across messages and may be stale, so they only
        # correct the state until the plug reports its relay
        elif not self._relay_reported and protocol.drawing_load(values):
            self._attr_is_on = True

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self.device.async_set(protocol.SERVICE_SWITCH, power="on")

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self.device.async_set(protocol.SERVICE_SWITCH, power="off")
