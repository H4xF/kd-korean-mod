#!/usr/bin/env python3
"""Builds ko-translation.zip from mod/ and data/.

usage: python3 build.py GAME_SRC [OUT]      (OUT defaults to ./out)

GAME_SRC is a KinkiestDungeon checkout; Game/, Screens/ and Scripts/ are read.
Writes OUT/ko-translation.zip (mod.json, init.ks, Text_KinkyDungeon_KR.txt)
and OUT/report.json. Needs only Python 3.

- The CSV is read as Scripts/Text.ts reads it: the last row of a key wins and
  fields are not trimmed. Leading and trailing spaces of Korean values stay.
- Not emitted (listed in the report): "neverShip" keys, KDTheyThem_* grammar
  keys, empty translations, and keys the CSV no longer has.
- The build fails when the English a translation was made for ("en") differs
  from the CSV, or when the game lacks a function init.ks hooks or calls.
- A translation that lost a placeholder (tools/kd_tokens.py) without an entry
  in data/token-drop-exceptions.json is skipped and reported.
- data/ko-runtime-variants.json: cursed-variant keys the game creates at load
  time from base restraint keys; each gets the Korean of its base key.
- Text_KinkyDungeon_KR.txt starts with the game's own KR file as a fallback;
  this mod's ':: key' entries follow and win.
"""
import csv
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
MOD_ID = "ko-translation"
TEXT_DIR = os.path.join("Screens", "MiniGame", "KinkyDungeon")

# What init.ks hooks or calls in the game: name -> regex over Game/ and Scripts/.
ENGINE_TARGETS = {
    "DrawTextVisKD": r"^function DrawTextVisKD\s*\(",
    "KinkyDungeonSendTextMessage": r"^function KinkyDungeonSendTextMessage\s*\(",
    "KinkyDungeonSendActionMessage": r"^function KinkyDungeonSendActionMessage\s*\(",
    "KinkyDungeonWordWrap": r"^function KinkyDungeonWordWrap\s*\(",
    "KinkyDungeonDetectLanguageForMaxWidth": r"^function KinkyDungeonDetectLanguageForMaxWidth\s*\(",
    "textProvider": r"^const textProvider\b",
    "getTranslationService": r"^\s*getTranslationService\s*\(",
    "setTranslation": r"^\s*public setTranslation\s*\(",
    "KDModFiles": r"^let KDModFiles\b",
}

# English verb-agreement endings: KDTheyThem_* values, injected through ${Es}, ${Pis}, ...
GRAMMAR_KEY = re.compile(r"^KDTheyThem_")
GRAMMAR_HELPER = re.compile(r"\$\{[EPY](?:s|es|has|is)\}")


def load_source(path):
    """key -> unquoted CSV value (last row wins, no trimming)."""
    out = {}
    with open(path, encoding="utf-8-sig", newline="") as fh:
        for row in csv.reader(fh):
            if not row or not row[0]:
                continue
            out[row[0]] = row[1] if len(row) > 1 else ""
    return out


def parse_translation_text(text):
    """TranslationTextParser.parseTranslationText (Scripts/Text.ts)."""
    tags, texts = {}, {}
    lines = re.split(r"\r?\n", text)
    i = 0
    while i < len(lines):
        line = lines[i].lstrip()
        if line.startswith("-") or line.startswith("::"):
            value = lines[i + 1].lstrip() if i + 1 < len(lines) else ""
            if line.startswith("-"):
                texts[line[1:].lstrip()] = value
            else:
                tags[line[2:].lstrip()] = value
            i += 2
            continue
        i += 1
    return tags, texts


def sha256(path):
    with open(path, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()


def load_json(path, default=None):
    if default is not None and not os.path.exists(path):
        return default
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def extract_tokens(game):
    """Run the vendored kd_tokens.py on GAME_SRC; returns its manifest."""
    with tempfile.TemporaryDirectory() as tmp:
        dest = os.path.join(tmp, "tokens.json")
        res = subprocess.run(
            [sys.executable, "-I", os.path.join(HERE, "tools", "kd_tokens.py"),
             "--game", game, "-o", dest],
            capture_output=True, text=True)
        if res.returncode != 0:
            sys.stderr.write(res.stdout + res.stderr)
            sys.exit(f"{MOD_ID}: kd_tokens.py failed")
        return load_json(dest)


class Checker:
    """Validates one Korean translation entry."""

    def __init__(self, tokens, src, exceptions_doc):
        self.bare = [(t, re.compile(r"(?<![A-Za-z0-9_])" + re.escape(t) + r"(?![A-Za-z0-9_])"))
                     for t in tokens["bare_required"]]
        self.var = [v for v in ("${" + t + "}" for t in tokens["var_required"])
                    if not GRAMMAR_HELPER.fullmatch(v)]
        self.src = src
        self.exceptions = exceptions_doc.get("exceptions") or {}
        self.not_tokens = exceptions_doc.get("notTokens") or {}

    def allowed_drops(self, key):
        exc = self.exceptions.get(key) or {}
        not_tok = self.not_tokens.get(key) or {}
        return set(exc.get("tokens") or []) | set(not_tok.get("tokens") or [])

    def check(self, key, text, made_for, current_override=None):
        """Classify one Korean text for key, made for the English made_for.

        Returns (text, reason, extra): reason is None when usable, "stale"
        when made_for differs from current English, or a skip/reject code
        (grammar_key, empty, multiline, placeholder).
        """
        if GRAMMAR_KEY.match(key):
            return None, "grammar_key", None
        if not text or not text.strip():
            return None, "empty", None
        if "\n" in text or "\r" in text:
            return None, "multiline", None
        current = self.src[key] if current_override is None else current_override
        if made_for != current:
            return None, "stale", None
        allowed = self.allowed_drops(key)
        lost = [t for t, p in self.bare if p.search(current) and not p.search(text) and t not in allowed]
        lost += [v for v in self.var if v in current and v not in text and v not in allowed]
        if lost:
            return None, "placeholder", lost
        return text, None, None


def find_engine_targets(game):
    """ENGINE_TARGETS name -> "<file>:<line>" or None, searched in GAME_SRC."""
    found = {name: None for name in ENGINE_TARGETS}
    pats = {name: re.compile(p, re.M) for name, p in ENGINE_TARGETS.items()}
    for top in ("Game", "Scripts"):
        for root, _, files in os.walk(os.path.join(game, top)):
            for f in sorted(files):
                if not f.endswith(".ts"):
                    continue
                path = os.path.join(root, f)
                with open(path, encoding="utf-8", errors="replace") as fh:
                    src = fh.read()
                for name, pat in pats.items():
                    if found[name] is None:
                        m = pat.search(src)
                        if m:
                            line = src.count("\n", 0, m.start()) + 1
                            found[name] = f"{os.path.relpath(path, game)}:{line}"
    return found


def main(game, out):
    game = os.path.abspath(game)
    csv_path = os.path.join(game, TEXT_DIR, "Text_KinkyDungeon.csv")
    kr_path = os.path.join(game, TEXT_DIR, "Text_KinkyDungeon_KR.txt")
    entries_path = os.path.join(HERE, "data", "kr-entries.json")
    variants_path = os.path.join(HERE, "data", "ko-runtime-variants.json")
    patch_path = os.path.join(HERE, "data", "ko-patch-keys.json")
    exc_path = os.path.join(HERE, "data", "token-drop-exceptions.json")

    src = load_source(csv_path)
    version = src.get("KDVersionStr", "").strip() or "unknown"
    tokens = extract_tokens(game)
    exc_doc = load_json(exc_path, {"exceptions": {}, "notTokens": {}})
    checker = Checker(tokens, src, exc_doc)

    kr_doc = load_json(entries_path)
    if kr_doc.get("format") != "kd-kr-entries/1" or not isinstance(kr_doc.get("entries"), dict):
        sys.exit(f"{MOD_ID}: {entries_path} is not a kd-kr-entries/1 catalog")
    entries = kr_doc["entries"]
    never_ship = set(kr_doc.get("neverShip") or []) | {"KDVersionStr"}

    variants_doc = load_json(variants_path, {"entries": {}})
    variants = variants_doc.get("entries") or {}
    patch_doc = load_json(patch_path, {"entries": {}})
    patch_keys = patch_doc.get("entries") or {}

    # 1. CSV entries.
    stats = {"entries": len(entries), "ok": 0, "no_key": 0, "stale": 0,
             "empty": 0, "multiline": 0, "placeholder": 0, "grammar_key": 0,
             "never_ship": 0}
    skipped = {"empty": [], "multiline": [], "placeholder": [], "grammar_key": [], "never_ship": []}
    stale_keys, removed_keys = [], []
    final, origin = {}, {}

    for key in sorted(entries):
        if key in never_ship:
            stats["never_ship"] += 1
            skipped["never_ship"].append(key)
            continue
        e = entries[key]
        if key not in src:
            stats["no_key"] += 1
            removed_keys.append(key)
            continue
        ko = e.get("ko") if isinstance(e, dict) else ""
        en = e.get("en") if isinstance(e, dict) else ""
        text, reason, lost = checker.check(key, ko or "", en)
        if reason == "stale":
            stats["stale"] += 1
            stale_keys.append({"key": key, "old_en": en, "new_en": src[key]})
            continue
        if text is None:
            stats[reason] += 1
            skipped[reason].append({"key": key, "lost": lost} if lost else key)
            continue
        final[key] = text
        origin[key] = "entry"
        stats["ok"] += 1

    # 2. Runtime-only cursed variant keys (copied from base restraint keys).
    rv_stats = {"entries": len(variants), "applied": 0, "missing_base": 0}
    for vk in sorted(variants):
        if vk in never_ship or vk in final:
            continue
        base = variants[vk].get("base")
        if base in final:
            final[vk] = final[base]
            origin[vk] = "runtime_variant"
            rv_stats["applied"] += 1
        else:
            rv_stats["missing_base"] += 1

    # 3. UI keys added by patches/201 and patches/202.
    pk_stats = {"entries": len(patch_keys), "applied_in_csv": 0,
                "applied_forward": 0, "stale": 0, "rejected": 0}
    for key in sorted(patch_keys):
        if key in never_ship or key in final:
            continue
        e = patch_keys[key]
        en = e.get("en", "")
        ko = e.get("ko", "")
        in_csv = key in src
        text, reason, lost = checker.check(key, ko, en, current_override=None if in_csv else en)
        if reason == "stale":
            pk_stats["stale"] += 1
            stale_keys.append({"key": key, "old_en": en, "new_en": src[key]})
            continue
        if text is None:
            pk_stats["rejected"] += 1
            skipped.setdefault(reason, []).append({"key": key, "lost": lost} if lost else key)
            continue
        final[key] = text
        origin[key] = "patch_key"
        if in_csv:
            pk_stats["applied_in_csv"] += 1
        else:
            pk_stats["applied_forward"] += 1

    # CSV keys left without Korean: covered by GAME_SRC's Text_KinkyDungeon_KR.txt or English.
    with open(kr_path, encoding="utf-8") as fh:
        human = fh.read().replace("\r\n", "\n")
    up_tags, up_texts = parse_translation_text(human)
    fallback, no_korean = 0, []
    for key in sorted(src):
        en = src[key]
        if key in final or key in never_ship or GRAMMAR_KEY.match(key) or not en.strip():
            continue
        if key in up_tags or en in up_texts:
            fallback += 1
        else:
            no_korean.append(key)

    targets = find_engine_targets(game)
    missing_targets = sorted(k for k, v in targets.items() if v is None)
    failed = bool(stale_keys) or bool(missing_targets)
    keys = sorted(final)
    n_entry = sum(1 for k in keys if origin[k] == "entry")
    n_rv = sum(1 for k in keys if origin[k] == "runtime_variant")
    n_pk = sum(1 for k in keys if origin[k] == "patch_key")
    report = {
        "status": ("failed: stale translations" if stale_keys
                   else "failed: engine targets missing" if missing_targets else "ok"),
        "game": {"version": version, "csv_keys": len(src),
                 "csv_sha256": sha256(csv_path), "kr_txt_sha256": sha256(kr_path)},
        "inputs": {
            "kr_entries": {"sha256": sha256(entries_path), "entries": len(entries)},
            "runtime_variants": {"sha256": sha256(variants_path), "entries": len(variants)},
            "patch_keys": {"sha256": sha256(patch_path), "entries": len(patch_keys)},
            "token_exceptions": {"sha256": sha256(exc_path),
                                 "exceptions": len(exc_doc.get("exceptions") or {}),
                                 "not_tokens": len(exc_doc.get("notTokens") or {})},
            "tokens": {"bare_required": len(tokens["bare_required"]),
                       "var_required": len(tokens["var_required"])},
        },
        "counts": {
            "emitted": 0 if failed else len(keys),
            "from_entries": 0 if failed else n_entry,
            "from_runtime_variants": 0 if failed else n_rv,
            "from_patch_keys": 0 if failed else n_pk,
            "entries": stats,
            "runtime_variants": rv_stats,
            "patch_keys": pk_stats,
            "csv_without_korean": {"upstream_kr_fallback": fallback, "none": len(no_korean)},
        },
        "engine_targets": targets,
        "stale_keys": stale_keys,
        "no_korean_keys": no_korean,
        "removed_keys": removed_keys,
        "skipped_keys": skipped,
    }
    os.makedirs(out, exist_ok=True)
    with open(os.path.join(out, "report.json"), "w", encoding="utf-8", newline="\n") as fh:
        json.dump(report, fh, ensure_ascii=False, indent=1)
        fh.write("\n")

    if missing_targets:
        sys.stderr.write(f"[{MOD_ID}] FAILED: game v{version} lacks what init.ks hooks or calls: "
                         f"{', '.join(missing_targets)}. Update init.ks (and ENGINE_TARGETS) for it.\n")
        if not stale_keys:
            sys.exit(1)

    if failed:
        err = sys.stderr
        err.write(f"[{MOD_ID}] FAILED: {len(stale_keys)} translations were made for English "
                  f"that changed in game v{version}.\n")
        for r in stale_keys:
            err.write(f"    {r['key']}\n      was: {r['old_en']}\n      now: {r['new_en']}\n")
        err.write(f"[{MOD_ID}] Re-translate each key and update its \"en\" in data/kr-entries.json "
                  f"(or data/ko-patch-keys.json). Full list: report.json (stale_keys).\n")
        sys.exit(1)

    head = ["### Unofficial Korean translation of Kinky Dungeon (ko-translation mod).",
            "### Kinky Dungeon is by Strait Laced Games LLC.",
            "### The game's own Text_KinkyDungeon_KR.txt comes first as a fallback;",
            "### the ':: key' entries of this mod follow and win (last pair wins).",
            ""]
    parts = ["\n".join(head) + "\n",
             "### ---- original Text_KinkyDungeon_KR.txt (fallback) ----\n\n",
             human if human.endswith("\n") else human + "\n",
             "\n### ---- ko-translation entries ----\n\n"]
    parts += [f":: {key}\n{final[key]}\n\n" for key in keys]
    kr_txt = "".join(parts)

    files = {"Text_KinkyDungeon_KR.txt": kr_txt.encode("utf-8")}
    for name in ("init.ks", "mod.json"):
        with open(os.path.join(HERE, "mod", name), "rb") as fh:
            files[name] = fh.read()
    # Fixed order, time and mode, so that the same input gives the same zip.
    with zipfile.ZipFile(os.path.join(out, f"{MOD_ID}.zip"), "w") as z:
        for name in sorted(files):
            info = zipfile.ZipInfo(name, (2001, 9, 9, 1, 46, 40))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            z.writestr(info, files[name], compresslevel=9)

    print(f"[{MOD_ID}] game v{version}: {len(keys)} keys "
          f"({n_entry} from the CSV, {n_rv} runtime variants, {n_pk} patch keys); "
          f"{json.dumps(stats)}; no Korean for {len(no_korean)} CSV keys")


if __name__ == "__main__":
    if len(sys.argv) not in (2, 3):
        sys.exit(__doc__)
    main(sys.argv[1], sys.argv[2] if len(sys.argv) == 3 else "out")
