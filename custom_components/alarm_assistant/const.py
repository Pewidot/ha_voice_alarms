"""
Constants for the Alarm Assistant custom component.

This module defines configuration keys and domain names for alarm management.
"""

DOMAIN = "alarm_assistant"
ADDON_NAME = "Voice Alarm Assistant"

ALARM_API_NAME = "Alarm Management"

ALARM_PROMPT = """
You have access to alarm management tools to help users set, list, and delete alarms.
- When a user asks to set an alarm, use the set_alarm tool
- When a user asks what alarms are set, use the list_alarms tool
- When a user asks to delete or cancel an alarm, use the delete_alarm tool
- When a user asks to stop or dismiss a ringing alarm, use the stop_alarm tool
- When a user asks to snooze a ringing alarm, use the snooze_alarm tool
""".strip()

TIMER_PROMPT = """
You also have access to timer tools. Use them for every timer request, not
the built-in timer intents (HassStartTimer, HassCancelTimer, HassTimerStatus):
- When a user asks to set a timer, use the set_timer tool
- When a user asks what timers are running or how much time is left, use the list_timers tool
- When a user asks to cancel or stop a timer, use the cancel_timer tool
""".strip()

TARGET_PROMPT = (
    "{what} ring on the device the user is talking to. Only set the "
    "media_player argument when the user names another speaker."
)

# Configuration constants
CONF_ALARM_ENABLED = "alarm_enabled"
CONF_ALARM_SOUND = "alarm_sound"
CONF_ALARM_VOLUME = "alarm_volume"
CONF_VOLUME_MODE = "volume_mode"
CONF_MEDIA_PLAYER = "media_player_entity"
CONF_CUSTOM_SOUND_PATH = "custom_sound_path"

# Service defaults
SERVICE_DEFAULTS = {
    CONF_ALARM_VOLUME: 0.5,
    CONF_ALARM_SOUND: "default",
    CONF_MEDIA_PLAYER: None,
}

# Volume of the speaker an alarm or a timer rings on. The volume it had
# before the first ring is put back when the ringing stops.
VOLUME_MODE_FIXED = "fixed"
VOLUME_MODE_PROGRESSIVE = "progressive"
VOLUME_MODES = [VOLUME_MODE_FIXED, VOLUME_MODE_PROGRESSIVE]
DEFAULT_VOLUME_MODE = VOLUME_MODE_FIXED
VOLUME_RAMP_START = 0.3  # share of the maximum volume, progressive mode
VOLUME_RAMP_END = 1.0
VOLUME_RAMP_DURATION = 30  # seconds from VOLUME_RAMP_START to VOLUME_RAMP_END
VOLUME_RAMP_STEP = 2  # seconds between two volume steps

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

# Voice commands without an AI
CONF_VOICE_COMMANDS = "voice_commands"

# Timer constants
CONF_TIMER_ENABLED = "timer_enabled"
CONF_TIMER_SOUND = "timer_sound"

# Snooze settings
CONF_SNOOZE_DURATION = "snooze_duration"
DEFAULT_SNOOZE_DURATION = 9  # minutes

# Auto-dismiss settings
CONF_AUTO_DISMISS_DURATION = "auto_dismiss_duration"
DEFAULT_AUTO_DISMISS_DURATION = 10  # minutes

# Entities and events
SIGNAL_UPDATE = f"{DOMAIN}_update"
EVENT_ALARM_RINGING = f"{DOMAIN}_alarm_ringing"
EVENT_ALARM_STOPPED = f"{DOMAIN}_alarm_stopped"
EVENT_TIMER_FINISHED = f"{DOMAIN}_timer_finished"
WEEKDAYS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]

# Ringing watchdog settings
RINGING_CHECK_INTERVAL = 2  # seconds between media player state checks
RINGING_RESTART_GRACE = 5  # seconds to wait before restarting interrupted playback

# LED ring control
CONF_LED_ENTITY = "led_entity"
CONF_LED_BRIGHTNESS = "led_brightness"  # percent
CONF_ALARM_LED = "alarm_led"
CONF_ALARM_LED_MODE = "alarm_led_mode"
CONF_LED_COLOR = "led_alarm_color"  # key kept from older versions
CONF_TIMER_LED = "timer_led"
CONF_TIMER_LED_MODE = "timer_led_mode"
CONF_TIMER_LED_COLOR = "led_timer_color"
CONF_TIMER_LED_DURATION = "timer_led_duration"  # seconds

LED_MODES = ["solid", "blink", "pulse"]
DEFAULT_LED_MODE = "solid"
DEFAULT_LED_BRIGHTNESS = 100
DEFAULT_LED_COLOR = [255, 0, 0]  # Red
DEFAULT_TIMER_LED_COLOR = [255, 140, 0]  # Orange
DEFAULT_TIMER_LED_DURATION = 30
LED_BLINK_INTERVAL = 0.8  # seconds on, then the same off
LED_PULSE_INTERVAL = 1.5  # seconds per fade
LED_PULSE_LOW = 0.1  # share of the brightness at the bottom of a pulse
