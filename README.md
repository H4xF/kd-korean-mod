# kd-korean-mod

[Kinky Dungeon](https://github.com/Ada18980/KinkiestDungeon)(Kinkiest Dungeon)의 **비공식** 한국어 번역 모드입니다. 원작자 Ada18980이나 Strait Laced Games LLC가 만들거나 보증한 것이 아닙니다. 원작은 성인용 게임입니다.

*Unofficial Korean translation mod for Kinky Dungeon. Kinky Dungeon is by Strait Laced Games LLC; this project is not affiliated with or endorsed by them. Free of charge.*

- 게임 텍스트 28,605개 항목을 한국어로 바꿉니다.
- 앞말에 맞춰 조사를 고릅니다(`수갑이`, `포로가`, `밧줄로`).
- 한국어 문장을 글자 중간이 아니라 띄어쓰기에서 줄바꿈합니다.
- 언어가 `KR`일 때만 동작하고 다른 언어는 건드리지 않습니다.

## 설치

1. [`dist/ko-translation.zip`](dist/ko-translation.zip)을 내려받습니다. **압축은 풀지 않습니다.**
2. 게임 첫 화면 오른쪽 아래의 언어 단추(`EN`)를 `KR`이 나올 때까지 누른 뒤 게임을 다시 시작합니다(브라우저는 새로고침).
3. 모드를 불러옵니다.
   - **브라우저판:** 첫 화면의 `Mods`(모드) → `Load Mod .zip`(모드 .zip 불러오기)에서 zip을 고르고, 뒤로 가기를 누릅니다.
   - **설치판(Windows, Linux):** 게임 폴더의 `Mods` 폴더에 zip을 넣습니다. 폴더가 없으면 만듭니다. 위의 브라우저판 방법도 쓸 수 있습니다.
   - **설치판(macOS):** 게임 앱(`.app`)과 같은 폴더에 `KDMods` 폴더를 만들어 zip을 넣습니다.

모드는 `Mods` 화면에서 뒤로 가거나 게임을 시작할 때 실행되므로, 그 전의 첫 화면에는 게임에 원래 들어 있는 번역이 보입니다.

지우려면 `Mods` 화면에서 모드를 삭제하거나 폴더에서 zip을 지우고 게임을 다시 시작합니다.

### 알려진 한계

- 게임 코드에 영어로 박혀 있는 일부 문구(전투 중 떠오르는 `sp`, `Accept` 단추 등)는 모드만으로 바꿀 수 없어 영어로 남습니다. `patches/202`가 이 문구를 다룹니다.
- 후원자가 쓴 소개글은 원문을 존중해 영어 그대로 둡니다.
- 이 모드가 번역한 뒤에 게임이 영어 원문을 바꾼 항목은 이전 내용의 번역으로 보일 수 있습니다.

## 저장소 구성

| 경로 | 내용 |
|---|---|
| `dist/ko-translation.zip` | 바로 설치할 수 있는 모드 |
| `mod/` | 모드 정보(`mod.json`)와 실행 코드(`init.ks`) |
| `data/kr-entries.json` | 번역 정본. 항목마다 영어 원문(`en`)과 한국어(`ko`) |
| `data/` 나머지 | 실행 중 생기는 항목, `patches/`가 더하는 항목, 자리표시자 검사 예외 |
| `docs/STYLE_GUIDE.md` | 번역 지침과 용어 |
| `build.py`, `tools/` | 빌드와 테스트 |
| `patches/` | 게임 소스에 직접 적용하는 참고용 패치 |

## 빌드와 테스트

Python 3과 git이 필요하고, 테스트에는 Node.js가 필요합니다. 번역의 기준이 된 게임 커밋을 받아서 빌드합니다.

```sh
git clone --filter=blob:none --no-checkout https://github.com/Ada18980/KinkiestDungeon game
git -C game sparse-checkout set Game Screens Scripts
git -C game checkout d665a288d
python3 build.py game          # out/ko-translation.zip, out/report.json
node tools/test_engine.js
```

다른 커밋에서는 번역 뒤에 영어 원문이 바뀐 항목이 있으면 빌드가 멈추고 그 목록을 보여 줍니다.

## 패치

모드를 쓰는 데는 필요 없습니다. 게임 소스를 직접 빌드하는 사람과 원본 저장소에 제안할 때를 위한 참고 자료입니다. 게임 커밋 `562747129`에서 만들었고, 번호 순서대로 `git apply`로 적용합니다.

| 패치 | 내용 | 이 모드에서는 |
|---|---|---|
| `200-kr-text-engine` | 조사 표지(`{이/가}` 등) 처리와 띄어쓰기 단위 줄바꿈 | 같은 기능이 들어 있음 |
| `201-mod-configs-button-text` | 모드 설정 단추를 번역할 수 있게 함 | 패치 없이도 번역됨 |
| `202-hardcoded-ui-text` | 코드에 박힌 영어 문구를 번역할 수 있게 함 | 없으면 해당 문구가 영어로 남음 |
| `203-translation-value-leading-space` | 번역문의 앞 공백을 보존함 | 같은 기능이 들어 있음 |

번역문에는 조사 표지가 들어 있습니다. `200`의 기능이 없는 게임에 번역 파일만 넣으면 `{이/가}`가 화면에 그대로 보입니다.

## 이후 작업과 기여

이 저장소는 완성된 결과를 공개하는 정적 저장소이며 활발히 개발하지 않습니다. 이후의 번역 작업은 다른 기여자와 마찬가지로 [원본 저장소](https://github.com/Ada18980/KinkiestDungeon)를 포크해 PR로 이어 갈 예정입니다. 번역에 참여하고 싶다면 원본의 [CONTRIBUTING.md](https://github.com/Ada18980/KinkiestDungeon/blob/5.5/.github/CONTRIBUTING.md)를 먼저 읽어 주세요.

번역과 코드 작업에는 AI 도구의 도움을 받았습니다.

## 출처와 이용 조건

Kinky Dungeon과 그 영어 원문, 코드의 권리는 **Strait Laced Games LLC**에 있습니다. 이 저장소의 `data/`에는 게임의 영어 원문이, `dist/`의 번역 파일에는 게임에 원래 있던 한국어 번역 파일이, `patches/`에는 게임 코드의 일부가 들어 있습니다. 게임 전체 소스나 그림, 소리는 들어 있지 않습니다.

[원본 README의 조건](https://github.com/Ada18980/KinkiestDungeon#readme)에 따라 이 모드는 무료로 배포합니다. 다시 배포할 때도 돈을 받거나 접근을 제한하지 말고, Strait Laced Games LLC를 출처로 밝혀 주세요.
