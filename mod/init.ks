'use strict';

// Korean Translation
// Runs only on a client whose language is KR; other languages and the
// English source table are never touched.
//   1. Overwrites the game's KR translation with the bundled
//      Text_KinkyDungeon_KR.txt (the upstream KR file as a fallback, then the
//      ':: key' entries of this mod). Translation lines keep their leading
//      spaces, as patches/203-translation-value-leading-space.patch does in the
//      game.
//   2. When the game does not have the Korean text engine of
//      patches/200-kr-text-engine.patch, adds it: particle markers such
//      as {이/가} are resolved on every displayed string and message, and
//      Korean is wrapped on spaces.
// The engine below is a port of that patch's Scripts/TextKorean.ts; change
// both together (tools/test_engine.js holds the patch's test cases).
// mod.json's fileorder registers Text_KinkyDungeon_KR.txt (KDModFiles) before
// this file runs. The value of this script is a promise the game waits for.
(async () => {
	if (typeof TranslationLanguage === "undefined" || TranslationLanguage !== "KR") return;
	if (globalThis.KDKoTranslation) return; // bundled copy plus an uploaded one
	const TAG = "ko-translation:";

	// ---------- Korean particles (port of Scripts/TextKorean.ts) ----------
	const MARKER = /\{([가-힣]+)\/([가-힣]+)\}/g;
	const VOWEL = 0, CONSONANT = 1, RIEUL = 2, UNKNOWN = -1;
	const PAIRS = [["을", "를"], ["이", "가"], ["은", "는"], ["과", "와"], ["아", "야"], ["이에요", "예요"]];
	// Readings of 0-9: 영 일 이 삼 사 오 육 칠 팔 구
	const DIGIT = [CONSONANT, RIEUL, VOWEL, CONSONANT, VOWEL, VOWEL, CONSONANT, RIEUL, RIEUL, VOWEL];
	const LETTER = { L: RIEUL, R: RIEUL, M: CONSONANT, N: CONSONANT };
	const SKIP = ")]}>\"'”’」』》〉*";

	function pairOf(a, b) {
		for (const p of PAIRS) {
			if (a == p[0] && b == p[1]) return [a, b];
			if (a == p[1] && b == p[0]) return [b, a];
		}
		if (a.startsWith("이었") && b == "였" + a.slice(2)) return [a, b];
		if (b.startsWith("이었") && a == "였" + b.slice(2)) return [b, a];
		if (a == "이" + b || a == "으" + b) return [a, b];
		if (b == "이" + a || b == "으" + a) return [b, a];
		return null;
	}

	function hangulSound(code) {
		const jong = (code - 0xAC00) % 28;
		if (jong == 0) return VOWEL;
		if (jong == 8) return RIEUL;
		return CONSONANT;
	}

	function numberSound(digits) {
		const last = digits.charCodeAt(digits.length - 1) - 48;
		if (last != 0) return DIGIT[last];
		const zeros = digits.length - digits.replace(/0+$/, "").length;
		if (zeros == digits.length) return CONSONANT; // 영
		if (zeros % 4 != 0) return CONSONANT; // 십, 백, 천
		if (zeros == 12) return VOWEL; // 조
		return CONSONANT; // 만, 억
	}

	function latinSound(word) {
		if (word.length <= 4 && word == word.toUpperCase()) return LETTER[word[word.length - 1]] ?? VOWEL;
		const w = word.toLowerCase();
		if (/(ng|m|n|ne|me|ck)$/.test(w)) return CONSONANT;
		if (/(l|le)$/.test(w)) return RIEUL;
		if (/[aeiouyw]$|[rsxzfvh]$/.test(w)) return VOWEL;
		return UNKNOWN;
	}

	function finalSound(text) {
		let end = text.length;
		while (end > 0 && SKIP.includes(text[end - 1])) end--;
		if (end == 0) return UNKNOWN;
		const ch = text[end - 1];
		const code = ch.charCodeAt(0);
		if (code >= 0xAC00 && code <= 0xD7A3) return hangulSound(code);
		if (ch == "%") return VOWEL;
		if (ch >= "0" && ch <= "9") return numberSound(/[0-9][0-9,]*$/.exec(text.slice(0, end))[0].replace(/,/g, ""));
		if (/[A-Za-z]/.test(ch)) return latinSound(/[A-Za-z]+$/.exec(text.slice(0, end))[0]);
		return UNKNOWN;
	}

	function resolve(text) {
		if (!text || typeof text != "string" || text.indexOf("{") < 0) return text;
		let out = "";
		let last = 0;
		MARKER.lastIndex = 0;
		let m;
		while ((m = MARKER.exec(text)) != null) {
			const pair = pairOf(m[1], m[2]);
			out += text.slice(last, m.index);
			last = m.index + m[0].length;
			if (!pair) {
				out += m[0];
				continue;
			}
			const [cons, vow] = pair;
			const sound = finalSound(out);
			if (sound == VOWEL) out += vow;
			else if (sound == CONSONANT) out += cons;
			else if (sound == RIEUL) out += cons.startsWith("으로") ? vow : cons;
			else if (cons.endsWith(vow)) out += "(" + cons.slice(0, cons.length - vow.length) + ")" + vow;
			else out += cons + "(" + vow + ")";
		}
		return out + text.slice(last);
	}

	function finalize(text) {
		return TranslationLanguage === "KR" ? resolve(text) : text;
	}

	const columns = (ch) => (/[ᄀ-ᇿ　-鿿가-힯！-｠￠-￦]/.test(ch) ? 2 : 1);
	const units = (word) => word.match(/\{[가-힣]+\/[가-힣]+\}|[\s\S]/gu) || [];
	const unitColumns = (u) => (u.length > 1 && u[0] == "{" ? 2 : columns(u));

	function wrap(str, maxColumns) {
		const lines = [];
		for (const paragraph of str.replace(/\\n/g, "\n").split("\n")) {
			let line = "";
			let lineColumns = 0;
			let started = false;
			for (const word of paragraph.split(" ")) {
				const us = units(word);
				let wordColumns = 0;
				for (const u of us) wordColumns += unitColumns(u);
				if (started && lineColumns + 1 + wordColumns > maxColumns) {
					lines.push(line);
					line = "";
					lineColumns = 0;
					started = false;
				}
				if (started) {
					line += " ";
					lineColumns += 1;
				}
				if (wordColumns > maxColumns - lineColumns) {
					for (const u of us) {
						const w = unitColumns(u);
						if (lineColumns > 0 && lineColumns + w > maxColumns) {
							lines.push(line);
							line = "";
							lineColumns = 0;
						}
						line += u;
						lineColumns += w;
					}
				} else {
					line += word;
					lineColumns += wordColumns;
				}
				started = true;
			}
			lines.push(line);
		}
		return lines.join("\n");
	}

	// ---------- Translation file (TranslationTextParser, keeping leading spaces) ----------
	function parseValue(line) {
		return line == undefined || !line.trim() ? "" : line;
	}

	function parseTranslationText(text) {
		const textTranslationMap = new Map();
		const tagTranslationMap = new Map();
		const lines = text.split(/\r?\n/);
		for (let i = 0; i < lines.length; i++) {
			const line = lines[i].trimStart();
			if (line.startsWith("-")) textTranslationMap.set(line.slice(1).trimStart(), parseValue(lines[++i]));
			else if (line.startsWith("::")) tagTranslationMap.set(line.slice(2).trimStart(), parseValue(lines[++i]));
		}
		return { textTranslationMap, tagTranslationMap };
	}

	const state = { translation: "not loaded", engine: "native" };
	globalThis.KDKoTranslation = { resolve, finalize, wrap, parseTranslationText, state };

	// ---------- 1. Overwrite the KR translation ----------
	try {
		const url = KDModFiles[KinkyDungeonRootDirectory + "Text_KinkyDungeon_KR.txt"];
		if (!url) throw new Error("Text_KinkyDungeon_KR.txt is not registered");
		const res = await fetch(url);
		if (!res.ok) throw new Error("reading Text_KinkyDungeon_KR.txt failed: " + res.status);
		const parsed = parseTranslationText(await res.text());
		textProvider.getTranslationService(textProvider.defaultGroupId).setTranslation("KR", parsed);
		state.translation = parsed.tagTranslationMap.size + " key entries";
	} catch (e) {
		console.warn(TAG, "kept the game's own KR translation:", e && e.message || e);
	}

	// ---------- 2. Korean text engine, unless the game has it ----------
	if (typeof KDFinalizeDisplayText !== "function") {
		const hooked = [];
		// The targets are top-level function declarations of out/main.js, so they
		// are properties of the global object, and every caller looks them up
		// there by name (none keeps a reference to the function).
		const hook = (name, make) => {
			try {
				const base = globalThis[name];
				if (typeof base !== "function") throw new Error("not a function");
				globalThis[name] = make(base);
				hooked.push(name);
			} catch (e) {
				console.warn(TAG, "cannot hook " + name + ":", e && e.message || e);
			}
		};
		hook("DrawTextVisKD", (base) => function (Container, Map, id, Params) {
			if (TranslationLanguage === "KR" && Params && typeof Params.Text == "string" && Params.Text.indexOf("{") >= 0) {
				Params = Object.assign({}, Params, { Text: resolve(Params.Text) });
			}
			return base.call(this, Container, Map, id, Params);
		});
		for (const name of ["KinkyDungeonSendTextMessage", "KinkyDungeonSendActionMessage"]) {
			hook(name, (base) => function (priority, text, ...rest) {
				return base.call(this, priority, finalize(text), ...rest);
			});
		}
		hook("KinkyDungeonWordWrap", (base) => function (str, maxWidthTranslate, maxWidthEnglish) {
			if (TranslationLanguage === "KR" && typeof str == "string"
				&& KinkyDungeonDetectLanguageForMaxWidth(str, maxWidthTranslate, maxWidthEnglish) == maxWidthTranslate) {
				return wrap(str, maxWidthTranslate * 2);
			}
			return base.apply(this, arguments);
		});
		state.engine = "added (" + hooked.join(", ") + ")";
	}
	console.info(TAG + " translation " + state.translation + "; Korean text engine " + state.engine);
})();
