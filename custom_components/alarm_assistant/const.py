"""
Constants for the Alarm Assistant custom component.

This module defines configuration keys and domain names for alarm management.
"""

DOMAIN = "alarm_assistant"
ADDON_NAME = "Voice Alarm Assistant"

ALARM_API_NAME = "Alarm Management"

ALARM_SERVICES_PROMPT = """
You have access to alarm management tools to help users set, list, and delete alarms.
- When a user asks to set an alarm, use the set_alarm tool
- When a user asks what alarms are set, use the list_alarms tool
- When a user asks to delete or cancel an alarm, use the delete_alarm tool
- When a user asks to stop or dismiss a ringing alarm, use the stop_alarm tool
- When a user asks to snooze a ringing alarm, use the snooze_alarm tool
You also have access to timer tools:
- When a user asks to set a timer, use the set_timer tool
- When a user asks what timers are running, use the list_timers tool
- When a user asks to cancel a timer, use the cancel_timer tool
- When a user asks to stop a timer, use the cancel_timer tool
When setting an alarm or timer, you can optionally specify a target media_player entity ID to play the sound on a specific device. If not specified, the globally configured default media player is used.
""".strip()

# Configuration constants
CONF_ALARM_ENABLED = "alarm_enabled"
CONF_ALARM_SOUND = "alarm_sound"
CONF_ALARM_VOLUME = "alarm_volume"
CONF_MEDIA_PLAYER = "media_player_entity"
CONF_CUSTOM_SOUND_PATH = "custom_sound_path"

# Service defaults
SERVICE_DEFAULTS = {
    CONF_ALARM_VOLUME: 0.5,
    CONF_ALARM_SOUND: "default",
    CONF_MEDIA_PLAYER: None,
}

# Alarm sound options
ALARM_SOUNDS = [
    "default",
    "gentle",
    "beep",
    "chime",
    "bell",
    "custom",
]

# The built-in sounds ship with the integration and are served by Home
# Assistant at SOUNDS_URL_PATH, so no files have to be copied to /config/www.
SOUNDS_URL_PATH = f"/{DOMAIN}/sounds"
SOUND_FILES = {
    "default": "default.mp3",
    "gentle": "gentle.mp3",
    "beep": "beep.mp3",
    "chime": "chime.mp3",
    "bell": "bell.mp3",
}
LEGACY_CUSTOM_SOUND = "/local/alarm_sounds/custom.mp3"

# Timer constants
CONF_TIMER_ENABLED = "timer_enabled"
CONF_TIMER_SOUND = "timer_sound"

# Snooze settings
CONF_SNOOZE_DURATION = "snooze_duration"
DEFAULT_SNOOZE_DURATION = 9  # minutes

# Auto-dismiss settings
CONF_AUTO_DISMISS_DURATION = "auto_dismiss_duration"
DEFAULT_AUTO_DISMISS_DURATION = 10  # minutes

# Ringing watchdog settings
RINGING_CHECK_INTERVAL = 2  # seconds between media player state checks
RINGING_RESTART_GRACE = 5  # seconds to wait before restarting interrupted playback

# LED ring control
CONF_LED_ENTITY = "led_entity"
CONF_LED_COLOR = "led_alarm_color"
DEFAULT_LED_COLOR = [255, 0, 0]  # Red
