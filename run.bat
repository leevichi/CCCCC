@echo off
chcp 65001 >nul
cd /d "%~dp0"

set PY=
where python >nul 2>&1
if %errorlevel% equ 0 (
  set PY=python
) else (
  where py >nul 2>&1
  if %errorlevel% equ 0 (
    set PY=py
  )
)

if "%PY%"=="" (
  echo ========================================
  echo   [오류] Python을 찾을 수 없습니다.
  echo ========================================
  echo.
  echo   가능한 이유:
  echo   1. Python 미설치
  echo      - https://www.python.org/downloads/ 에서 설치
  echo      - 설치 시 반드시 "Add Python to PATH" 체크
  echo.
  echo   2. 터미널을 새로 연 뒤 다시 시도
  echo   3. 컴퓨터 재시작 후 다시 시도
  echo.
  pause
  exit /b 1
)

echo ========================================
echo   뉴스 검색 챗봇 실행
echo ========================================
echo.
echo [0] Python 확인: %PY%
%PY% --version
echo.

echo [1/2] 패키지 설치 중...
%PY% -m pip install -r requirements.txt
if errorlevel 1 (
  echo.
  echo [오류] 패키지 설치 실패. 위 오류 메시지를 확인하세요.
  echo.
  pause
  exit /b 1
)
echo.

echo [2/2] 서버 시작...
echo.
echo   브라우저에서 http://127.0.0.1:5000 을 열어 주세요.
echo   종료하려면 이 창에서 Ctrl+C 를 누르세요.
echo.
%PY% app.py
if errorlevel 1 (
  echo.
  echo [오류] 서버 실행 실패. 위 오류 메시지를 확인하세요.
)
echo.
pause
