"""Coordinator for Notification Manager — polls the WhatsApp bridge health."""
from __future__ import annotations

import logging
from datetime import timedelta

import aiohttp

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .const import (
    BRIDGE_HEALTH_ENDPOINT,
    BRIDGE_TIMEOUT,
    CONF_BRIDGE_TOKEN,
    DOMAIN,
    SENSOR_POLL_INTERVAL_MINUTES,
    SENSOR_STATE_CONNECTED,
    SENSOR_STATE_DISCONNECTED,
    SENSOR_STATE_UNKNOWN,
)
from .bridge_http import async_get_bridge_session
from .runtime import _bridge_headers, _entry_bridge_url, _entry_verify_ssl

_LOGGER = logging.getLogger(__name__)


class NotificationManagerCoordinator(DataUpdateCoordinator[str]):
    """Polls the WhatsApp bridge for a logged-in device every 5 minutes."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        """Initialise the coordinator."""
        self._bridge_url: str = _entry_bridge_url(entry)
        self._bridge_token: str = entry.data.get(CONF_BRIDGE_TOKEN, "")
        self._verify_ssl: bool = _entry_verify_ssl(entry)

        super().__init__(
            hass,
            _LOGGER,
            name=f"{DOMAIN}_whatsapp_status",
            update_interval=timedelta(minutes=SENSOR_POLL_INTERVAL_MINUTES),
        )

    @property
    def bridge_url(self) -> str:
        """Return the bridge URL (public accessor)."""
        return self._bridge_url

    async def _async_update_data(self) -> str:
        """Fetch bridge health status."""
        if not self._bridge_url:
            return SENSOR_STATE_UNKNOWN

        url = self._bridge_url.rstrip("/") + BRIDGE_HEALTH_ENDPOINT
        headers = _bridge_headers(self._bridge_token)

        # Tailscale MagicDNS hostnames are handled by the session's custom
        # resolver (bridge_http.py) — no /etc/hosts manipulation needed.
        session = async_get_bridge_session(self.hass, self._verify_ssl)

        try:
            async with session.get(
                url,
                headers=headers,
                timeout=aiohttp.ClientTimeout(total=BRIDGE_TIMEOUT),
            ) as resp:
                if resp.status != 200:
                    _LOGGER.debug(
                        "Bridge health returned HTTP %d → disconnected", resp.status
                    )
                    return SENSOR_STATE_DISCONNECTED
                try:
                    payload = await resp.json()
                except ValueError:
                    return SENSOR_STATE_DISCONNECTED
                results = payload.get("results") if isinstance(payload, dict) else None
                devices = results.get("data") if isinstance(results, dict) else results
                if isinstance(devices, list) and any(
                    isinstance(device, dict) and device.get("state") == "logged_in"
                    for device in devices
                ):
                    return SENSOR_STATE_CONNECTED
                return SENSOR_STATE_DISCONNECTED
        except (aiohttp.ClientError, TimeoutError):
            _LOGGER.debug("Bridge unreachable → disconnected")
            return SENSOR_STATE_DISCONNECTED
        except Exception as exc:  # noqa: BLE001
            raise UpdateFailed(f"Unexpected error polling bridge health: {exc}") from exc

    async def async_shutdown(self) -> None:
        """Cancel polling on unload."""
        await super().async_shutdown()
