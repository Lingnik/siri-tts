# Speech markup with Siri voices

Apple's speech engines accept two inline markup systems, and the Siri voices driven by `siri-tts` honour a good part of both. This page lists what works, what doesn't, and how it was tested.

**Verified on** macOS 27.0 (26A428), Siri Voice 3 (`com.apple.siri.natural.Damon`), through `siri-tts`, which uses the Shortcuts action "Make Spoken Audio from Text". Other voices and macOS versions may differ.

> **How "works" was judged:** by measurable changes to the output (duration, loudness, or bytes), not by listening. ✅ means the output changed the way the tag should change it. ⚠️ means it changed in a way that needs a listen to interpret. ❌ means no effect, the tag was spoken aloud, or the output broke.

## The two markup systems

1. **Embedded speech commands (`[[…]]`):** from the old Speech Synthesis Manager. The `say` man page shows one example (`say -o hi.aac 'Hello, [[slnc 200]] World'`), and the full list is in Apple's archived *Speech Synthesis Programming Guide*. The SpeechSynthesis framework still contains the command codes `slnc rate pbas pmod volm emph char nmbr inpt rset dlim cmnt sync xtnd`.
2. **SSML:** the W3C Speech Synthesis Markup Language. The public API for app developers is `AVSpeechUtterance(ssmlRepresentation:)`. Plain text that starts with `<speak>` is also parsed as SSML, both by `say` and by the Shortcuts action, so you can pass it straight to `siri-tts`:

   ```
   siri-tts -V 3 '<speak>Hello <break time="1s"/> world.</speak>'
   ```

Don't mix the two in one string: inside a `<speak>` document, use SSML only.

## What works with Siri voices

| Effect | `[[…]]` command | Result | SSML | Result |
|---|---|---|---|---|
| Pause | `[[slnc 2000]]` (ms) | ✅ adds about 2.2 s | `<break time="2s"/>` | ✅ adds about 2.2 s |
| Speaking rate | `[[rate 90]]` (words per minute) | ✅ 2.97 s → 5.97 s | `<prosody rate="x-slow">` / `"50%"` | ✅ 2.97 s → 5.97 s (both gave identical results, so there may be a speed floor) |
| Spell out letters | `[[char LTRL]] fox [[char NORM]]` | ✅ 0.62 s → 1.89 s | `<say-as interpret-as="characters">` | ❌ no change |
| Read numbers digit by digit | `[[nmbr LTRL]] 1234` | ✅ 1.57 s → 3.59 s | `<say-as interpret-as="digits">` | ✅ 1.57 s → 1.02 s |
| Substitute spoken text | — | — | `<sub alias="World Wide Web Consortium">W3C</sub>` | ✅ 0.95 s → 1.77 s |
| Emphasis | `[[emph +]]` | ❌ no change | `<emphasis level="strong">` | ✅ 1.01 s → 1.41 s |
| Pitch | `[[pbas]]`, `[[pmod]]` | not tested | `<prosody pitch="+50%">` | ⚠️ output changed, but the length also went 1.12 s → 2.51 s; listen before relying on it |
| Volume | `[[volm 0.1]]` | ❌ **spoken aloud** ("volm zero point one"), same loudness | `<prosody volume="x-soft">` | ❌ **empty audio** (0.01 s) |
| Custom pronunciation | `[[inpt PHON]] t1AXmAA1tOW [[inpt TEXT]]` | ❌ phoneme codes read aloud | `<phoneme alphabet="ipa" ph="təˈmɑːtoʊ">tomato</phoneme>` | ⚠️ works inside a sentence (1.12 s → 1.18 s); produces **empty audio** if the phoneme is the whole document |

### Practical guidance

- **Reliable:** pauses, rate, spelling (`[[char LTRL]]`), number reading, `<sub>` and `<emphasis>`.
- **Volume:** set loudness after rendering, for example with `afconvert` or an audio editor. `[[volm]]` gets spoken and SSML `volume` gives silence.
- **Pronunciation:** put the IPA `<phoneme>` inside a sentence, never on its own.
- **Empty output:** unsupported or malformed SSML can produce an empty or almost-empty file with **no error**. `siri-tts` rejects a zero-length file, but a 0.01 s file gets through. If it matters, check the duration:
  ```
  afinfo out.caf | grep duration
  ```

## Other ways to control pronunciation (not tested here)

- **IPA in attributed strings:** `AVSpeechUtterance` accepts an `NSAttributedString` carrying `AVSpeechSynthesisIPANotationAttribute` for per-word IPA. That's a public API, but it isn't usable through `siri-tts`, which passes plain text.
- **Pronunciation lexicons (PLS):** the `say` binary contains `UseSpeechDictionary` and the message "Unable to open PLS dictionary", so `say` has some internal support for pronunciation lexicon files. No documented flag exposes it.

## Reproducing the measurements

Each test renders one string and prints the clip length:

```
d(){ afinfo "$1" | awk '/duration/{printf "%.2f", $3}'; }
t(){ ./siri-tts -V 3 -o /tmp/markup.caf "$2"; printf "%-30s %ss\n" "$1" "$(d /tmp/markup.caf)"; }
t "baseline"        "The quick brown fox jumps over the lazy dog."
t "[[rate 90]]"     "[[rate 90]] The quick brown fox jumps over the lazy dog."
t "prosody x-slow"  '<speak><prosody rate="x-slow">The quick brown fox jumps over the lazy dog.</prosody></speak>'
t "plain 1234"      "1234"
t "[[nmbr LTRL]]"   "[[nmbr LTRL]] 1234"
t "say-as digits"   '<speak><say-as interpret-as="digits">1234</say-as></speak>'
t "break 2s"        '<speak>Hello <break time="2s"/> world.</speak>'
```

To check loudness instead of length, convert to 16-bit WAV with `afconvert -f WAVE -d LEI16 in.caf out.wav` and compare peak or RMS levels.
