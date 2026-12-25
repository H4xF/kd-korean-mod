// Tests for ../mod/init.ks: the Korean particle engine (a port of
// Scripts/TextKorean.ts in patches/200-kr-text-engine.patch, whose test
// cases are reused verbatim below), the translation-file parser and how
// init.ks installs itself into a game.
// Usage: node tools/test_engine.js   (no dependencies)
"use strict";
const fs = require("fs");
const path = require("path");
const vm = require("vm");

const SRC = fs.readFileSync(path.join(__dirname, "..", "mod", "init.ks"), "utf8");
const TXT_KEY = "Game/Text_KinkyDungeon_KR.txt";

let failures = 0;
let count = 0;
function eq(name, actual, expected) {
	count++;
	const ok = actual === expected;
	if (!ok) failures++;
	console.log((ok ? "ok   " : "FAIL ") + name + " -> " + JSON.stringify(actual) + (ok ? "" : "   expected " + JSON.stringify(expected)));
}

/** A fake game: the globals init.ks uses, recording what happens to them. */
function makeGame(opts = {}) {
	const log = { warn: [], info: [], set: [], drawn: [], sent: [], wrapped: [] };
	const files = opts.files || {};
	const ctx = {
		console: { log() {}, info: (m) => log.info.push(String(m)), warn: (...m) => log.warn.push(m.join(" ")) },
		TranslationLanguage: opts.lang || "KR",
		KinkyDungeonRootDirectory: "Game/",
		KDModFiles: Object.fromEntries(Object.keys(files).map((k) => [k, "blob:" + k])),
		fetch: async (url) => ({ ok: true, text: async () => files[url.replace(/^blob:/, "")] }),
		textProvider: {
			defaultGroupId: "default",
			getTranslationService: (g) => ({ setTranslation: (lang, res) => log.set.push({ g, lang, res }) }),
		},
		KinkyDungeonDetectLanguageForMaxWidth: (str, t, e) => (/[가-힣]/.test(str) ? t : e),
		DrawTextVisKD: (c, m, id, Params) => { log.drawn.push(Params); return [0, 0]; },
		KinkyDungeonSendTextMessage: (p, text) => { log.sent.push(text); return true; },
		KinkyDungeonSendActionMessage: (p, text) => { log.sent.push(text); return true; },
		KinkyDungeonWordWrap: (str) => { log.wrapped.push(str); return "ORIGINAL"; },
	};
	if (opts.native) ctx.KDFinalizeDisplayText = (t) => t;
	for (const k of opts.missing || []) delete ctx[k];
	ctx.globalThis = ctx;
	vm.createContext(ctx);
	return { ctx, log, run: () => vm.runInContext(SRC, ctx, { filename: "init.ks" }) };
}

(async () => {
	// ---------- 1. Engine (cases from patch/200 tools/test_kr_text_engine.js) ----------
	const g = makeGame();
	await g.run();
	const kctx = g.ctx;
	const K = kctx.KDKoTranslation;
	const R = (s) => K.resolve(s);
	const F = (s) => K.finalize(s);
	console.log("== josa ==");
	eq("vowel-final 고양이 을/를", R("고양이{을/를}"), "고양이를");
	eq("consonant-final 밧줄 을/를", R("밧줄{을/를}"), "밧줄을");
	eq("consonant-final 수갑 이/가", R("수갑{이/가}"), "수갑이");
	eq("vowel-final 메이드 이/가", R("메이드{이/가}"), "메이드가");
	eq("ㄹ-final 밧줄 으로/로", R("밧줄{으로/로}"), "밧줄로");
	eq("consonant-final 수갑 으로/로", R("수갑{으로/로}"), "수갑으로");
	eq("vowel-final 체인 은/는 (인 = ㄴ)", R("체인{은/는}"), "체인은");
	eq("ㄹ-final 엘프 ... 벨트 과/와", R("벨트{과/와}"), "벨트와");
	eq("reversed order {를/을}", R("고양이{를/을}"), "고양이를");
	eq("이나/나 after consonant", R("검{이나/나}"), "검이나");
	eq("이랑/랑 after vowel", R("마녀{이랑/랑}"), "마녀랑");
	eq("이라/라 after ㄹ", R("하늘{이라/라}"), "하늘이라");
	eq("아/야 vocative", R("수진{아/야}"), "수진아");
	eq("이다/다 copula after vowel", R("포로{이다/다}"), "포로다");
	eq("이에요/예요 after consonant", R("수갑{이에요/예요}"), "수갑이에요");
	eq("이었다/였다 after vowel", R("포로{이었다/였다}"), "포로였다");
	eq("으로서/로서 after ㄹ", R("노예{으로서/로서} 일"), "노예로서 일");
	console.log("== digits ==");
	eq("digit 1 (일, ㄹ) 을/를", R("1{을/를}"), "1을");
	eq("digit 2 (이) 을/를", R("2{을/를}"), "2를");
	eq("digit 3 (삼) 이/가", R("3{이/가}"), "3이");
	eq("digit 7 (칠) 으로/로", R("7{으로/로}"), "7로");
	eq("digit 6 (육) 으로/로", R("6{으로/로}"), "6으로");
	eq("10 (십) 이/가", R("10{이/가}"), "10이");
	eq("1000 (천) 을/를", R("1000{을/를}"), "1000을");
	eq("20000 (만) 은/는", R("20000{은/는}"), "20000은");
	eq("1,500 (오) 을/를", R("1,500{을/를}"), "1,500을");
	eq("2.5 (오) 이/가", R("2.5{이/가}"), "2.5가");
	eq("0 (영) 이/가", R("0{이/가}"), "0이");
	eq("50% (퍼센트) 이/가", R("50%{이/가}"), "50%가");
	console.log("== latin ==");
	eq("Latin vowel Ada 이/가", R("Ada{이/가}"), "Ada가");
	eq("Latin n Ann 을/를", R("Ann{을/를}"), "Ann을");
	eq("Latin -ne Jane 은/는", R("Jane{은/는}"), "Jane은");
	eq("Latin l Bell 으로/로", R("Bell{으로/로}"), "Bell로");
	eq("Latin r Peter 와/과", R("Peter{과/와}"), "Peter와");
	eq("Latin acronym HP 이/가", R("HP{이/가}"), "HP가");
	eq("Latin acronym SL 을/를", R("SL{을/를}"), "SL을");
	eq("Latin unknown Bob -> dual", R("Bob{을/를}"), "Bob을(를)");
	console.log("== punctuation / fallback ==");
	eq("trailing ) skipped", R("밧줄(+1){을/를}"), "밧줄(+1)을");
	eq("trailing quote skipped", R("\"고양이\"{을/를}"), "\"고양이\"를");
	eq("trailing ” skipped", R("“수갑”{이/가}"), "“수갑”이");
	eq("unknown (kana) -> dual 을(를)", R("ネコ{을/를}"), "ネコ을(를)");
	eq("unknown -> dual (으)로", R("ネコ{으로/로}"), "ネコ(으)로");
	eq("unknown -> dual (이)나", R("ネコ{이나/나}"), "ネコ(이)나");
	eq("marker at start -> dual", R("{이/가} 있다"), "이(가) 있다");
	eq("space before marker -> dual", R("고양이 {을/를}"), "고양이 을(를)");
	eq("no marker passthrough", R("고양이가 SPEAKER를 묶습니다."), "고양이가 SPEAKER를 묶습니다.");
	eq("${Param} untouched", R("${EName}이 ${you}를"), "${EName}이 ${you}를");
	eq("unknown pair left as is", R("고양이{가/나}"), "고양이{가/나}");
	eq("English braces untouched", R("Use {item} now {a/b}"), "Use {item} now {a/b}");
	eq("multiple markers in one line", R("메이드{이/가} 밧줄{으로/로} 고양이{을/를} 묶고 수갑{과/와} 1{을/를} 씁니다."),
		"메이드가 밧줄로 고양이를 묶고 수갑과 1을 씁니다.");
	eq("consecutive markers {으로/로}{은/는}", R("밧줄{으로/로}{은/는}"), "밧줄로는");
	eq("idempotent", R(R("고양이{을/를}")), "고양이를");
	eq("empty string", R(""), "");
	console.log("== language gate ==");
	eq("KR finalize resolves", F("고양이{을/를}"), "고양이를");
	kctx.TranslationLanguage = "EN";
	eq("EN finalize passthrough", F("고양이{을/를}"), "고양이{을/를}");
	kctx.TranslationLanguage = "CN";
	eq("CN finalize passthrough", F("猫{을/를}"), "猫{을/를}");
	kctx.TranslationLanguage = "KR";
	
	console.log("== wrap ==");
	const W = (s, cols) => K.wrap(s, cols);
	const text = "메이드가 당신의 손목을 등 뒤로 단단히 묶었습니다.";
	const wrapped = W(text, 20);
	console.log("     " + JSON.stringify(wrapped));
	eq("wraps on spaces only", wrapped.split("\n").every((l) => text.includes(l)), true);
	eq("no line exceeds 20 columns", wrapped.split("\n").every((l) => [...l].reduce((a, c) => a + (/[가-힣]/.test(c) ? 2 : 1), 0) <= 20), true);
	eq("no word split", wrapped.replace(/\n/g, " "), text);
	eq("exact output (22 cols would overflow)", wrapped, "메이드가 당신의\n손목을 등 뒤로\n단단히 묶었습니다.");
	eq("short text unchanged", W("짧은 문장", 20), "짧은 문장");
	eq("existing \\n kept", W("첫 줄\n둘째 줄", 20), "첫 줄\n둘째 줄");
	eq("literal \\\\n converted", W("첫 줄\\n둘째 줄", 20), "첫 줄\n둘째 줄");
	eq("over-long word hard-broken", W("가나다라마바사아자차카타파하", 10), "가나다라마\n바사아자차\n카타파하");
	eq("over-long word after short word", W("앞 가나다라마바사아", 10), "앞\n가나다라마\n바사아");
	eq("marker not split by hard break", W("가나다라{을/를}마바", 10), "가나다라{을/를}\n마바");
	eq("mixed ASCII counts as 1 column", W("HP 100 회복 SP 50 회복", 12), "HP 100 회복\nSP 50 회복");

	// ---------- 2. Translation file parser (patch/203 behaviour) ----------
	console.log("== parser ==");
	const P = K.parseTranslationText(":: KDPenalty\n 페널티\n- Hello\n  안녕\n:: Empty\n   \n### comment\n:: Last");
	eq("leading space kept on a key entry", P.tagTranslationMap.get("KDPenalty"), " 페널티");
	eq("leading spaces kept on a text entry", P.textTranslationMap.get("Hello"), "  안녕");
	eq("whitespace-only line is untranslated", P.tagTranslationMap.get("Empty"), "");
	eq("missing last line is untranslated", P.tagTranslationMap.get("Last"), "");
	eq("CRLF lines", K.parseTranslationText(":: A\r\n가\r\n").tagTranslationMap.get("A"), "가");

	// ---------- 3. Installation into a game ----------
	console.log("== (a) game without the engine ==");
	{
		const a = makeGame({ files: { [TXT_KEY]: ":: KDWallBump\n${You}{이/가} 벽에 부딪힙니다.\n" } });
		await a.run();
		eq("KR translation replaced once", a.log.set.length, 1);
		eq("replaced for KR in the default group", a.log.set[0].lang + "/" + a.log.set[0].g, "KR/default");
		eq("bundled entry loaded", a.log.set[0].res.tagTranslationMap.get("KDWallBump"), "${You}{이/가} 벽에 부딪힙니다.");
		const params = { Text: "고양이{을/를} 봅니다", Color: "#fff" };
		a.ctx.DrawTextVisKD(null, null, "id", params);
		eq("drawn text resolved", a.log.drawn[0].Text, "고양이를 봅니다");
		eq("caller's Params untouched", params.Text, "고양이{을/를} 봅니다");
		a.ctx.KinkyDungeonSendTextMessage(1, "수갑{이/가} 잠깁니다", "#fff");
		a.ctx.KinkyDungeonSendActionMessage(1, "밧줄{으로/로} 묶습니다", "#fff");
		eq("text message resolved", a.log.sent[0], "수갑이 잠깁니다");
		eq("action message resolved", a.log.sent[1], "밧줄로 묶습니다");
		eq("Korean wrapped on spaces", a.ctx.KinkyDungeonWordWrap("메이드가 당신의 손목을 등 뒤로 단단히 묶었습니다.", 10, 20), "메이드가 당신의\n손목을 등 뒤로\n단단히 묶었습니다.");
		eq("English left to the game", a.ctx.KinkyDungeonWordWrap("plain english", 10, 20), "ORIGINAL");
		a.ctx.TranslationLanguage = "EN";
		a.ctx.DrawTextVisKD(null, null, "id", { Text: "고양이{을/를}" });
		eq("no resolving once the language is not KR", a.log.drawn[1].Text, "고양이{을/를}");
		eq("no warnings", a.log.warn.length, 0);
		await a.run();
		eq("second copy of the mod does nothing", a.log.set.length, 1);
	}
	console.log("== (b) game with the engine (patch/200) ==");
	{
		const b = makeGame({ native: true, files: { [TXT_KEY]: ":: A\n가\n" } });
		const orig = b.ctx.DrawTextVisKD;
		await b.run();
		eq("translation still replaced", b.log.set.length, 1);
		eq("DrawTextVisKD not wrapped", b.ctx.DrawTextVisKD, orig);
		eq("info says the engine is native", /native/.test(b.log.info.join(" ")), true);
	}
	console.log("== (c) client not set to KR ==");
	{
		let fetched = false;
		const c = makeGame({ lang: "EN", files: { [TXT_KEY]: ":: A\n가\n" } });
		c.ctx.fetch = async () => { fetched = true; return { ok: true, text: async () => "" }; };
		const orig = c.ctx.DrawTextVisKD;
		await c.run();
		eq("nothing replaced", c.log.set.length, 0);
		eq("nothing fetched", fetched, false);
		eq("nothing wrapped", c.ctx.DrawTextVisKD, orig);
		eq("no namespace defined", c.ctx.KDKoTranslation, undefined);
	}
	console.log("== (d) missing pieces ==");
	{
		const d = makeGame({ missing: ["DrawTextVisKD"] });
		await d.run();
		eq("no bundled file: translation left alone", d.log.set.length, 0);
		eq("warns about the file and the hook", d.log.warn.length, 2);
		d.ctx.KinkyDungeonSendTextMessage(1, "수갑{이/가}", "#fff");
		eq("other hooks still installed", d.log.sent[0], "수갑이");
	}

	console.log(`\n${count - failures}/${count} passed`);
	process.exit(failures ? 1 : 0);
})().catch((e) => { console.error(e); process.exit(1); });
