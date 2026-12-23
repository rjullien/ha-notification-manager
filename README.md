# Notification Manager for Home Assistant

[![HACS Badge](https://img.shields.io/badge/HACS-Custom-orange.svg)](https://github.com/custom-components/hacs)
[![GitHub Release](https://img.shields.io/github/release/rjullien/ha-notification-manager.svg)](https://github.com/rjullien/ha-notification-manager/releases)

A production-grade Home Assistant custom component for multi-channel notifications. Supports **Alexa TTS** (with automatic volume save/restore), **mobile push**, **Telegram**, and **WhatsApp** via [whatsmeow-bridge](https://github.com/tulir/whatsmeow).

---

## Features

| Channel | What it does |
|---------|-------------|
| 📱 **Phone (push)** | iOS/Android push via `notify.mobile_app_*` |
| 💬 **Telegram** | Direct message via `telegram_bot.send_message` |
| 🔊 **Alexa TTS** | Multi-room TTS with automatic volume save → set → restore |
| 🟢 **WhatsApp** | REST API calls to whatsmeow-bridge |
| 📡 **Status sensor** | `sensor.notification_manager_whatsapp_status` (polls every 5 min) |

---

## Requirements

- Home Assistant **2024.12+**
- [Alexa Media Player](https://github.com/custom-components/alexa_media_player) integration (for Alexa TTS)
- [Telegram Bot](https://www.home-assistant.io/integrations/telegram_bot/) integration (for Telegram)
- Mobile Companion App installed on target phones
- [whatsmeow-bridge](https://github.com/tulir/whatsmeow) running and accessible (for WhatsApp)

> Since v1.6.0 the `input_text.media_player_volumes` helper is **no longer needed** — volumes are kept in memory during the TTS cycle (the helper was written but never read back, and overflowed its 255-char limit beyond ~8 players).

---

## Installation

### Via HACS (recommended)

1. Open HACS → Integrations → ⋮ → Custom repositories
2. Add `https://github.com/rjullien/ha-notification-manager` as **Integration**
3. Search for "Notification Manager" and install
4. Restart Home Assistant

### Manual installation

1. Copy `custom_components/notification_manager/` into your HA `custom_components/` directory
2. Restart Home Assistant

---

## Configuration

1. Go to **Settings → Devices & Services → Add Integration**
2. Search for **Notification Manager**
3. Enter your whatsmeow-bridge URL and bearer token
4. **Verify TLS certificate** is enabled by default — disable it only if your bridge uses a self-signed certificate

> **No WhatsApp?** Leave the bridge URL empty. The default placeholder URL is also treated as unconfigured.

## Empreinte minimale / Minimal footprint

- With no effective Alexa players configured, no Alexa volume store or boot recovery is initialized, and Alexa notification cycles are not scheduled.
- An empty bridge URL disables the bridge-status sensor and its polling; WhatsApp requests are skipped with a warning, and any stale bridge sensor is removed from the entity registry. The default placeholder URL (`https://bridge.your-tailnet.ts.net`) is treated as empty.
- With no watchdog entities configured, no watchdog object or polling timers are created.

---

## Service: `notification_manager.notify`

### Parameters

| Field | Type | Default | Description |
|-------|------|---------|-------------|
| `message_tel` | string | `""` | Message for push/Telegram/WhatsApp |
| `message_alexa` | string | `""` | TTS message for Alexa (primary language) |
| `message_alexa_en` | string | `""` | TTS for English Echo (`alexa_en_target`, 3s delay). **Unused by the maintainer** — left as-is; candidate for later removal |
| `notification_tel` | string | `"all"` | Phone targets — person names (space-separated) or `"none"` |
| `notification_whatsapp` | string | `"none"` | WhatsApp targets — person names (space-separated) or `"none"` |
| `notification_alexa` | string | `""` | Alexa targets — keywords matched against entity IDs (space-separated) or `"aucun"` |
| `telegram_bot` | string | `"principal"` | Logical Telegram bot: `principal` (default) or `info`. See [Multiple Telegram bots](#multiple-telegram-bots) |

### Target resolution

**Phone/Telegram** (`notification_tel`):
- Space-separated **person names** (case-insensitive)
- `"all"` or empty → sends to default targets list
- `"none"` / `"aucun"` → skip
- Names are resolved against `PHONE_TARGETS` dict

**WhatsApp** (`notification_whatsapp`):
- Space-separated **person names** (case-insensitive)
- `"none"` / `"aucun"` / empty → skip
- Names are resolved against `WHATSAPP_CONTACTS` dict
- **Plain text only** — `parse_mode` is ignored for WhatsApp (Telegram-only)

**Photos** (`photo_path` / `photo_url`):
- Telegram only. If both are set, **`photo_path` wins** (`photo_url` ignored).

**Telegram bot** (`telegram_bot`):
- `"principal"` (default) — existing callers keep working without changes
- `"info"` — route via the optional Info bot; falls back to principal with a warning if Info is missing, disabled, or does not allowlist the recipient chat
- Watchdog / bridge self-alerts always use principal

**Alexa** (`notification_alexa`) — pattern matching:
- Space-separated **keywords** matched as substrings against `media_player.*` entity IDs
- Example: `"show"` → matches all entities containing "show" (e.g. `media_player.your_kitchen_echo_show`)
- Compound keywords with `_` / spaces (e.g. `"rene_show"`, `"show_11"`) require **every** part to appear in the entity_id
- Legacy aliases (`ALEXA_KEYWORD_ALIASES`) rewrite some values first — e.g. `"show_2"` → `"rene_show"`
- Empty → defaults to keyword `"show"` (Echo Show devices)
- `"aucun"` / `"none"` → skip
- Optional `ALEXA_KEYWORD_EXCLUDES`: drop specific entity_ids from a keyword **after** alias resolution. Keys must be the **post-alias** keyword (e.g. exclude under `"rene_show"` when callers use `"show_2"`; bare `"rene"` may also need an entry if substring match would hit the same device). A bedroom Show placeholder can stay out of broad `"show"` / `"rene_show"` while still matching `"show_11"`
- ⚠️ **No `"all"` keyword** — speakers span multiple locations, broadcasting everywhere is forbidden

> Site-specific player lists and exclude maps live in the private Home Assistant config repo (not in this public component). This repo documents the mechanism only — see `const_private.example.py` for placeholder shape.

An empty list saved in the UI falls back to `notification_manager_private.py`: to disable a channel, leave it undefined in the private file too.

> The algorithm is inherited from the original mamagetts automation: substring matching gives flexibility without maintaining a separate name→entity mapping.

---

## Usage examples

### Basic notification — all channels

```yaml
service: notification_manager.notify
data:
  message_tel: "The delivery has arrived"
  message_alexa: "Your delivery is here!"
  notification_tel: "all"
  notification_alexa: ""
```

### Specific person, push + WhatsApp

```yaml
service: notification_manager.notify
data:
  message_tel: "Your package is at the door"
  notification_tel: "John"
  notification_whatsapp: "John"
```

### Alexa announcement in specific rooms

```yaml
service: notification_manager.notify
data:
  message_alexa: "Dinner is ready!"
  notification_alexa: "kitchen bedroom"
  notification_tel: "none"
```

### Telegram via the Info bot

```yaml
service: notification_manager.notify
data:
  message_tel: "Heating signal degraded"
  notification_tel: "alice"
  telegram_bot: info
```

---

## Multiple Telegram bots

Home Assistant 2025.9+ / 2026.10 requires a `config_entry_id` (or notify `entity_id`) on `telegram_bot.send_*` when **more than one** `telegram_bot` config entry exists. Without it, sends fail with `Please specify at least 1 notify entity`.

Configure the mapping under **Settings → Devices & Services → Notification Manager → Configure** (options):

| Logical bot | Option field | Required |
|-------------|--------------|----------|
| `principal` | Principal Telegram bot | Yes when 2+ `telegram_bot` entries exist (auto-detected if only one) |
| `info` | Info Telegram bot | Optional |

Stored as `telegram_bots: {principal: <entry_id>, info: <entry_id>}` on the integration entry.

### Migration (two bots)

1. Install / update Notification Manager **1.12.0+**
2. Open the integration **options** and select the principal (and optional Info) `telegram_bot` entries
3. Re-enable the Info `telegram_bot` entry if it was disabled as a workaround
4. Callers that omit `telegram_bot` keep using principal; pass `telegram_bot: info` only where needed

---

## Sensor: `sensor.notification_manager_whatsapp_status`

| State | Meaning |
|-------|---------|
| `connected` | GoWA reports at least one device with state `logged_in` |
| `disconnected` | None of the devices is logged in, or the bridge request failed |
| `unknown` | Bridge not yet polled |

The sensor is created only when a bridge URL is configured and polls the GoWA `/devices` endpoint every **5 minutes**. Use in automations to alert when WhatsApp goes down.

---

## Alexa TTS — volume management

1. **Read** current volume from each target entity, cross-checked against a per-entity last-known-good cache
2. **Set** all targets to TTS volume (default `0.7`) — awaited *before* TTS so speech never starts at the old level
3. **Send** TTS via `notify.alexa_media`
4. **Wait** the maximum of the configured delay (default `8s`), a `2s` safety floor, and the estimated speech duration (~12 characters/s + 2 s; capped at 90 s)
5. **Restore** each player to its resting volume (retry once after 1s on failure)

Restoration is guaranteed on cancellation (including HA shutdown) and errors. A 2-second minimum post-TTS delay prevents restoring before speech has finished. Twenty seconds after restore, the integration checks once for a delayed Alexa Media volume update and corrects it only if the player is still at the TTS volume. This deferred check is skipped when the cycle is cancelled (HA shutdown) or the entry is unloading.

The full cycle is serialised behind a lock so overlapping `notify` calls cannot interleave. That alone is not enough: Alexa Media often leaves HA's `volume_level` stuck at the TTS level after restore returns, so the next *serialised* cycle would save TTS as the "original" and leave the speaker loud. The last-known-good cache (and treating "current == TTS volume" as suspicious when a resting volume is remembered) closes that gap. Resting volumes are persisted in Home Assistant's `.storage`; after startup, a player still at TTS volume after 60 seconds is restored automatically. Admins can also call `notification_manager.restore_alexa_volumes` for manual recovery. The English message (`message_alexa_en`) runs as an independent task with its own 3 s delay — it is never delayed by slow channels (e.g. WhatsApp retries).

---

## Customization

Edit `custom_components/notification_manager/const.py` to configure:

- `ALEXA_PLAYERS` — list of all Alexa `media_player.*` entity IDs
- `PHONE_TARGETS` — mobile app service names and Telegram chat IDs per person
- `WHATSAPP_CONTACTS` — WhatsApp JIDs per person
- `ALEXA_TTS_VOLUME` — TTS volume level (default `0.7`)
- `ALEXA_POST_TTS_DELAY` — wait after TTS before restoring volume (default `8s`)

---

## Entity Unavailable Watchdog

Since **v1.7.0**, Notification Manager includes a built-in watchdog that monitors entities and sends **Telegram alerts** when they stay `unavailable` too long.

### Two tiers

| Tier | Interval | Threshold | Use case |
|------|----------|-----------|----------|
| **Standard** | 60 min | 15 min | Alexa players, sensors, switches |
| **Critical** | 10 min | 5 min | Irrigation valves, safety devices |

The critical tier (v1.7.1) is designed for time-sensitive devices where a few minutes of undetected downtime can cause damage (e.g., irrigation valve stuck open).

### Configuration

Add to `/config/notification_manager_private.py`:

```python
# Standard tier — checked every 60 min, alert after 15 min unavailable
WATCHDOG_ENTITIES = [
    "media_player.your_kitchen_echo_show",
    "media_player.your_living_echo",
]

# Critical tier — checked every 10 min, alert after 5 min unavailable
WATCHDOG_CRITICAL_ENTITIES = [
    "valve.irrigation_valve_1",
    "valve.irrigation_valve_2",
]

# Telegram targets for alerts
WATCHDOG_TELEGRAM_CHAT_IDS = [123456789]
```

### Behavior

- **Opt-in**: if no private file exists or lists are empty, the watchdog does nothing (zero overhead)
- **Cooldown**: 6 hours between repeated alerts for the same entity
- **Auto-recovery**: logs when an entity comes back online
- **Private file location**: `/config/notification_manager_private.py` (survives HACS updates)
- Only `UPPERCASE` names are imported from the private file

### Tuning (optional overrides in private file)

```python
WATCHDOG_CHECK_INTERVAL_MINUTES = 60       # Standard tier interval
WATCHDOG_THRESHOLD_MINUTES = 15            # Standard tier threshold
WATCHDOG_CRITICAL_INTERVAL_MINUTES = 5     # Critical tier interval
WATCHDOG_CRITICAL_THRESHOLD_MINUTES = 5    # Critical tier threshold
WATCHDOG_COOLDOWN_HOURS = 6                # Hours between re-alerts
```

---

## Troubleshooting

| Issue | Fix |
|-------|-----|
| Service not available | Restart HA; check logs for `notification_manager` |
| Alexa TTS not working | Verify Alexa Media Player integration + entity IDs in `const.py` |
| WhatsApp not delivered | Check `sensor.notification_manager_whatsapp_status`; verify bridge URL/token |
| Telegram: `Please specify at least 1 notify entity` | Configure `telegram_bots.principal` (and `info` if used) in options — required with 2+ `telegram_bot` entries |
| Volume not restored | Resting volumes are persisted in `.storage`; a player still at TTS volume 60 s after HA starts is restored automatically. Admins can call `notification_manager.restore_alexa_volumes` for manual recovery. |

---

## Security notes

- **TLS verification is on by default** (v1.6.0). Disable it per-entry in the config flow only for self-signed bridge certificates.
- The diagnostic services `whatsapp_bridge_logs` and `whatsapp_bridge_restart` are **restricted to administrator users** (bridge logs may contain phone numbers and message contents).
- The status sensor no longer exposes the bridge URL as a state attribute.
- Tailscale MagicDNS hostnames are resolved **in-process** via `TAILSCALE_DNS_OVERRIDES` (see `const_private.example.py`) — `/etc/hosts` is never modified.
- Keep all personal data (names, chat IDs, JIDs, real Alexa entity lists / exclude maps) in `/config/notification_manager_private.py` on the HA host; never commit them here. Site-specific docs for those maps live in the private Home Assistant config repo, not in this public component.

---

## License

MIT — see [LICENSE](LICENSE)
