#!/usr/bin/env python3
"""
kd_tokens.py - derive the authoritative placeholder vocabulary from the GAME
SOURCE, not from guesswork or from what translators happened to do.

Two substitution mechanisms exist:

  bare ALL-CAPS   e.g. SPEAKER, RESTRAINTNAME, AMNT
                  applied by literal .replace("TOKEN", value) calls in the game.
                  These must survive translation verbatim AND unwrapped: the game
                  looks for the bare token, so {SPEAKER} silently fails to match.

  ${Name}         e.g. ${Etheir}, ${Es}, ${Playername}
                  resolved from substitution tables in the dialogue code.
                  The E*/P* pronoun and verb-agreement entries encode ENGLISH
                  grammar (they/she, sound/sounds) and have no Korean equivalent,
                  so they are legitimately dropped in translation.

Outputs a JSON manifest and flags vars used in text but not defined in code.
"""
import argparse, collections, json, os, re, sys

# Substitution tokens are not all ALL-CAPS: the source has 141 .replace() token
# names and 41 of them are CamelCase (EnemyName, TargetRestraint, RestraintName,
# DamageTaken...). Requiring [A-Z][A-Z0-9_]+ missed every one of those, so they
# were never listed as must-preserve and never checked by kd_qa.
REPLACE_RE = re.compile(r'\.replace\s*\(\s*(?:/\\b)?["\'/]([A-Z][A-Za-z0-9_]{2,})["\'/]')
TABLE_RE   = re.compile(r'^\s*([A-Za-z][A-Za-z0-9_]*)\s*:\s*(KD[A-Za-z0-9_]*|[A-Za-z_][\w.]*)\s*[,(]')
USED_RE    = re.compile(r'\$\{([A-Za-z0-9_]+)\}')
CAPS_RE    = re.compile(r'\b[A-Z][A-Z0-9_]{2,}\b')

def scan_source(roots, exts=(".ts", ".js")):
    bare = collections.Counter()
    table_keys = collections.Counter()
    for root in roots:
        for dirpath, dirnames, files in os.walk(root):
            dirnames[:] = [d for d in dirnames if d not in ("node_modules", ".git", "out")]
            for fn in files:
                if not fn.endswith(exts):
                    continue
                try:
                    txt = open(os.path.join(dirpath, fn), encoding="utf-8", errors="replace").read()
                except OSError:
                    continue
                for m in REPLACE_RE.finditer(txt):
                    bare[m.group(1)] += 1
                # substitution tables: keys resolved by a KD* helper
                for line in txt.split("\n"):
                    m = TABLE_RE.match(line)
                    if m and m.group(2).startswith("KD"):
                        table_keys[m.group(1)] += 1
    return bare, table_keys

def scan_text(csv_path, code_tokens=()):
    used_vars = collections.Counter()
    used_caps = collections.Counter()
    # Look for the code's own token names directly. Deciding "is this token
    # live?" from a generic ALL-CAPS regex silently drops every CamelCase token,
    # because those never match it.
    used_tok = collections.Counter()
    tok_rx = (re.compile("(" + "|".join(sorted(map(re.escape, code_tokens),
                                               key=len, reverse=True)) + ")")
              if code_tokens else None)
    with open(csv_path, encoding="utf-8", errors="replace") as fh:
        for line in fh:
            _, _, v = line.rstrip("\n").partition(",")
            if not v:
                continue
            used_vars.update(USED_RE.findall(v))
            used_caps.update(CAPS_RE.findall(v))
            if tok_rx:
                used_tok.update(tok_rx.findall(v))
    return used_vars, used_caps, used_tok

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--game", required=True, help="KinkiestDungeon repo root")
    ap.add_argument("--csv", help="Text_KinkyDungeon.csv (defaults inside --game)")
    ap.add_argument("--blacklist", help="TranslationBlacklist.txt, to diff against")
    ap.add_argument("-o", "--out", help="write the manifest here")
    a = ap.parse_args()

    csv = a.csv or os.path.join(a.game, "Screens/MiniGame/KinkyDungeon/Text_KinkyDungeon.csv")
    bare, table_keys = scan_source([os.path.join(a.game, "Game"),
                                    os.path.join(a.game, "Screens")])
    used_vars, used_caps, used_tok = scan_text(csv, list(bare))

    # a bare token counts only if the game substitutes it AND the text uses it
    bare_live = {t: bare[t] for t in bare if used_tok.get(t)}
    orphan_code = {t: bare[t] for t in bare if not used_tok.get(t)}
    # ALL-CAPS appearing in text with no substitution call anywhere
    orphan_text = {t: n for t, n in used_caps.items() if t not in bare and n >= 3}

    # ${} vars: defined in a substitution table vs merely used in text
    defined = set(table_keys)
    vars_used = set(used_vars)
    undefined = sorted(vars_used - defined)
    # English grammar helpers: pronoun / verb-agreement, droppable for Korean
    GRAMMAR = re.compile(r'^[EPY](?:[Tt]hey|[Tt]heir|[Tt]hem|[Tt]heyre|[Tt]heyve|s|es|is|has|Sub|sub|Gen|Dim|dim|Honor.*|honor.*)$')
    droppable = sorted(v for v in vars_used if GRAMMAR.match(v))
    substantive = sorted(vars_used - set(droppable))

    print(f"SOURCE  bare .replace() tokens defined : {len(bare):,}")
    print(f"        of those actually used in text : {len(bare_live):,}")
    print(f"        defined but unused in text     : {len(orphan_code):,}")
    print(f"        ALL-CAPS in text, no substitution call: {len(orphan_text):,}  <- ordinary words")
    print(f"\nTEXT    ${{}} vars used                  : {len(vars_used):,}")
    print(f"        resolved by a code table       : {len(vars_used & defined):,}")
    print(f"        NOT found in any table         : {len(undefined):,}")
    print(f"\nCLASSIFICATION")
    print(f"  MUST preserve (bare, substituted)    : {len(bare_live):,}")
    print(f"    {', '.join(sorted(bare_live)[:14])} ...")
    print(f"  MUST preserve (${{}} substantive)      : {len(substantive):,}")
    print(f"    {', '.join(substantive[:14])}")
    print(f"  droppable (English grammar helpers)  : {len(droppable):,}")
    print(f"    {', '.join(droppable[:14])} ...")
    if undefined:
        print(f"\n  WARNING: used in text but not defined in code: {', '.join(undefined[:12])}")

    if a.blacklist and os.path.exists(a.blacklist):
        bl = set()
        for line in open(a.blacklist, encoding="utf-8", errors="replace"):
            t = line.strip()
            if t and not t.endswith(":") and " " not in t:
                bl.add(t)
        live = set(bare_live)
        missing_from_bl = sorted(live - bl)
        stale_in_bl = sorted(bl - set(bare))
        listed_unused = sorted((bl & set(bare)) - live)
        print(f"\nBLACKLIST DIFF  ({a.blacklist})")
        print(f"  entries in the file                  : {len(bl):,}")
        print(f"  correctly listed and live            : {len(live & bl):,}")
        print(f"  SUBSTITUTED BY GAME BUT NOT LISTED   : {len(missing_from_bl):,}  <- translators unwarned")
        if missing_from_bl:
            print(f"    {', '.join(missing_from_bl[:16])}"
                  + (" ..." if len(missing_from_bl) > 16 else ""))
        print(f"  listed but no .replace() in code     : {len(stale_in_bl):,}  <- stale")
        if stale_in_bl:
            print(f"    {', '.join(stale_in_bl[:16])}")
        print(f"  listed, substituted, unused in text  : {len(listed_unused):,}")

    manifest = {
        "bare_required": sorted(bare_live),
        "var_required": substantive,
        "var_droppable": droppable,
        "undefined_in_code": undefined,
        "orphan_text_caps": sorted(orphan_text),
        "blacklist_missing": sorted(set(bare_live) - bl) if a.blacklist and os.path.exists(a.blacklist) else [],
        "blacklist_stale": sorted(bl - set(bare)) if a.blacklist and os.path.exists(a.blacklist) else [],
    }
    if a.out:
        json.dump(manifest, open(a.out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        print(f"\n  manifest -> {a.out}")

if __name__ == "__main__":
    main()
