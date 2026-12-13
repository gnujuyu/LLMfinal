# SAVY | LLM 기말 프로젝트

정유정 · 20231439

SAVY는 스크린샷 속 글자와 이미지의 특징을 활용해 캡처를 분류하고 검색하는 웹앱입니다. 보관함에 저장된 정보를 바탕으로 질문에 답하고, 가격이나 날짜를 비교할 수 있습니다.

## 실행 환경

Windows 10 또는 11에서 Python 3.10 이상, Windows PowerShell, Chrome 또는 Edge를 사용합니다. 화면 속 글자를 읽는 데는 Windows 내장 OCR을 사용합니다. 한글을 인식하려면 Windows의 한국어 OCR 언어 기능이 필요합니다. 웹앱은 실행한 PC의 브라우저에서 열 수 있습니다.

### 1. 설치 및 기본 실행

GitHub에서 저장소를 내려받은 뒤 PowerShell에서 `LLMfinal` 폴더로 이동합니다.

```powershell
python -m pip install -r requirements.txt
python -B app.py
```

브라우저에서 기본 실행 주소인 [http://127.0.0.1:8503/](http://127.0.0.1:8503/)을 열면 실제 보관함에서 백업한 캡처 130장과 저장된 분류·태그를 확인할 수 있습니다. 종료하려면 앱을 실행한 PowerShell 창에서 `Ctrl+C`를 누르세요.

### 2. 기능 확인

- 보관함에서 카테고리를 선택해 실제 캡처와 저장된 태그를 확인합니다.
- 검색창에서 `차돌박이`를 검색해 보세요. 가격 조건을 확인하려면 `5만원 이하 니트는?`를 입력한 뒤 **질문하기**를 누르세요.
- DB는 제출 당시 보관함을 백업한 파일이며, 원본 이미지와 OCR로 읽은 텍스트가 포함되어 있습니다. 발표에서 비교한 50장의 분류 결과는 [검증 기록](validation/README.md)에서 확인할 수 있습니다.

### 3. VLM 이미지 분석과 Gemini 근거 답변

기본 서버가 실행 중이면 종료한 뒤, PowerShell에서 아래 명령을 실행하세요. 입력 안내가 나오면 FactChat API 키를 입력하고, 브라우저에서 [http://127.0.0.1:8504/](http://127.0.0.1:8504/)을 여세요.

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\start-factchat.ps1
```

FactChat 사용 권한이 있는 API 키가 필요합니다. 기본 모델은 Gemini 3.5 Flash-Lite입니다. 새 이미지를 올리면 VLM이 분류하고 시각 태그를 만드는 과정을 확인할 수 있습니다. `Countdown Fantasy는 언제 어디서 열려?`를 입력하고 **질문하기**를 누르면 저장된 캡처를 근거로 생성한 답변을 확인할 수 있습니다. 모델 권한과 이미지 분석 연결을 점검하려면 위 명령 뒤에 각각 `-CheckModels`, `-CheckImages`를 붙여 따로 실행합니다.

### 4. MiniLM 의미 검색 사용

의미 검색을 사용하려면 인터넷에 연결된 상태에서 아래 명령으로 라이브러리와 모델을 준비한 뒤 서버를 다시 실행하세요. 앱은 PC에 저장된 모델을 불러옵니다.

```powershell
python -m pip install "torch>=2.6,<3" "transformers>=4.49,<5"
python -c "from transformers import AutoTokenizer, AutoModel; n='sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2'; AutoTokenizer.from_pretrained(n); AutoModel.from_pretrained(n)"
```

## 50장 분류 비교 결과

선정한 캡처 50장의 기준 분류와 두 방식의 결과를 비교했습니다.

| 비교 방식 | 기준 분류와 일치 |
| --- | ---: |
| OCR 텍스트 기반 분류 | 25/50장 (50%) |
| OCR과 VLM을 활용한 저장 결과 | 44/50장 (88%) |

[장별 비교 결과 CSV](validation/results-50.csv)에서 각 캡처의 기준 분류, OCR 분류, OCR+VLM 저장 결과를 대조할 수 있습니다. [검증 기록](validation/README.md)에는 집계 기준을 정리했습니다.

## 제출 파일

- `app.py`, `index.html` — 웹 서버, API, 웹 인터페이스
- `search_engine.py`, `semantic_search.py`, `savy_features.py` — 분류, 검색, 정보 추출·비교·연결
- `ocr.ps1`, `start-factchat.ps1`, `check_factchat.py` — OCR과 FactChat 실행·점검
- `captures.sqlite3` — 실제 캡처 130장과 저장된 메타데이터
- `samples/` — 실제 캡처 130장의 이미지 파일과 메타데이터 목록. 웹앱을 실행하면 같은 이미지가 담긴 DB를 불러옵니다.
- `SAVY_최종발표자료.pdf` — 최종 발표 슬라이드

기본 실행은 API 키 없이 가능합니다. 저장된 캡처와 태그를 찾아보고, 가격 조건에 맞는 결과를 확인할 수 있습니다. 새 VLM 분석과 Gemini 문장 생성에는 실행하는 사람의 FactChat 키가 필요합니다.
