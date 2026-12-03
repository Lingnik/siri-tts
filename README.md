# siri-tts

Use the macOS **Siri voices** (System Settings › Accessibility › Read & Speak › "Voice 1–7") from the command line, writing audio files or playing them.

```
siri-tts -V 3 "Hello there"                  # play with Siri Voice 3
siri-tts -V nora -o hello.m4a "Hello there"  # write a file (caf / aiff / wav / m4a)
echo "from stdin" | siri-tts -V 5 -o out.wav
```

`say` can't do this, and neither can `AVSpeechSynthesizer`. **To set it up on a Mac, follow [DEPLOY.md](DEPLOY.md).** It's written so a coding agent can do almost all of it; a person only clicks "Add Shortcut" once per voice.

## Why `say -v` can't see Siri voices

`say` is a thin client of the old Speech Synthesis Manager (`ApplicationServices` › `SpeechSynthesis.framework`).

**How `say` finds voices.** Static analysis of `/usr/bin/say` shows two code paths:

- **Listing (`-v '?'`):** it calls the private `CopySpeechSynthesisVoicesForMode()`.
- **Looking up `-v name`:**
  1. It walks the same list, comparing your text case-insensitively against the start of each voice's name.
  2. If nothing matches, it passes your text to `MakeVoiceSpecForIdentifierString()`. That function reports success for *any* string, so a typo silently gets you Samantha and still exits 0.

There are also four options the man page doesn't mention: `--all-voices`, `--duck-audio`, `--annotate` and `--map-channels`.

**Where the filtering happens.** Inside the framework, voice listing is handed to a private `BabelFish` class in `TextToSpeech.framework`. It logs:

```
BFCopySpeechSynthesisVoicesForMode entitled: %@ includeCompact: %@ includePremium: %@ includeSiriCompact: %@ includeSiriPremium: %@
```

The entitlement is `com.apple.private.speech.synthesis.custom.voices.allow`. macOS honours `com.apple.private.*` entitlements only for Apple-signed binaries, so `say` doesn't have it, and nothing you build can either. AVFoundation filters the same way: Siri voices aren't in `AVSpeechSynthesisVoice.speechVoices()`, and `AVSpeechSynthesisVoice(identifier:)` returns `nil` for them.

**Why plain `say` still uses Siri.** With no `-v`, `say` speaks with the system Spoken Content voice, which is stored in `com.apple.Accessibility` › `SpokenContentDefaultVoiceSelectionsByLanguage`, for example `com.apple.siri.natural.en-US-F`. That default is honoured even without the entitlement. `say -v com.apple.siri.natural.<valid name>` also resolves, but it ignores the name and uses whichever Siri voice is currently selected.

## The two workarounds here

| Tool | How | Trade-off |
|---|---|---|
| `siri-tts` (recommended) | 29 Apple-signed binaries hold the entitlement, and Shortcuts is the only one you can drive from a script. Its `BackgroundShortcutRunner` runs a "Make Spoken Audio from Text" action with a fixed Siri voice, one generated shortcut per voice, through `shortcuts run`. | Needs a one-time import of the shortcuts (a click each). About 1 s to start per call. Changes no system settings. |
| `siri-say` | Points the system Spoken Content preference at the requested Siri voice, runs `say`, then puts it back (with a lock and a trap). | No setup. While it runs, the system-wide voice is changed, so VoiceOver, Speak Selection and the like use the swapped voice. |

## The pitfalls

Generating the shortcuts by hand is full of failures that report nothing:

- **Voice IDs are case-sensitive:** `com.apple.siri.natural.Damon` works; `…damon` falls back to the default voice.
- **The input format matters:** the action's input must be a `WFTextTokenString`; a `WFTextTokenAttachment` gives 0 items and no error.
- **No voice variables:** the voice can't be a variable, so it's one shortcut per voice.
- **An output step is required:** the shortcut needs an explicit "Stop and Output" step, or `shortcuts run -o` writes nothing.

`siri-tts-build-shortcuts.py` handles all of this. [DEPLOY.md](DEPLOY.md) has the details and the checks.

## Markup

Siri voices honour a subset of Apple's `[[…]]` speech commands and of SSML: pauses, rate, spelling, number reading, `<sub>` and `<emphasis>` work; volume markup does not. See [MARKUP.md](MARKUP.md) for the full table and caveats.

```
siri-tts -V 3 '<speak>Hello <break time="1s"/> <prosody rate="slow">world</prosody>.</speak>'
```

## Voice numbering (en_US)

| Settings | Voice ID |
|---|---|
| Voice 1 | `com.apple.siri.natural.Aaron` |
| Voice 2 | `com.apple.siri.natural.Simone` |
| Voice 3 | `com.apple.siri.natural.Damon` |
| Voice 4 | `com.apple.siri.natural.Nora` |
| Voice 5 | `com.apple.siri.natural.Quinn` |
| Voice 6 | `com.apple.siri.natural.en-US-G` |
| Voice 7 | `com.apple.siri.natural.en-US-F` |

Verified on macOS 27.0 (26A428). These rely on private, undocumented behaviour that Apple may change in any release.

## License

MIT. See [LICENSE](LICENSE). Not affiliated with or endorsed by Apple; Siri and macOS are trademarks of Apple Inc.
