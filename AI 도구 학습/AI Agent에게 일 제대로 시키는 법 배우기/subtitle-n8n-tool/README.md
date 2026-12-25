# 한국어 자막 → KO / EN / ZH SRT 자동 생성 (n8n)

브라우저 폼에 한국어 자막을 붙여넣으면 `subtitles.zip`이 다운로드됩니다. zip 안에는 맞춤법·문법을 교정한 한국어 SRT와, 20대 여성의 친근하고 자연스러운 말투로 번역한 영어·중국어 SRT가 들어 있습니다.

## 사용법 (폼)
1. Docker Desktop을 켭니다.
2. 브라우저에서 **http://localhost:5678/form/subtitle-form** 을 엽니다.
3. 자막을 붙여넣고 중국어 종류(간체/번체)를 고른 뒤 Submit합니다.
4. 잠시 기다리면 `subtitles.zip`(`subtitle.ko.srt`, `subtitle.en.srt`, `subtitle.zh.srt`)이 다운로드됩니다.

## 입력 규칙
- 빈 줄이 있으면 빈 줄로 구분된 덩어리 하나가 자막 1개입니다. 덩어리 안의 두 줄은 한 자막의 2줄 표시입니다.
- 빈 줄이 없으면 한 줄이 자막 1개입니다.
- 타임코드(`00:00:12,000 --> 00:00:15,500`)를 적은 자막은 그 시간을 그대로 씁니다.
- 타임코드가 없는 자막은 글자 수 기준(글자당 0.15초 + 0.8초, 최소 1.5초, 최대 7초)으로 시간을 자동 배정하고 0초에서 이어 붙입니다.

## 동작 원칙
- **한국어 SRT:** 맞춤법·띄어쓰기·문법만 교정합니다. 의미, 말투, 단어 선택, 줄바꿈은 유지하고, 이미 맞는 자막은 그대로 둡니다.
- **영어·중국어:** 교정된 한국어를 기준으로 전체 대본 문맥을 보고 번역하되, 자막 id마다 번역 1개를 받습니다. 누락된 id가 있으면 오류로 중단합니다(깨진 SRT를 내보내지 않음).
- **모델:** `gpt-5.4-mini` (`src/parse.js`의 `MODEL`), Codyssey API(`https://copa.codyssey.kr/v1/chat/completions`)로 호출합니다.
- Codyssey API는 JSON 모드(`response_format`)를 지원하지 않아서, 프롬프트로 JSON만 출력하게 하고 `build-srt.js`에서 코드 블록이나 앞뒤 텍스트를 걸러 낸 뒤 파싱합니다.

> 다른 컴퓨터에서 다시 실행하려면 [복원가이드.md](복원가이드.md)를 본다.

## 구성
- `docker-compose.yml` — n8n 컨테이너 (`subtitle-n8n`, 포트 5678, 데이터는 `n8n_data` 볼륨)
- `workflow/subtitle-form.n8n.json` — 브라우저 폼 워크플로우 (기본 사용)
- `workflow/subtitle-webhook.n8n.json` — 터미널/자동화용 웹훅 API 워크플로우 (선택)
- `workflow/subtitle-compare.n8n.json` — Code 노드 없는 비교용 워크플로우 (`POST /webhook/compare`, Make와 비교할 때 사용)
- `prompts/compare-system-prompt.txt` — 비교용 워크플로우와 Make가 함께 쓰는 AI 프롬프트
- `compare-test.sh` — `samples/typo.txt`, `samples/clean.txt`를 비교용 웹훅에 보내 두 경로를 확인
- `src/parse.js`, `src/build-srt.js`, `src/make-files.js` — Code 노드 원본. 수정 후 `python3 build_workflow.py`로 JSON을 다시 만들고 n8n에 다시 import합니다.
- `send.sh` — 웹훅 API로 txt 파일을 보내고 SRT 3개로 저장
- `samples/sample.txt` — 입력 예시

n8n은 Form Trigger와 Respond to Webhook 노드를 한 워크플로우에 함께 둘 수 없어서 폼과 웹훅을 두 워크플로우로 나눴습니다.

폼 흐름: `Subtitle Form` → `Parse & Build Request` → `Translate (OpenAI)` → `Validate & Build SRT` → `교정 있음?`(IF)
- 교정 있음: `교정내역 포함 파일 만들기` → `Zip (SRT 3개 + 교정내역)` → `완료 - 교정 있음` (zip에 `corrections.txt` 포함)
- 교정 없음: `SRT 파일 만들기` → `Zip (SRT 3개)` → `완료 - 교정 없음`

## 처음 설치 (새 컴퓨터)
```bash
docker compose up -d
docker exec subtitle-n8n n8n import:workflow --input=/import/subtitle-form.n8n.json
```
1. http://localhost:5678 에서 owner 계정을 만듭니다.
2. Credentials에 OpenAI 타입으로 Codyssey 가상 키(`sk-cody-...`)를 추가하고 `Translate (OpenAI)` 노드에서 선택합니다. 크레덴셜 화면의 연결 테스트는 api.openai.com으로 하기 때문에 실패로 나와도 정상입니다.
3. 워크플로우를 저장하고 Publish합니다.

## 웹훅 API (선택, 터미널용)
```bash
./send.sh http://localhost:5678/webhook/subtitle samples/sample.txt ./out
```
POST만 받습니다. 브라우저 주소창에 넣으면 GET이라 404가 나는 것이 정상입니다.

## 한계
- 자막 500개 초과 시 오류가 납니다. 긴 영상은 나눠서 보내세요.
- 자동 배정 시간은 추정치라 실제 음성과 어긋날 수 있습니다. 정확한 싱크가 필요하면 타임코드를 함께 적으세요.
