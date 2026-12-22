"""Constants for the Lumenec integration."""

from __future__ import annotations

from datetime import timedelta
from typing import Final

DOMAIN: Final = "lumenec"
MANUFACTURER: Final = "Lumenec"
DEFAULT_PORT: Final = 80

# Fallback REST polling while the WebSocket push channel is down.
FALLBACK_POLL_INTERVAL: Final = timedelta(seconds=30)
# The device pings every 30 s; reconnect if nothing arrives for this long.
WS_RECEIVE_TIMEOUT: Final = 75
WS_RECONNECT_MIN: Final = 2
WS_RECONNECT_MAX: Final = 60
# Wait before reloading after the device reports a config change (it restarts).
CONFIG_CHANGED_RELOAD_DELAY: Final = 8
