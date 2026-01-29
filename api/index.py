# -*- coding: utf-8 -*-
# Vercel 서버리스 진입점: 모든 요청을 Flask 앱으로 전달 (원본 path 복원)
import os
import sys
from urllib.parse import urlparse

# 프로젝트 루트를 path에 추가
_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _root not in sys.path:
    sys.path.insert(0, _root)

from app import app as flask_app  # noqa: E402


def app(environ, start_response):
    """WSGI 래퍼: rewrite 시 원본 path 복원 후 Flask에 전달."""
    path = environ.get("PATH_INFO", "")
    # Vercel이 rewrite 시 원본 URL을 넘기는 헤더 사용 (있으면 path 복원)
    for key in ("HTTP_X_ORIGINAL_URL", "HTTP_X_VERCEL_ORIGINAL_URL", "HTTP_X_FORWARDED_PATH", "HTTP_X_URL"):
        raw = environ.get(key)
        if raw:
            path = urlparse(raw).path or "/"
            break
    if path == "/api" or path == "/api/":
        path = "/"
    environ["PATH_INFO"] = path
    return flask_app(environ, start_response)
