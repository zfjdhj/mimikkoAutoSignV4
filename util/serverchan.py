import json
import re
import sqlite3
from contextlib import closing
from datetime import datetime, timedelta, timezone
from http.client import HTTPException
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen


STATE_FILE = Path(__file__).resolve().parent.parent / "log" / "serverchan.sqlite3"
BEIJING = timezone(timedelta(hours=8))
REDACT_RE = re.compile(r"(Bearer\s+\S+|scx-[0-9]+-[0-9A-Za-z]+)", re.IGNORECASE)
SAFE_CODE_RE = re.compile(r"^[A-Za-z0-9_.:-]{1,48}$")


def sanitize_summary(text, limit=120):
    cleaned = REDACT_RE.sub("[REDACTED]", " ".join(str(text).split()))
    if len(cleaned) > limit:
        return cleaned[:limit - 3] + "..."
    return cleaned


def send_notice(sendkey, title, description, preview, log):
    match = re.fullmatch(r"scx-([0-9]+)-[0-9A-Za-z]{24}", str(sendkey).strip())
    if not match:
        log.warning("Server酱 Max SendKey 格式有误")
        return False

    body = json.dumps({"title": title, "desp": description, "short": preview}).encode("utf-8")
    request = Request(
        f"https://{match.group(1)}.max.ft07.com/v1/send",
        data=body,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    request.add_unredirected_header("Authorization", f"Bearer {match.group(0)}")
    try:
        with urlopen(request, timeout=10) as response:
            result = json.load(response)
            if (response.status == 200 and isinstance(result, dict)
                    and result.get("pushid") and result.get("message_id")):
                return True
            log.warning("Server酱 Max 未确认受理推送")
    except HTTPError as error:
        extra_parts = []
        try:
            raw = error.read(1024)
            err_json = json.loads(raw.decode("utf-8", errors="replace")) if raw else None
            if isinstance(err_json, dict):
                code_val = str(err_json.get("code") if err_json.get("code") is not None else err_json.get("error") or "")
                if code_val and SAFE_CODE_RE.fullmatch(code_val):
                    extra_parts.append(f"code={code_val}")
        except Exception:
            pass
        retry_after = error.headers.get("Retry-After") if error.headers else None
        if retry_after and SAFE_CODE_RE.fullmatch(str(retry_after).strip()):
            extra_parts.append(f"Retry-After={str(retry_after).strip()}")
        extra = f"，{'，'.join(extra_parts)}" if extra_parts else ""
        log.warning("Server酱 Max 推送失败（HTTP %s%s）", error.code, extra)
    except (OSError, HTTPException, ValueError) as error:
        log.warning("Server酱 Max 推送未完成（%s）", type(error).__name__)
    return False


def notify_sign_once(sendkey, sign_date, continuous_sign, log):
    day = sign_date.isoformat()
    cutoff = (sign_date - timedelta(days=60)).isoformat()
    try:
        STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(str(STATE_FILE), timeout=15)) as db, db:
            db.execute("CREATE TABLE IF NOT EXISTS daily_sign (day TEXT PRIMARY KEY)")
            db.execute("DELETE FROM daily_sign WHERE day < ?", (cutoff,))
            if db.execute("SELECT 1 FROM daily_sign WHERE day = ?", (day,)).fetchone():
                return
    except (OSError, sqlite3.Error) as error:
        log.warning("「签到」无法读取推送记录（%s）", type(error).__name__)
        return

    if not send_notice(
        sendkey, "兽耳桌面｜今日已签到",
        f"日期：{day}\n\n连续签到：{continuous_sign} 天",
        f"{day} 已签到，连续 {continuous_sign} 天", log,
    ):
        return

    try:
        with closing(sqlite3.connect(str(STATE_FILE), timeout=15)) as db, db:
            db.execute("CREATE TABLE IF NOT EXISTS daily_sign (day TEXT PRIMARY KEY)")
            db.execute("INSERT OR IGNORE INTO daily_sign (day) VALUES (?)", (day,))
    except (OSError, sqlite3.Error) as error:
        log.warning("「签到」无法保存推送记录（%s）", type(error).__name__)
    log.info("「签到」Server酱 Max 已受理今日签到推送")


def notify_task_failures(sendkey, failures, log, details=None, now=None):
    ordered = list(dict.fromkeys(failures))
    if not ordered:
        return

    current = datetime.now(BEIJING) if now is None else now
    day = current.date().isoformat()
    cutoff = (current.date() - timedelta(days=30)).isoformat()
    timestamp = current.strftime("%Y-%m-%d %H:%M:%S")

    db_available = True
    sent_items = set()
    try:
        STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(str(STATE_FILE), timeout=15)) as db, db:
            db.execute(
                "CREATE TABLE IF NOT EXISTS daily_failure ("
                "day TEXT NOT NULL, item TEXT NOT NULL, PRIMARY KEY (day, item))"
            )
            db.execute("DELETE FROM daily_failure WHERE day < ?", (cutoff,))
            rows = db.execute("SELECT item FROM daily_failure WHERE day = ?", (day,)).fetchall()
            sent_items = {row[0] for row in rows}
    except (OSError, sqlite3.Error) as error:
        db_available = False
        log.warning("无法读取失败推送记录（%s）", type(error).__name__)

    if db_available and all(item in sent_items for item in ordered):
        log.info("今日相同失败项目已推送过，跳过重复推送：%s", "、".join(ordered))
        return

    names = "、".join(ordered)
    detail_map = details if isinstance(details, dict) else {}
    summary_lines = [
        f"- {name}：{sanitize_summary(detail_map[name])}"
        for name in ordered
        if detail_map.get(name)
    ]
    if summary_lines:
        desp = (
            f"时间：{timestamp}（北京时间）\n\n"
            f"失败项目：{names}\n\n"
            "错误摘要：\n"
            + "\n".join(summary_lines)
            + "\n\n详情请查看 `log/main.log`。"
        )
    else:
        desp = f"时间：{timestamp}（北京时间）\n\n失败项目：{names}\n\n详情请查看 `log/main.log`。"

    if not send_notice(
        sendkey, "兽耳桌面｜任务运行失败",
        desp, f"失败项目：{names}", log,
    ):
        return

    if db_available:
        try:
            with closing(sqlite3.connect(str(STATE_FILE), timeout=15)) as db, db:
                db.executemany(
                    "INSERT OR IGNORE INTO daily_failure (day, item) VALUES (?, ?)",
                    [(day, item) for item in ordered],
                )
        except (OSError, sqlite3.Error) as error:
            log.warning("无法保存失败推送记录（%s）", type(error).__name__)
    log.info("Server酱 Max 已受理任务失败推送")
