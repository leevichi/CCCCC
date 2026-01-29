# 뉴스 검색 챗봇

키워드로 **구글 뉴스** 최신 10건을 검색하고, **Gemini API**로 요약·대화하며, 검색 결과를 **저장**할 수 있는 웹 챗봇입니다.

## 기능

1. **뉴스 검색**  
   키워드로 구글 뉴스 RSS 검색(한국어), 최신 10건 수집.

2. **AI 요약**  
   수집한 뉴스를 Gemini API로 2~4문단 요약.

3. **뉴스 기반 대화**  
   같은 뉴스에 대해 질문하면 Gemini가 뉴스 내용만 참고해 답변.

4. **저장**  
   키워드와 수집 뉴스를 로컬(`data/history.json`)에 저장하고, 저장 목록에서 불러오기.

## 설정 (Gemini API) — API 키 유출 방지

- **API 키는 코드나 저장소에 넣지 마세요.** 환경 변수로만 주입합니다.

**로컬 개발**
1. [Google AI Studio](https://aistudio.google.com/app/apikey)에서 API 키 발급.
2. 프로젝트 폴더에 `.env` 파일을 만들고 다음 한 줄 추가:
   ```
   GEMINI_API_KEY=발급받은_API_키
   ```
   (`.env`는 `.gitignore`에 포함되어 있어 커밋되지 않습니다.)

**Vercel 배포**
1. Vercel 대시보드 → 프로젝트 선택 → **Settings** → **Environment Variables**
2. 이름: `GEMINI_API_KEY`, 값: 발급받은 API 키
3. (선택) `GEMINI_MODEL`: `gemini-2.5-flash` 등
4. 저장 후 재배포. 코드에는 API 키를 넣지 않습니다.

## 실행 방법

1. 의존성 설치  
   ```bash
   pip install -r requirements.txt
   ```

2. 서버 실행  
   ```bash
   python app.py
   ```
   또는 Windows에서 `run.bat` 더블클릭.

3. 브라우저에서 접속  
   http://127.0.0.1:5000

## 사용 방법

1. **검색**: 하단 입력창에 키워드 입력 후 전송 → 뉴스 10건 + AI 요약 표시.
2. **대화**: 뉴스가 표시된 상태에서 "뉴스에 대해 질문하기" 입력창에 질문 후 전송.
3. **저장**: "저장" 버튼으로 현재 키워드·뉴스 저장.
4. **저장 목록**: "저장 목록" 버튼으로 저장된 검색 목록 확인 및 불러오기.

## 기술 스택

- **백엔드**: Python, Flask
- **뉴스**: 구글 뉴스 RSS
- **AI**: Google Gemini API (google-generativeai)
- **설정**: python-dotenv (.env)
- **저장**: JSON 파일 (data/history.json)

## 라이선스

MIT
