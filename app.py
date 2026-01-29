# -*- coding: utf-8 -*-
"""
키워드로 구글 뉴스 검색, Gemini 요약·대화, 저장 챗봇 API
"""
import json
import os
import re
import urllib.parse
from datetime import datetime
from pathlib import Path

import feedparser
from flask import Flask, request, jsonify, render_template

# 로컬 개발 시에만 .env 로드 (배포 시 Vercel 등에서 환경 변수 사용, API 키는 코드/저장소에 넣지 않음)
if not os.environ.get("VERCEL"):
    try:
        from dotenv import load_dotenv
        load_dotenv()
    except ImportError:
        pass

app = Flask(__name__)

# 구글 뉴스 RSS 검색 URL (한국어)
GOOGLE_NEWS_RSS = "https://news.google.com/rss/search"
# API 키는 반드시 환경 변수로만 주입 (Vercel: 프로젝트 설정 → Environment Variables)
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY")
# v1beta에서 동작하는 모델: gemini-2.5-flash, gemini-2.0-flash (gemini-pro는 deprecated)
GEMINI_MODEL = os.environ.get("GEMINI_MODEL", "gemini-2.5-flash")
GEMINI_FALLBACK_MODELS = ["gemini-2.0-flash", "gemini-2.5-flash-lite"]
DATA_DIR = Path(__file__).resolve().parent / "data"
HISTORY_FILE = DATA_DIR / "history.json"


def get_gemini_model():
    """Gemini API 사용 가능 시 모델 반환 (v1beta 지원 모델만)."""
    if not GEMINI_API_KEY:
        return None
    try:
        import google.generativeai as genai
        genai.configure(api_key=GEMINI_API_KEY)
        return genai.GenerativeModel(GEMINI_MODEL)
    except Exception:
        return None


def _generate_with_fallback(prompt: str) -> str:
    """지정 모델 실패 시 fallback 모델로 재시도."""
    import google.generativeai as genai
    genai.configure(api_key=GEMINI_API_KEY)
    models_to_try = [GEMINI_MODEL] + [m for m in GEMINI_FALLBACK_MODELS if m != GEMINI_MODEL]
    for model_name in models_to_try:
        try:
            model = genai.GenerativeModel(model_name)
            response = model.generate_content(prompt)
            if response and response.text:
                return response.text.strip()
        except Exception as e:
            err_str = str(e).lower()
            if "404" in err_str or "not found" in err_str or "not supported" in err_str:
                continue
            raise e
    return ""


def summarize_with_gemini(keyword: str, items: list[dict]) -> str:
    """Gemini로 뉴스 목록 요약 (fallback 모델 지원)."""
    if not GEMINI_API_KEY or not items:
        return ""
    text_parts = [f"키워드: {keyword}", f"뉴스 {len(items)}건:", ""]
    for i, a in enumerate(items, 1):
        text_parts.append(f"{i}. {a.get('title', '')}")
        if a.get("summary"):
            text_parts.append(f"   {a['summary'][:200]}")
        text_parts.append("")
    prompt = (
        "아래는 특정 키워드로 검색한 최신 뉴스 목록이다. "
        "이 뉴스들을 2~4문단으로 간결하게 요약해 주세요. "
        "핵심 이슈, 공통 흐름, 중요한 반응만 요약하고, 개별 기사 나열은 하지 마세요.\n\n"
        + "\n".join(text_parts)
    )
    try:
        return _generate_with_fallback(prompt)
    except Exception:
        return ""


def chat_with_gemini(keyword: str, articles: list[dict], user_message: str, history: list[dict]) -> str:
    """수집한 뉴스 맥락으로 Gemini와 대화 (fallback 모델 지원)."""
    if not GEMINI_API_KEY:
        return "Gemini API를 사용할 수 없습니다. 환경 변수 GEMINI_API_KEY를 설정해 주세요."
    context_parts = [f"검색 키워드: {keyword}", "수집된 뉴스:", ""]
    for i, a in enumerate(articles[:10], 1):
        context_parts.append(f"{i}. {a.get('title', '')}")
        if a.get("summary"):
            context_parts.append(f"   {a['summary'][:150]}")
        context_parts.append("")
    context = "\n".join(context_parts)
    system = (
        "당신은 친절한 AI 어시스턴트입니다. "
        "사용자가 뉴스에 대해 질문하면 위에 제공된 뉴스 맥락을 참고해서 답하고, "
        "뉴스와 무관한 일반적인 질문에도 자연스럽게 답변해 주세요. 한국어로 답변하세요."
    )
    full_prompt = f"{system}\n\n[뉴스 맥락]\n{context}\n\n[대화 이력]\n"
    for h in (history or [])[-6:]:
        role = "사용자" if h.get("role") == "user" else "챗봇"
        full_prompt += f"{role}: {h.get('content', '')}\n"
    full_prompt += f"사용자: {user_message}\n챗봇:"
    try:
        result = _generate_with_fallback(full_prompt)
        return result if result else "답변을 생성하지 못했습니다."
    except Exception as e:
        return f"답변 생성 중 오류가 발생했습니다: {str(e)}"


def fetch_news(keyword: str, max_items: int = 10) -> list[dict]:
    """키워드로 구글 뉴스 RSS에서 최신 뉴스 10개 수집."""
    params = {
        "q": keyword,
        "hl": "ko",
        "gl": "KR",
        "ceid": "KR:ko",
    }
    url = f"{GOOGLE_NEWS_RSS}?{urllib.parse.urlencode(params)}"
    feed = feedparser.parse(
        url,
        agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
    )
    if feed.bozo and getattr(feed, "bozo_exception", None):
        return []

    items = []
    for entry in feed.entries[:max_items]:
        title = entry.get("title", "")
        summary = (entry.get("summary") or "").strip()
        summary_plain = re.sub(r"<[^>]+>", "", summary) if summary else ""

        published = entry.get("published", "")
        try:
            t = entry.get("published_parsed")
            if t and len(t) >= 6:
                published = datetime(*t[:6]).strftime("%Y-%m-%d %H:%M")
        except Exception:
            pass

        items.append({
            "title": title,
            "link": entry.get("link", ""),
            "summary": summary_plain or title,
            "published": published,
            "source": entry.get("source", {}).get("title", "Google News"),
        })
    return items


def summarize_news(keyword: str, items: list[dict], gemini_summary: str = "") -> dict:
    """수집한 뉴스 목록 + 짧은 안내문 반환 (본문은 프론트에서 제목/링크만 표시)."""
    if not items:
        return {
            "keyword": keyword,
            "count": 0,
            "summary_text": f"'{keyword}'에 대한 최신 뉴스를 찾지 못했습니다. 키워드를 바꿔 보세요.",
            "gemini_summary": "",
            "articles": [],
        }
    short = f"'{keyword}' 관련 최신 뉴스 {len(items)}건입니다."
    if gemini_summary:
        short += "\n\n" + (gemini_summary.strip()[:400] + "…" if len(gemini_summary) > 400 else gemini_summary.strip())
    return {
        "keyword": keyword,
        "count": len(items),
        "summary_text": short,
        "gemini_summary": gemini_summary or "",
        "articles": items,
    }


def load_history() -> list:
    """저장된 키워드·뉴스 기록 로드."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    if not HISTORY_FILE.exists():
        return []
    try:
        with open(HISTORY_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return []


def save_to_history(keyword: str, articles: list[dict]) -> dict:
    """키워드와 뉴스 목록 저장."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    history = load_history()
    entry = {
        "id": len(history) + 1,
        "keyword": keyword,
        "articles": articles,
        "count": len(articles),
        "saved_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
    }
    history.append(entry)
    try:
        with open(HISTORY_FILE, "w", encoding="utf-8") as f:
            json.dump(history, f, ensure_ascii=False, indent=2)
        return {"ok": True, "id": entry["id"], "saved_at": entry["saved_at"]}
    except Exception as e:
        return {"ok": False, "error": str(e)}


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/news", methods=["GET", "POST"])
def api_news():
    """키워드로 뉴스 검색 + Gemini 요약."""
    if request.method == "POST":
        data = request.get_json() or {}
        keyword = (data.get("keyword") or "").strip()
    else:
        keyword = (request.args.get("keyword") or "").strip()

    if not keyword:
        return jsonify({"ok": False, "error": "키워드를 입력해 주세요."}), 400

    max_items = 10
    items = fetch_news(keyword, max_items=max_items)
    gemini_summary = summarize_with_gemini(keyword, items) if items else ""
    result = summarize_news(keyword, items, gemini_summary)
    result["ok"] = True
    return jsonify(result)


@app.route("/api/chat", methods=["POST"])
def api_chat():
    """수집한 뉴스에 대해 Gemini와 대화."""
    data = request.get_json() or {}
    message = (data.get("message") or "").strip()
    keyword = (data.get("keyword") or "").strip()
    articles = data.get("articles") or []
    history = data.get("history") or []

    if not message:
        return jsonify({"ok": False, "error": "메시지를 입력해 주세요."}), 400
    if not articles:
        return jsonify({"ok": False, "error": "먼저 키워드로 뉴스를 검색해 주세요."}), 400

    reply = chat_with_gemini(keyword, articles, message, history)
    return jsonify({"ok": True, "reply": reply})


@app.route("/api/save", methods=["POST"])
def api_save():
    """키워드와 뉴스 목록 저장."""
    data = request.get_json() or {}
    keyword = (data.get("keyword") or "").strip()
    articles = data.get("articles") or []

    if not keyword:
        return jsonify({"ok": False, "error": "키워드가 없습니다."}), 400

    result = save_to_history(keyword, articles)
    if not result.get("ok"):
        return jsonify({"ok": False, "error": result.get("error", "저장 실패")}), 500
    return jsonify(result)


@app.route("/api/history", methods=["GET"])
def api_history():
    """저장된 검색 기록 목록."""
    history = load_history()
    # 최신순, 필요한 필드만
    list_ = [
        {"id": h["id"], "keyword": h["keyword"], "count": h.get("count", 0), "saved_at": h.get("saved_at", "")}
        for h in reversed(history)
    ]
    return jsonify({"ok": True, "history": list_})


@app.route("/api/history/<int:entry_id>", methods=["GET"])
def api_history_detail(entry_id):
    """저장된 기록 한 건 조회 (키워드 + 뉴스 목록)."""
    history = load_history()
    for h in history:
        if h.get("id") == entry_id:
            return jsonify({"ok": True, "entry": h})
    return jsonify({"ok": False, "error": "기록을 찾을 수 없습니다."}), 404


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
