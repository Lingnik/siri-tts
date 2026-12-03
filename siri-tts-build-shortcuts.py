#!/usr/bin/python3 -I
"""Generate, sign and (optionally) open one "siri-voice-<key>" shortcut per installed Siri voice.

Each shortcut: Make Spoken Audio from Text (input = Shortcut Input, fixed Siri voice) -> Stop and Output.
Used by the `siri-tts` wrapper. See DEPLOY.md.

  siri-tts-build-shortcuts.py --list                 # show installed Siri voices for the locale
  siri-tts-build-shortcuts.py --out DIR              # build + sign into DIR
  siri-tts-build-shortcuts.py --out DIR --open       # ...and open each for import (a person clicks "Add Shortcut")
  siri-tts-build-shortcuts.py --locale en_GB ...     # other locales (default en_US)

Format facts this relies on (verified on macOS 27.0, Shortcuts client 5037):
  * WFInput must be a WFTextTokenString wrapping {"Type": "ExtensionInput"}. A WFTextTokenAttachment
    makes the action silently return 0 items.
  * WFSpeakTextVoice is case-sensitive: "com.apple.siri.natural.Damon" works, "...damon" silently falls
    back to the system voice. Named voices are capitalized; code-named ones (en-US-G) are kept as-is.
  * The voice cannot be a variable (it silently falls back), hence one shortcut per voice.
"""
import argparse, glob, os, plistlib, re, subprocess, sys, uuid

ASSETS = "/System/Library/AssetsV2/com_apple_MobileAsset_UAF_Siri_TextToSpeech/purpose_auto"
SKIP = re.compile(r"workout", re.I)  # special-purpose voices that do not render in the normal slot


def installed_voices(locale):
    """Return {voice_id_suffix: info} for installed natural Siri voices of a locale."""
    out = {}
    for info in glob.glob(f"{ASSETS}/*.asset/Info.plist"):
        try:
            p = plistlib.load(open(info, "rb")).get("MobileAssetProperties", {})
        except Exception:
            continue
        spec = p.get("AssetSpecifier", "")
        m = re.fullmatch(rf"com\.apple\.siri\.tts\.voice\.{re.escape(locale)}\.(.+)\.natural\.premium", spec)
        if not m or SKIP.search(m.group(1)):
            continue
        name = m.group(1)
        suffix = name if "-" in name else name[:1].upper() + name[1:]
        d = os.path.dirname(info)
        size = sum(os.path.getsize(os.path.join(r, f)) for r, _, fs in os.walk(d) for f in fs)
        out[suffix] = {"spec": spec, "gender": p.get("gender", "?"), "mib": size / 2**20}
    return out


def ts(att):
    return {"Value": {"string": "￼", "attachmentsByRange": {"{0, 1}": att}},
            "WFSerializationType": "WFTextTokenString"}


def workflow(voice_id):
    u = str(uuid.uuid4()).upper()
    act = lambda ident, **p: {"WFWorkflowActionIdentifier": ident, "WFWorkflowActionParameters": p}
    return {
        "WFWorkflowActions": [
            act("is.workflow.actions.makespokenaudiofromtext", UUID=u,
                WFInput=ts({"Type": "ExtensionInput"}), WFSpeakTextVoice=voice_id),
            act("is.workflow.actions.output", UUID=str(uuid.uuid4()).upper(),
                WFOutput=ts({"OutputUUID": u, "Type": "ActionOutput", "OutputName": "Spoken Audio"})),
        ],
        "WFWorkflowClientVersion": "3000", "WFWorkflowMinimumClientVersion": 900,
        "WFWorkflowHasShortcutInputVariables": True,
        "WFWorkflowInputContentItemClasses": ["WFStringContentItem", "WFRichTextContentItem", "WFGenericFileContentItem"],
        "WFWorkflowNoInputBehavior": {"Name": "WFWorkflowNoInputBehaviorAskForInput",
                                      "Parameters": {"ItemClass": "WFStringContentItem"}},
        "WFWorkflowOutputContentItemClasses": [], "WFWorkflowTypes": [], "WFWorkflowImportQuestions": [],
        "WFWorkflowIcon": {"WFWorkflowIconStartColor": 4282601983, "WFWorkflowIconGlyphNumber": 59511},
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--locale", default="en_US")
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--out")
    ap.add_argument("--open", action="store_true")
    ap.add_argument("--only", nargs="*", help="voice suffixes to build (default: all installed)")
    a = ap.parse_args()

    voices = installed_voices(a.locale)
    if not voices:
        sys.exit(f"No installed Siri voices for {a.locale}. Download them in System Settings > "
                 "Accessibility > Read & Speak > System voice (select each Siri voice once).")
    if a.list or not a.out:
        print(f"{'shortcut name':26} {'voice id':38} {'gender':8} size")
        for s, v in sorted(voices.items(), key=lambda kv: kv[1]["mib"]):
            print(f"siri-voice-{s.lower():15} com.apple.siri.natural.{s:16} {v['gender']:8} {v['mib']:.1f} MiB")
        if not a.out:
            return
    os.makedirs(a.out, exist_ok=True)
    for s in sorted(voices):
        if a.only and s.lower() not in [o.lower() for o in a.only]:
            continue
        name = f"siri-voice-{s.lower()}"
        raw = os.path.join(a.out, f"{name}.unsigned.shortcut")
        signed = os.path.join(a.out, f"{name}.shortcut")
        plistlib.dump(workflow(f"com.apple.siri.natural.{s}"), open(raw, "wb"), fmt=plistlib.FMT_BINARY)
        subprocess.run(["shortcuts", "sign", "--mode", "anyone", "-i", raw, "-o", signed], check=True)
        os.remove(raw)
        print(f"built {signed}")
        if a.open:
            subprocess.run(["open", signed], check=True)


if __name__ == "__main__":
    main()
