"""Constantes de l'intégration Livebox TV NG."""
from __future__ import annotations

from datetime import timedelta
from enum import StrEnum

DOMAIN = "liveboxtv_ng"

# Configuration
CONF_UPNP_PORT = "upnp_port"

DEFAULT_PORT = 8080
DEFAULT_UPNP_PORT = 42300
DEFAULT_NAME = "Livebox TV UHD"

# Interrogation du décodeur
SCAN_INTERVAL = timedelta(seconds=10)
HTTP_TIMEOUT = 5


class Operation(StrEnum):
    """Valeurs du paramètre `operation` de l'API remoteControl."""

    KEY = "01"
    TUNE = "09"
    STATUS = "10"


# activeStandbyState vaut "0" quand le décodeur est allumé, "1" en veille
STANDBY_ON = "0"

# UPnP (MediaRenderer sur :42300), relevé sur WHD94 SoftAtHome
UPNP_AVTRANSPORT = "urn:schemas-upnp-org:service:AVTransport:1"
UPNP_RENDERING = "urn:schemas-upnp-org:service:RenderingControl:1"

# Le décodeur attend les codes de touches du noyau Linux :
# include/uapi/linux/input-event-codes.h (nom KEY_* en commentaire).
KEYS: dict[str, int] = {
    # navigation
    "UP": 103,  # KEY_UP
    "LEFT": 105,  # KEY_LEFT
    "RIGHT": 106,  # KEY_RIGHT
    "DOWN": 108,  # KEY_DOWN
    "OK": 352,  # KEY_OK
    "BACK": 158,  # KEY_BACK
    "MENU": 139,  # KEY_MENU
    "GUIDE": 365,  # KEY_EPG
    "VOD": 393,  # KEY_VIDEO
    # alimentation et son
    "POWER": 116,  # KEY_POWER
    "MUTE": 113,  # KEY_MUTE
    "VOL-": 114,  # KEY_VOLUMEDOWN
    "VOL+": 115,  # KEY_VOLUMEUP
    # chaînes
    "CH+": 402,  # KEY_CHANNELUP
    "CH-": 403,  # KEY_CHANNELDOWN
    # lecture
    "PLAY/PAUSE": 164,  # KEY_PLAYPAUSE
    "FFWD": 159,  # KEY_FORWARD
    "FBWD": 168,  # KEY_REWIND
    "REC": 167,  # KEY_RECORD
}
# KEY_NUMERIC_0 à KEY_NUMERIC_9 se suivent à partir de 0x200
KEYS |= {str(digit): 0x200 + digit for digit in range(10)}
