# Make 구현 가이드 (비교용 워크플로우)

n8n의 `Compare (no-code)` 워크플로우와 **같은 시작 이벤트, 핵심 액션, 분기 조건, 최종 결과**를 Make 시나리오로 만드는 순서이다.
Make 화면의 메뉴 이름은 버전에 따라 조금 다를 수 있다.

| 맞출 요소 | 값 |
|---|---|
| 시작 이벤트 | 웹훅으로 `{"text": "한국어 자막(한 줄 = 자막 1개)"}` 수신 |
| 핵심 액션 | Codyssey API `gpt-5.4-mini`에 [비교용 프롬프트](workflow/compare-system-prompt.txt)로 교정·번역 요청 |
| 분기 조건 | AI가 준 `corrected_count`가 0보다 크면 "교정 있음", 0이면 "교정 없음" |
| 최종 결과 | `{status, corrected_count, changes, ko_srt, en_srt, zh_srt}` JSON 응답 |

## 시나리오 구성 (모듈 순서)
`Webhooks: Custom webhook` → `JSON: Create JSON` → `HTTP: Make a request` → `JSON: Parse JSON` → `Router`
- 경로 1 (필터 "교정 있음"): `JSON: Create JSON` → `Webhooks: Webhook response`
- 경로 2 (필터 "교정 없음"): `JSON: Create JSON` → `Webhooks: Webhook response`

## 1. Custom webhook (트리거)
1. 새 시나리오에서 **Webhooks → Custom webhook**을 추가하고 **Add**로 웹훅을 만든다. 이름: `subtitle-compare`
2. 나온 주소(`https://hook.<지역>.make.com/...`)를 복사한다.
3. 모듈이 "데이터 구조를 기다리는 중"일 때, 터미널에서 한 번 보내 구조를 알려 준다.
   ```bash
   cd "$HOME/Downloads/Codyssey/AI 도구 학습/AI Agent에게 일 제대로 시키는 법 배우기/subtitle-n8n-tool"
   ./compare-test.sh "https://hook.<지역>.make.com/..." make
   ```
   첫 요청은 구조 확인용이라 응답이 이상해도 괜찮다. 모듈에 `text` 항목이 보이면 된다.

## 2. Create JSON (요청 본문 만들기)
자막에는 줄바꿈과 따옴표가 들어 있어서 HTTP 본문에 `{{1.text}}`를 바로 넣으면 JSON이 깨진다. 그래서 Create JSON 모듈로 본문을 만든다.
1. **JSON → Create JSON** 추가 → Data structure **Add** → **Generate** → 아래를 붙여넣는다.
   ```json
   {"model":"gpt-5.4-mini","messages":[{"role":"system","content":"x"},{"role":"user","content":"x"}]}
   ```
2. 값 채우기
   - `model`: `gpt-5.4-mini`
   - `messages` 1번: role `system`, content에 [compare-system-prompt.txt](workflow/compare-system-prompt.txt) 내용 전체 붙여넣기
   - `messages` 2번: role `user`, content에 웹훅의 `text` 매핑

## 3. HTTP: Make a request (생성형 AI 액션)
- URL: `https://copa.codyssey.kr/v1/chat/completions`
- Method: `POST`
- Headers: `Authorization` = `Bearer sk-cody-...` (캡처할 때 반드시 가린다)
- Body type: Raw, Content type: `JSON (application/json)`
- Request content: 2번 모듈의 `JSON string` 매핑
- Parse response: **Yes**

## 4. Parse JSON (AI 결과 꺼내기)
- JSON string: 3번 모듈 `Data → choices → message → content` 매핑 (첫 번째 항목)
- Data structure: **Generate**에 아래를 붙여넣는다.
  ```json
  {"corrected_count":0,"changes":"","ko_srt":"","en_srt":"","zh_srt":""}
  ```

## 5. Router와 필터 (조건 분기)
- 경로 1 필터 이름 `교정 있음`: 조건 `4. corrected_count` / **Numeric operators: Greater than** / `0`
- 경로 2 필터 이름 `교정 없음`: 조건 `4. corrected_count` / **Numeric operators: Equal to** / `0`

## 6. 경로마다 응답 보내기 (최종 결과)
각 경로에 같은 구조로 만든다. `status` 값만 다르다.
1. **JSON → Create JSON**, Data structure Generate:
   ```json
   {"status":"","corrected_count":0,"changes":"","ko_srt":"","en_srt":"","zh_srt":""}
   ```
   - `status`: 경로 1은 `교정 있음`, 경로 2는 `교정 없음`
   - 나머지 5개는 4번 모듈의 같은 이름 항목을 매핑
2. **Webhooks → Webhook response**: Status `200`, Body = 바로 앞 Create JSON의 `JSON string`, Custom headers에 `Content-Type` = `application/json`

## 7. 자동 실행 켜기와 테스트
1. 시나리오를 저장하고 왼쪽 아래 스케줄 스위치를 **ON**, 실행 방식은 **Immediately (데이터가 들어오는 즉시)**로 둔다.
2. 터미널에서 같은 두 입력을 보낸다.
   ```bash
   ./compare-test.sh "https://hook.<지역>.make.com/..." make
   ```
   기대 결과:
   ```
   make typo  -> 교정 있음  (corrected_count=2)
   make clean -> 교정 없음  (corrected_count=0)
   ```
3. 결과 파일은 `out/compare-make-typo.json`, `out/compare-make-clean.json`에 저장된다.

## 캡처할 것 ([캡처목록](images/캡처목록.md)의 p1-make-*)
- 시나리오 전체 화면 (모듈과 Router가 모두 보이게)
- History에서 typo 실행 상세: 경로 1만 지나간 화면
- History에서 clean 실행 상세: 경로 2만 지나간 화면
- 한 번 실행에 쓴 크레딧(operations) 수가 보이는 화면
