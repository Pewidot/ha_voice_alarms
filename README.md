# Voice Alarm Assistant

[![HACS Custom](https://img.shields.io/badge/HACS-Custom-41BDF5)](https://www.hacs.xyz/docs/faq/custom_repositories/)
[![Validate](https://github.com/Pewidot/ha_voice_alarms/actions/workflows/validate.yml/badge.svg)](https://github.com/Pewidot/ha_voice_alarms/actions/workflows/validate.yml)

[![Add to HACS](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=Pewidot&repository=ha_voice_alarms&category=integration)
[![Add integration](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=alarm_assistant)

Alarms and timers for Home Assistant voice assistants, with or without an AI. English, German, Spanish, French and Italian. Requires Home Assistant 2025.1 or newer.

- Set, list, delete, stop and snooze alarms by voice: once, in a few minutes, or on repeating days.
- Timers by voice that ring with the sound and LED ring of this integration, if you want them instead of Home Assistant's own timers.
- Say "Stop" while something rings to end it.
- Works with the plain Assist agent, no AI needed, and with AI agents such as OpenAI, Google Gemini or Ollama.
- Rings on the satellite you talked to and lights up its LED ring.
- Sensors, events and actions, so alarms show up on dashboards and can start automations.
- Five built-in sounds or your own file.
- A fixed volume or a progressive one, from 30 % up to 100 %. The speaker gets back the volume it had before once the ringing stops.

## Install

1. With [HACS](https://www.hacs.xyz/docs/use/) installed, click **Add to HACS** above and download **Voice Alarm Assistant**.
2. Restart Home Assistant.
3. Click **Add integration** above, or open **Settings → Devices & services → Add integration → Voice Alarm Assistant**.
4. Pick a **Default speaker**. Everything else can stay as it is and can be changed later under **Configure**.

Manual installation: copy `custom_components/alarm_assistant` into your Home Assistant `custom_components` directory, then follow steps 2–4. The sounds come with the integration, nothing has to be copied to `/config/www`.

### Updating from 1.0.0

- The sounds are now served by the integration itself. The folder `/config/www/alarm_sounds` is no longer needed. If you use the **Custom file** sound from `/config/www/alarm_sounds/custom.mp3`, keep that file or set **Custom sound file** in the options.
- Settings are grouped into sections now. Your existing settings are kept, timers stay on.
- Home Assistant 2025.1 or newer is required.

## Voice commands

### Without AI

Works right away with the **Home Assistant** (Assist) conversation agent. If your voice assistant uses an AI agent, turn on **Prefer handling commands locally** in its settings. These sentences are then answered locally, which is faster and costs no tokens. Everything else still goes to the AI.

| | English | Deutsch |
| --- | --- | --- |
| Set | "Set an alarm for 7:30 am" | "Stell einen Wecker für halb acht" |
| Repeat | "Wake me up every weekday at 6:45" | "Weck mich werktags um viertel vor sieben" |
| With a name | "Set an alarm for 6 am called gym" | "Stell einen Wecker um 6 Uhr namens Sport" |
| In a while | "Set an alarm in 20 minutes" | "Stell einen Wecker in einer halben Stunde" |
| Ask | "What alarms do I have?" / "When is my next alarm?" | "Welche Wecker habe ich?" / "Wann klingelt mein nächster Wecker?" |
| Delete | "Delete the alarm at 9 pm" / "Delete all alarms" | "Lösche den Wecker um 21 Uhr" / "Lösche alle Wecker" |
| Stop | "Stop the alarm" | "Wecker aus" |
| Snooze | "Snooze" / "Snooze for 5 minutes" | "Schlummern" / "Noch 5 Minuten" |
| While ringing | "Stop" | "Stopp" |
| Timer | "Set a timer for 10 minutes" / "Set a pasta timer for 9 minutes" | "Stell einen Timer auf 10 Minuten" / "Stell einen Pizza Timer auf 12 Minuten" |
| Time left | "How much time is left on the timer?" | "Wie lange läuft der Timer noch?" |
| Cancel timer | "Cancel the timer" / "Cancel the pasta timer" | "Timer abbrechen" / "Stopp den Pizza Timer" |

Spanish, French and Italian work the same way, for example "Pon una alarma a las siete y media", "Réveille-moi à 6 h 30 en semaine" or "Imposta una sveglia alle 7 e mezza".

- Times can be said the way you would say them: "7:30", "19 Uhr", "half past six", "viertel nach sieben", "las ocho menos cuarto", "huit heures et demie", "le sette e un quarto".
- Without am/pm the next matching time is used. The answer always reads the time back in a form speech output reads cleanly, for example "um 15 Uhr 28", "a las 15 y 28" or "à 15 h 28".
- A plain "Stop" only belongs to this integration while an alarm or timer rings. The rest of the time it goes to Home Assistant as usual, for example to pause music.
- Timer sentences are only used when **Timers** is on in the options. They then replace Home Assistant's own voice timers, so every timer rings on this integration.
- Durations can be said like "90 seconds", "1 hour and 20 minutes", "anderthalb Stunden" or "half an hour".
- Repeating days: every day, weekdays, weekends, single days ("every Monday and Friday") and ranges ("Monday to Friday").
- If something is unclear, the assistant says what it did not get instead of guessing, for example a time it did not understand or an alarm that does not exist.
- A one-off alarm on a given weekday ("on Friday at 7") is not possible yet. Use a repeating day or leave the day out.

These commands can be switched off under **Configure → Voice commands without AI**.

### With an AI

1. Open **Settings → Devices & services**, then the options of your AI conversation agent.
2. Under **Control Home Assistant**, select **Alarm Management** next to **Assist**.
3. Ask in your own words, for example "Wake me up tomorrow at 7 with the gentle sound".

The AI can also set alarms on a named speaker and use the timer tools if **Timers** is on in the options.

## Which speaker rings

1. A speaker named in the request (AI only).
2. The satellite you talked to, if it has a media player (Voice PE, ESPHome satellites and similar).
3. The **Default speaker** from the settings.

The LED ring follows the same rule: a satellite lights up its own ring, other speakers use the LED ring from the settings.

## Settings

Open **Settings → Devices & services → Voice Alarm Assistant → Configure**.

| Section | Settings |
| --- | --- |
| General | Alarms on/off, Timers on/off, Voice commands without AI, Default speaker |
| Alarms | Sound, snooze time, stop ringing after |
| Timers | Sound, how long a finished timer rings |
| Sound | Volume mode, volume, custom sound file |
| LED ring | LED entity, brightness, use for alarms and timers, color and effect (solid, blink, pulse) for each |

**Timers** are off for new setups because Home Assistant has its own voice timers. Turn them on if you want timers with the sounds and LED of this integration. Timer sentences such as "Set a timer for 5 minutes" then go to this integration instead of Home Assistant's timers. A finished timer rings until you say "Stop" or until **Timer rings for** has passed.

**Custom sound file** takes a path like `/local/sounds/wake.mp3` for a file in `/config/www/sounds`, or a full URL. It is used when the sound is set to **Custom file**.

**Volume mode** decides how loud the speaker is while an alarm rings or a timer ends. **Fixed** plays at the volume from the setting. **Progressive** starts at 30 % and rises to 100 % in about 30 seconds, so a timer next to you does not start at full blast and an alarm you sleep through gets louder. In both modes the speaker gets back the volume it had before the ringing started, so nothing stays loud afterwards. This needs the speaker to report its volume; speakers without volume control keep their own volume.

## Automations and dashboards

The integration adds a device with these entities:

| Entity | State | Attributes |
| --- | --- | --- |
| Next alarm | When the next alarm rings | All alarms with their next ring time |
| Next timer | When the next timer ends | All running timers |
| Alarm ringing | On while an alarm rings | Which alarms ring and where |

Events:

| Event | Data |
| --- | --- |
| `alarm_assistant_alarm_ringing` | `alarm_id`, `name`, `time`, `media_player`, `snoozed` |
| `alarm_assistant_alarm_stopped` | `alarm_id`, `name`, `reason` (`stopped`, `snoozed`, `auto_dismissed`, `deleted`, `unloaded`) |
| `alarm_assistant_timer_finished` | `timer_id`, `name`, `media_player` |

Actions: **Set alarm** (`alarm_assistant.set_alarm`), **Delete alarm**, **Stop alarm** and **Snooze alarm**. They work in scripts, automations and dashboard buttons.

Example: turn on the bedroom lights when an alarm starts ringing.

```yaml
triggers:
  - trigger: state
    entity_id: binary_sensor.voice_alarm_assistant_alarm_ringing
    to: "on"
actions:
  - action: light.turn_on
    target:
      area_id: bedroom
    data:
      brightness_pct: 100
```

The entity ID depends on your Home Assistant language. Pick the **Alarm ringing** entity in the automation editor to be sure.

## Troubleshooting

**No sound.** Speakers fetch the sound from Home Assistant, so a local URL must be set under **Settings → System → Network**. To test, play `http://<home-assistant>:8123/alarm_assistant/sounds/default.mp3` on the speaker.

**Sentences are not understood.** Check that your voice assistant uses the Assist agent, or an AI agent with **Prefer handling commands locally** on, and that **Voice commands without AI** is on.

**Timers clash with Home Assistant's own timers.** With **Timers** on, timer sentences go to this integration. To use Home Assistant's own timers again, turn **Timers** off in the options.

**"Stop" pauses the music instead of ending the alarm.** "Stop" is only taken over while something rings. Check that the alarm still shows as ringing (the **Alarm ringing** entity), and that **Voice commands without AI** is on.

**LED ring stays dark or does not change.** Test the light under **Developer tools → Actions** with `light.turn_on` and a color. Some satellite firmwares repaint the ring on their own.

Alarms are kept across restarts. Timers only live in memory and end when Home Assistant restarts.

[Report an issue](https://github.com/Pewidot/ha_voice_alarms/issues) with your Home Assistant version, speaker or satellite model and the log lines for `alarm_assistant` (**Settings → System → Logs**).
