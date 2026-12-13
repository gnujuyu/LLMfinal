# SAVY | LLM 기말 프로젝트

정유정 · 20231439

스크린샷의 글자와 시각적 단서로 캡처를 분류하고 검색합니다. 보관함에 저장된 정보를 근거로 질문에 답하고, 가격·날짜 조건을 비교할 수 있습니다.

## 실행 환경

Windows 10/11, Python 3.10 이상, Windows PowerShell, Chrome 또는 Edge. OCR은 Windows 내장 OCR을 사용하며, 한글 OCR에는 Windows 한국어 OCR 언어 기능이 필요합니다. 앱은 실행한 PC에서 로컬 웹으로 열립니다.

### 1. 설치 및 실제 보관함 열기

GitHub에서 저장소를 내려받은 뒤 PowerShell에서 `LLMfinal` 폴더로 이동합니다.

```powershell
python -m pip install -r requirements.txt
python -B app.py
```

브라우저에서 http://127.0.0.1:8503/ 을 엽니다. 종료는 터미널에서 Ctrl+C입니다. 실제 웹앱 보관함에서 백업한 캡처 130장과 저장된 분류·태그가 기본 보관함에 표시됩니다.

### 2. 기능 확인

- 보관함에서 카테고리를 선택해 실제 캡처와 저장된 태그를 확인합니다.
- 검색창에 `차돌박이`를 입력하거나, `5만원 이하 니트는?`를 입력해 **질문하기**로 가격 조건을 확인합니다.
- 이 DB는 전체 보관함의 스냅샷입니다. 발표의 분류 실험은 [검증 기록](validation/README.md)을 참고하세요. DB에는 원본 이미지와 OCR 텍스트가 포함되어 있으므로 계정명·개인 기록 등을 확인하고 교수님에게만 열람 권한을 부여하는 방식을 권장합니다.

### 3. VLM 이미지 분석과 Gemini 근거 답변

기본 서버를 종료한 뒤 아래 명령으로 실행합니다. 키는 PowerShell 프롬프트에 입력하고 브라우저에서 http://127.0.0.1:8504/ 을 엽니다.

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\start-factchat.ps1
```

FactChat 사용 권한이 있는 API 키가 필요합니다. 기본 모델은 Gemini 3.5 Flash-Lite입니다. 새 이미지 업로드로 VLM 분류·시각 태그를 확인할 수 있습니다. `Countdown Fantasy는 언제 어디서 열려?`를 **질문하기**로 보내면 저장된 근거를 활용하는 답변 흐름을 확인할 수 있습니다. 모델 권한과 이미지 분석 연결을 점검하려면 위 명령 뒤에 각각 `-CheckModels`, `-CheckImages`를 붙여 따로 실행합니다.

### 4. MiniLM 의미 검색 사용

의미 검색을 확인할 경우, 인터넷이 연결된 환경에서 아래 명령으로 라이브러리와 모델을 설치하고 서버를 다시 실행합니다. 앱은 설치된 모델 캐시를 사용합니다.

```powershell
python -m pip install "torch>=2.6,<3" "transformers>=4.49,<5"
python -c "from transformers import AutoTokenizer, AutoModel; n='sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2'; AutoTokenizer.from_pretrained(n); AutoModel.from_pretrained(n)"
```

## 제출 파일

- `app.py`, `index.html` — 웹 서버, API, 웹 인터페이스
- `search_engine.py`, `semantic_search.py`, `savy_features.py` — 분류, 검색, 정보 추출·비교·연결
- `ocr.ps1`, `start-factchat.ps1`, `check_factchat.py` — OCR과 FactChat 실행·점검
- `captures.sqlite3` — 실제 캡처 130장과 저장된 메타데이터
- `samples/` — 실제 캡처 130장의 이미지 파일과 메타데이터 목록. 웹앱은 같은 이미지가 들어 있는 DB를 기본으로 사용합니다.
- `SAVY_최종발표자료.pdf` — 최종 발표 슬라이드

기본 실행은 API 키 없이 가능합니다. 저장된 캡처와 태그 탐색 및 앱의 가격 조건 비교를 확인할 수 있습니다. 새 VLM 분석과 Gemini 문장 생성에는 실행하는 사람의 FactChat 키가 필요합니다.
