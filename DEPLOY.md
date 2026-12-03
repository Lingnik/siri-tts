# Deploying `siri-tts` (Siri voices from the command line) on another Mac

`siri-tts` makes speech audio with Siri voices, the ones listed as "Voice 1–7" under System Settings › Accessibility › Read & Speak. Neither `say` nor `AVSpeechSynthesizer` can use those voices. It works by running one small Shortcuts shortcut per voice; Shortcuts runs in an Apple-signed process that is allowed to use Siri voices.

This guide is written for **an agent (for example Claude Code) running on the target Mac**, with a person at the keyboard for the steps marked 🧑. Everything else can be run by the agent. Work through it in order: each step's check must pass before you continue.

Verified on macOS 27.0 (26A428), Shortcuts client 5037, en_US voices, Apple silicon.

---

## Get the files

```
git clone https://github.com/Lingnik/siri-tts.git
cd siri-tts
```

| File | Purpose |
|---|---|
| `siri-tts` | The command (zsh). Runs `siri-voice-<voice>` through `shortcuts run`, then plays or converts the audio. |
| `siri-tts-build-shortcuts.py` | Finds the Siri voices installed on the Mac, then generates and signs one `.shortcut` file per voice. |
| `siri-say` | *Optional* fallback. Temporarily switches the system Spoken Content voice and runs `say`. No Shortcuts needed, but it briefly changes a system-wide setting. |
| `DEPLOY.md` | This file. |

Run every later step from the clone's folder. The scripts are committed as executable; if they lost that, run `chmod +x siri-tts siri-tts-build-shortcuts.py siri-say`.

---

## Background (read this before improvising)

These are the facts the deployment depends on. Each one cost a debugging round to find.

1. **The entitlement:** Siri voices are visible only to processes that have `com.apple.private.speech.synthesis.custom.voices.allow`. Only Apple-signed binaries can have it. `say -v '?'` and `AVSpeechSynthesisVoice.speechVoices()` leave Siri voices out. `say -v <anything unknown>` falls back to Samantha without an error and still exits 0.
2. **Shortcuts has it:** Shortcuts (`BackgroundShortcutRunner`, used by `/usr/bin/shortcuts run`) holds that entitlement. Its action **"Make Spoken Audio from Text"** (`is.workflow.actions.makespokenaudiofromtext`) accepts Siri voice IDs.
3. **Voice IDs are case-sensitive in Shortcuts:** use `com.apple.siri.natural.Damon`, not `…damon`. A wrong case silently falls back to the system default voice: you still get audio, just the wrong voice. Named voices are capitalized (`Aaron Simone Damon Nora Quinn`); code-named ones stay as they are (`en-US-G`, `en-US-F`). The system Spoken Content preference (`siri-say`) ignores case.
4. **Input format:** the action's `WFInput` must be a `WFTextTokenString` wrapping `{"Type":"ExtensionInput"}`. With a `WFTextTokenAttachment` the action returns 0 items and reports no error.
5. **No voice variables:** the voice can't be supplied at run time. Shortcuts ignores a variable in the voice field and falls back to the default voice, so it takes one shortcut per voice.
6. **The output step:** the shortcut needs a "Stop and Output" step whose `WFOutput` is a `WFTextTokenString` pointing at the speech action's output. Without it, `shortcuts run -o` writes nothing.
7. **Importing needs a person:** importing a shortcut file always shows an "Add Shortcut" dialog that someone must click. Nothing supported adds a shortcut silently. Writing directly to `~/Library/Shortcuts/Shortcuts.sqlite` is possible but unsupported, conflicts with iCloud sync, and isn't covered here.
8. **Voices are downloaded separately:** Siri voices only work once they're on disk under `/System/Library/AssetsV2/com_apple_MobileAsset_UAF_Siri_TextToSpeech/purpose_auto/*.asset`, as `com.apple.siri.tts.voice.<locale>.<name>.natural.premium`.

---

## Step 0: Prerequisites (agent checks)

```
sw_vers
which shortcuts afconvert afplay
/usr/bin/python3 -c 'print("python ok")'
```

- **python3 missing:** if `python3` triggers the "install command line developer tools" dialog, 🧑 accept it, or run `xcode-select --install`, then re-check. Only `siri-tts-build-shortcuts.py` and `siri-say` need python3; `siri-tts` itself doesn't.
- **`shortcuts sign`:** this step contacts Apple. The Mac needs internet access and should be signed in to an Apple Account. Test it in Step 2.

## Step 1: Make sure the Siri voices are downloaded

Agent:

```
./siri-tts-build-shortcuts.py --list
```

The expected output lists one row per installed voice: shortcut name, voice ID, gender and size. If it says "No installed Siri voices", or voices you want are missing:

- 🧑 Open System Settings › Accessibility › Read & Speak › System voice. Under the English (United States) › Siri section, click each wanted "Voice N" once to download it. Then switch back to your preferred default voice.
- Agent: re-run `--list` until every wanted voice appears. Each download is about 300 MB.

For another locale, pass `--locale en_GB` and so on. The Voice 1–7 numbers in `siri-tts` are the en_US numbering only; for other locales, use the voice names.

### Settings numbers and voice IDs (en_US)

These were confirmed on the source Mac by what Shortcuts' own voice picker stores:

| Settings | Voice ID | Shortcut name | Gender |
|---|---|---|---|
| Voice 1 | `com.apple.siri.natural.Aaron` | `siri-voice-aaron` | male |
| Voice 2 | `com.apple.siri.natural.Simone` | `siri-voice-simone` | female |
| Voice 3 | `com.apple.siri.natural.Damon` | `siri-voice-damon` | male |
| Voice 4 | `com.apple.siri.natural.Nora` | `siri-voice-nora` | female |
| Voice 5 | `com.apple.siri.natural.Quinn` | `siri-voice-quinn` | neutral |
| Voice 6 | `com.apple.siri.natural.en-US-G` | `siri-voice-en-us-g` | female |
| Voice 7 | `com.apple.siri.natural.en-US-F` | `siri-voice-en-us-f` | male |

If Apple ships new voices or renumbers them, the authoritative check is to open a generated shortcut in the Shortcuts editor and expand the action: the Voice field shows "Voice N". The `NUM` map at the top of `siri-tts` is the only place the numbering lives.

## Step 2: Generate and sign the shortcuts (agent)

```
./siri-tts-build-shortcuts.py --out ./shortcuts
ls ./shortcuts
```

Pass `--only damon nora` to build a subset. On success it prints `built …/siri-voice-<voice>.shortcut` for each voice, and each file is about 22 KB (signed). If `shortcuts sign` fails, fix the network or Apple Account sign-in (Step 0) and retry. Unsigned files won't import.

Before importing, check that no shortcuts with these names already exist; a second import of the same name creates a duplicate like `siri-voice-damon 1`:

```
shortcuts list | grep '^siri-voice-' || echo "none yet"
```

If any exist, 🧑 delete them in the Shortcuts app first, or skip those voices with `--only`.

## Step 3: Import (🧑 one click per voice)

Agent:

```
for f in ./shortcuts/siri-voice-*.shortcut; do open "$f"; sleep 1.5; done
```

🧑 For each "Add Shortcut" dialog in the Shortcuts app, click **Add Shortcut**. Don't rename them.

> An agent with computer-use or screen control can click these dialogs itself. Otherwise this is the only step that needs a person.

Agent check:

```
shortcuts list | grep '^siri-voice-'
```

Every generated name must appear exactly once, with no ` 1` suffixes.

## Step 4: Verify (agent)

1. **Every voice renders:**
   ```
   printf 'Hello there, this is a test.' > /tmp/siri-tts-check.txt
   for s in $(shortcuts list | grep '^siri-voice-'); do
     rm -f "/tmp/$s.caf"
     shortcuts run "$s" -i /tmp/siri-tts-check.txt -o "/tmp/$s.caf"
     printf '%-22s %8s bytes  %s\n' "$s" "$(stat -f%z "/tmp/$s.caf" 2>/dev/null || echo 0)" "$(md5 -q "/tmp/$s.caf" 2>/dev/null)"
   done
   ```
   - **Pass:** every file is non-empty (about 350 KB for this sentence) and **every md5 is different**. Output for a given voice and text is deterministic.
   - **Empty file:** the action produced nothing. See Troubleshooting.
   - **Two or more identical md5s:** those voices fell back to the default voice. Usually the case of the voice ID is wrong, or the voice isn't downloaded.
2. **The wrapper works:**
   ```
   ./siri-tts -V 3 -o /tmp/v3.m4a "Testing the wrapper."
   afinfo /tmp/v3.m4a | grep -E 'File type|duration'
   ./siri-tts -V nora "Playback test."
   ```
   The second command plays aloud. 🧑 Confirm it's audible and sounds like the voice you expect.
3. **Optional:** put it on your PATH:
   ```
   mkdir -p ~/bin && ln -sf "$PWD/siri-tts" ~/bin/siri-tts
   ```

---

## Usage

```
siri-tts [-V voice] [-o out.(caf|aiff|wav|m4a)] [-f file | text...]
  -V   1-7 (en_US Settings numbering) or a name: aaron simone damon nora quinn en-us-g en-us-f (g/f too)
  -o   write a file (format from the extension); without it, play the audio
  -f   read text from a file; with no text and no -f, read stdin
```

The shortcut's raw output is mono 48 kHz Float32 CAF; `siri-tts` converts it with `afconvert`. Each call takes about a second to start. If both naming styles exist, `siri-tts` uses `siri-voice-<name>` first and falls back to `siri-voice-<N>` (an older hand-made setup).

## Troubleshooting

| Symptom | Cause / fix |
|---|---|
| `shortcuts run` exits 0 but writes no file | The output step is missing or wrong, or the speech action returned nothing. Rebuild with the generator rather than editing by hand. To diagnose, run once and read the log: `/usr/bin/log show --last 30s --style compact --info --debug \| grep -E 'MakeSpokenAudio\|WFOutputAction\|WFSpeechSynthesizer'`. Look for "finished with output of 0 items". (Call `/usr/bin/log` by full path: in zsh, `log` is a builtin.) |
| All voices sound the same | The voice ID's case is wrong (fact 3), or those voices aren't downloaded (Step 1). Read the stored ID: `sqlite3 -readonly ~/Library/Shortcuts/Shortcuts.sqlite "select writefile('/tmp/a.plist', ZDATA) from ZSHORTCUTACTIONS a join ZSHORTCUT s on s.Z_PK=a.ZSHORTCUT where s.ZNAME='siri-voice-damon'"; plutil -p /tmp/a.plist \| grep Voice`. Fix it by re-picking the voice in the editor (the editor always stores the right case) or by regenerating. |
| Import dialog never appears | Open the Shortcuts app once first; check the file is the signed one, not `*.unsigned.shortcut`. |
| `siri-tts: no shortcut for voice …` | The shortcut was renamed or never imported. The error lists the installed `siri-voice-*` names. |
| Need audio without importing anything | Use `siri-say -V <name> …` instead. It switches the system Spoken Content voice in `com.apple.Accessibility` → `SpokenContentDefaultVoiceSelectionsByLanguage` for the length of one `say` run, then puts it back. Downside: anything else that speaks during that run (VoiceOver, Speak Selection) uses the swapped voice. |

## What an agent should *not* do

- **Don't write to `Shortcuts.sqlite`:** reading it is fine, as the troubleshooting steps do. Writing to it is unsupported and conflicts with iCloud sync.
- **Don't inject into Apple binaries:** don't try `DYLD_INSERT_LIBRARIES` or attach a debugger to `BackgroundShortcutRunner` or other entitled binaries. System Integrity Protection, hardened runtime and library validation block it, and getting around that would mean weakening system security.
- **Don't pass the voice in as a variable:** it doesn't work (fact 5). Keep one shortcut per voice.
