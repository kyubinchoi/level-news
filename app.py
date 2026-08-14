import json
import os
import sys
import threading
from datetime import datetime

if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")

from apscheduler.schedulers.background import BackgroundScheduler
from dotenv import load_dotenv
from flask import Flask, abort, flash, redirect, render_template, request, url_for
from flask_login import (
    LoginManager,
    current_user,
    login_required,
    login_user,
    logout_user,
)
from sqlalchemy import distinct, select
from werkzeug.security import check_password_hash, generate_password_hash
from zoneinfo import ZoneInfo

from db import get_session, init_db
from fetch_and_summarize import run_daily_digest, today_kst
from models import Article, ArticleContent, User
from placement_quiz import QUESTIONS, level_from_score, score_quiz

load_dotenv()

KST = ZoneInfo("Asia/Seoul")
LEVEL_NAMES = {1: "초급", 2: "중급", 3: "고급"}

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "dev-secret-change-me")
init_db()

login_manager = LoginManager(app)
login_manager.login_view = "login"


@login_manager.user_loader
def load_user(user_id):
    session = get_session()
    user = session.get(User, int(user_id))
    session.close()
    return user


_fetch_lock = threading.Lock()
_fetching = False


def _run_fetch_in_background():
    global _fetching
    with _fetch_lock:
        if _fetching:
            return
        _fetching = True
    try:
        run_daily_digest()
    finally:
        with _fetch_lock:
            _fetching = False


def _ensure_today_digest_is_fresh():
    if not os.environ.get("ANTHROPIC_API_KEY"):
        return
    session = get_session()
    has_today = session.execute(
        select(Article).where(Article.digest_date == today_kst()).limit(1)
    ).scalar_one_or_none()
    session.close()

    if not has_today and not _fetching:
        threading.Thread(target=_run_fetch_in_background, daemon=True).start()


@app.route("/register", methods=["GET", "POST"])
def register():
    if current_user.is_authenticated:
        return redirect(url_for("index"))

    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        if not email or not password:
            flash("이메일과 비밀번호를 모두 입력해주세요.")
            return render_template("register.html")

        session = get_session()
        existing = session.execute(select(User).where(User.email == email)).scalar_one_or_none()
        if existing:
            session.close()
            flash("이미 가입된 이메일이에요.")
            return render_template("register.html")

        user = User(email=email, password_hash=generate_password_hash(password))
        session.add(user)
        session.commit()
        session.refresh(user)
        login_user(user)
        session.close()
        return redirect(url_for("placement_test"))

    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("index"))

    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        session = get_session()
        user = session.execute(select(User).where(User.email == email)).scalar_one_or_none()
        session.close()

        if user and check_password_hash(user.password_hash, password):
            login_user(user)
            return redirect(url_for("index"))

        flash("이메일 또는 비밀번호가 올바르지 않아요.")

    return render_template("login.html")


@app.route("/logout")
@login_required
def logout():
    logout_user()
    return redirect(url_for("login"))


@app.route("/placement-test", methods=["GET", "POST"])
@login_required
def placement_test():
    if request.method == "POST":
        answers = {qid: request.form.get(f"q{qid}") for qid in [q["id"] for q in QUESTIONS]}
        correct = score_quiz(answers)
        level = level_from_score(correct)

        session = get_session()
        user = session.get(User, current_user.id)
        user.level = level
        session.commit()
        session.close()

        flash(f"진단 완료! {correct}/5 문제를 맞혀서 {LEVEL_NAMES[level]} 단계로 시작해요.")
        return redirect(url_for("index"))

    return render_template("placement_test.html", questions=QUESTIONS)


def _content_to_card(article: Article, content: ArticleContent) -> dict:
    return {
        "id": article.id,
        "source": article.source,
        "url": article.url,
        "level": content.level,
        "headline_kr": content.headline_kr,
        "content_en": content.content_en,
        "translation_kr": content.translation_kr,
        "trivia_kr": article.trivia_kr,
        "vocab": json.loads(content.vocab_json or "[]"),
    }


@app.route("/")
@login_required
def index():
    if current_user.level is None:
        return redirect(url_for("placement_test"))

    view_level = request.args.get("level", type=int) or current_user.level
    if view_level not in (1, 2, 3):
        view_level = current_user.level

    _ensure_today_digest_is_fresh()

    session = get_session()
    latest_date_row = session.execute(
        select(Article.digest_date).order_by(Article.digest_date.desc()).limit(1)
    ).first()
    latest_date = latest_date_row[0] if latest_date_row else None

    articles = []
    if latest_date:
        rows = session.execute(
            select(Article, ArticleContent)
            .join(ArticleContent, ArticleContent.article_id == Article.id)
            .where(Article.digest_date == latest_date, ArticleContent.level == view_level)
            .order_by(Article.id.desc())
        ).all()
        articles = [_content_to_card(a, c) for a, c in rows]

    all_dates = session.execute(
        select(distinct(Article.digest_date)).order_by(Article.digest_date.desc()).limit(14)
    ).scalars().all()
    session.close()

    return render_template(
        "index.html",
        articles=articles,
        digest_date=latest_date,
        all_dates=all_dates,
        view_level=view_level,
        level_names=LEVEL_NAMES,
        is_empty=not articles,
        api_key_missing=not os.environ.get("ANTHROPIC_API_KEY"),
    )


@app.route("/day/<date_str>")
@login_required
def day(date_str):
    try:
        target_date = datetime.strptime(date_str, "%Y-%m-%d").date()
    except ValueError:
        abort(404)

    view_level = request.args.get("level", type=int) or current_user.level
    if view_level not in (1, 2, 3):
        view_level = current_user.level

    session = get_session()
    rows = session.execute(
        select(Article, ArticleContent)
        .join(ArticleContent, ArticleContent.article_id == Article.id)
        .where(Article.digest_date == target_date, ArticleContent.level == view_level)
        .order_by(Article.id.desc())
    ).all()
    articles = [_content_to_card(a, c) for a, c in rows]

    all_dates = session.execute(
        select(distinct(Article.digest_date)).order_by(Article.digest_date.desc()).limit(14)
    ).scalars().all()
    session.close()

    if not articles:
        abort(404)

    return render_template(
        "index.html",
        articles=articles,
        digest_date=target_date,
        all_dates=all_dates,
        view_level=view_level,
        level_names=LEVEL_NAMES,
        is_empty=False,
        api_key_missing=False,
    )


@app.route("/article/<int:article_id>")
@login_required
def article_detail(article_id):
    view_level = request.args.get("level", type=int) or current_user.level
    if view_level not in (1, 2, 3):
        view_level = current_user.level

    session = get_session()
    article = session.get(Article, article_id)
    content = None
    if article:
        content = session.execute(
            select(ArticleContent).where(
                ArticleContent.article_id == article_id, ArticleContent.level == view_level
            )
        ).scalar_one_or_none()
    session.close()

    if not article or not content:
        abort(404)

    return render_template(
        "article.html",
        article=_content_to_card(article, content),
        level_names=LEVEL_NAMES,
    )


def _start_scheduler():
    hour = int(os.environ.get("DIGEST_HOUR", 7))
    minute = int(os.environ.get("DIGEST_MINUTE", 0))

    scheduler = BackgroundScheduler(timezone=str(KST))
    scheduler.add_job(
        _run_fetch_in_background,
        "cron",
        hour=hour,
        minute=minute,
        id="daily_level_news_digest",
        replace_existing=True,
    )
    scheduler.start()
    print(f"[app] 스케줄러 시작됨 — 매일 {hour:02d}:{minute:02d} (KST)에 자동 실행")


if os.environ.get("DISABLE_SCHEDULER") != "true":
    _start_scheduler()


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5001))
    app.run(host="0.0.0.0", port=port, debug=False)
