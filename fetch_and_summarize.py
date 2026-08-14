"""
RSS 피드에서 최신 기사를 가져와 Claude로 1~3단계 버전을 생성하고 DB에 저장.

로컬 수동 실행: python fetch_and_summarize.py
Flask 앱(app.py)의 APScheduler가 매일 자동으로 run_daily_digest()를 호출한다.
"""

import sys
from datetime import datetime
from zoneinfo import ZoneInfo

if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")

from sqlalchemy import select

from db import get_session, init_db
from feeds import fetch_all_entries
from models import Article, ArticleContent
from summarizer import summarize_article_leveled, vocab_to_json

KST = ZoneInfo("Asia/Seoul")


def today_kst():
    return datetime.now(KST).date()


def run_daily_digest():
    init_db()
    session = get_session()
    today = today_kst()

    print(f"[fetch_and_summarize] {today} 다이제스트 생성 시작")

    entries = fetch_all_entries()
    print(f"[fetch_and_summarize] RSS에서 {len(entries)}개 기사 발견")

    saved = 0
    for entry in entries:
        existing = session.execute(
            select(Article).where(Article.url == entry["url"])
        ).scalar_one_or_none()
        if existing:
            continue

        try:
            leveled = summarize_article_leveled(
                source=entry["source"],
                title=entry["title"],
                original_summary=entry["original_summary"],
            )
        except Exception as exc:  # noqa: BLE001
            print(f"[fetch_and_summarize] 생성 실패: {entry['title'][:50]}... ({exc})")
            continue

        article = Article(
            source=entry["source"],
            title=entry["title"],
            url=entry["url"],
            original_summary=entry["original_summary"],
            digest_date=today,
            trivia_kr=leveled.get("trivia_kr", ""),
        )
        session.add(article)
        session.flush()  # article.id 확보

        for level_num, level_key in ((1, "level1"), (2, "level2"), (3, "level3")):
            level_data = leveled[level_key]
            session.add(
                ArticleContent(
                    article_id=article.id,
                    level=level_num,
                    headline_kr=level_data.get("headline_kr", entry["title"]),
                    content_en=level_data.get("content_en", ""),
                    translation_kr=level_data.get("translation_kr", ""),
                    vocab_json=vocab_to_json(level_data.get("vocab", [])),
                )
            )

        session.commit()
        saved += 1
        print(f"[fetch_and_summarize] 저장됨: {leveled['level2'].get('headline_kr')}")

    session.close()
    print(f"[fetch_and_summarize] 완료 — 새로 저장된 기사 {saved}개")
    return saved


if __name__ == "__main__":
    from dotenv import load_dotenv

    load_dotenv()
    sys.exit(0 if run_daily_digest() >= 0 else 1)
