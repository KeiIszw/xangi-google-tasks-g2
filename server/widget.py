"""Even Hub ダッシュボード用ウィジェットの表示文字列を作る。

runtime.py の GET /device/widget から呼ばれ、全リストの未完了タスクを
「期限切れ → 今日 → 期日の近い順 → 期日なし」で並べた表示済みテキストを返す。
ウィジェットは Even アプリが一定間隔で取得し、文字列をそのままテキストコンテナに
流し込むだけなので（書式やロジックはバックエンドで済ませる仕様）、ここで
行ごとの幅と全体のバイト数を上限内に収める。

仕様の根拠: https://hub.evenrealities.com/docs/build/widgets（2026-12-05 版）
    - フォント 20、行の高さ 28px、左上寄せ。コンテナ境界で折り返し・切り捨て
    - 更新時の本文は 1 コンテナ 512 バイト（UTF-8）まで
    - card 352x288 / expanded 576x288

副作用: tasks_backend 経由で Google Tasks API を読む（gog）。結果は WIDGET_CACHE_SEC 秒キャッシュする。
"""

from __future__ import annotations

import threading
import time
import unicodedata
from datetime import date, timedelta
from typing import Any, Callable

import tasks_backend

# 更新時にテキストコンテナへ送れる最大バイト数（上記ドキュメントの「512 bytes」）。
CONTAINER_MAX_BYTES = 512
# 1 行の高さ 28px で 288px の画面に入る行数は 10。見出し 1 行を除いた 9 行を本文に使う。
BODY_LINES = 9
# フォント 20 の推定字幅（px）。公開ドキュメントに字幅表が無いため、全角は
# フォントサイズと同じ 20px、半角はその 0.6 倍弱として安全側に見積もる。
WIDE_CHAR_PX = 20
NARROW_CHAR_PX = 12
# layout.json の本文コンテナ幅（px）。値を変える時は public/widget/layout.json と合わせる。
CARD_BODY_WIDTH = 336
EXPANDED_BODY_WIDTH = 560
# Even アプリの取得間隔（manifest の data.interval）より短くし、同じ間隔内の
# 再取得や card/expanded の同時表示で gog を何度も呼ばないようにする。
WIDGET_CACHE_SEC = 60


def char_px(ch: str) -> int:
    """1 文字の推定表示幅（px）を返す。全角（East Asian Width が W/F）は広く見積もる。"""
    return WIDE_CHAR_PX if unicodedata.east_asian_width(ch) in ("W", "F") else NARROW_CHAR_PX


def fit_line(text: str, max_px: int) -> str:
    """1 行が max_px に収まるよう末尾を "…" で切る（折り返しで行数が増えるのを防ぐ）。"""
    if sum(char_px(ch) for ch in text) <= max_px:
        return text
    out = ""
    used = char_px("…")
    for ch in text:
        if used + char_px(ch) > max_px:
            break
        out += ch
        used += char_px(ch)
    return out + "…"


def clamp_bytes(text: str, max_bytes: int = CONTAINER_MAX_BYTES) -> str:
    """UTF-8 で max_bytes 以内に収まるよう、行単位で後ろから削る。"""
    lines = text.split("\n")
    while lines and len("\n".join(lines).encode("utf-8")) > max_bytes:
        lines.pop()
    return "\n".join(lines)


def due_prefix(due: str | None, today: date) -> str:
    """期日の短い表示。期限切れは "!" 付き。例: "!11/25" / "今日" / "明日" / "12/8" / ""。"""
    if not due:
        return ""
    target = date.fromisoformat(due)
    if target == today:
        return "今日"
    if target == today + timedelta(days=1):
        return "明日"
    return f"{'!' if target < today else ''}{target.month}/{target.day}"


def sort_key(task: dict[str, Any], today: date) -> tuple[int, str, str]:
    """期限切れ(0) → 今日(1) → 未来の期日(2) → 期日なし(3) の順。同じ区分は期日、次に並び順。"""
    due = task.get("due")
    if not due:
        return (3, "", task.get("position", ""))
    if due < today.isoformat():
        return (0, due, task.get("position", ""))
    if due == today.isoformat():
        return (1, due, task.get("position", ""))
    return (2, due, task.get("position", ""))


def build_widget(tasks: list[dict[str, Any]], today: date) -> dict[str, str]:
    """未完了タスクから見出し・card 本文・expanded 本文を作る。

    Args:
        tasks: 全リストの未完了タスク（normalize_task 形式）。
        today: 期日判定に使う日付（ホストのローカル日付）。

    Returns:
        {"header": str, "card": str, "expanded": str}。各値は CONTAINER_MAX_BYTES 以内。
    """
    ordered = sorted(tasks, key=lambda task: sort_key(task, today))
    overdue = sum(1 for task in ordered if task.get("due") and task["due"] < today.isoformat())
    due_today = sum(1 for task in ordered if task.get("due") == today.isoformat())
    counts = [f"{len(ordered)}件"]
    if overdue:
        counts.append(f"期限切れ{overdue}")
    if due_today:
        counts.append(f"今日{due_today}")
    header = fit_line(f"Tasks {' '.join(counts)}", EXPANDED_BODY_WIDTH)

    def body(width: int) -> str:
        if not ordered:
            return "未完了のタスクはありません"
        lines = []
        for task in ordered[:BODY_LINES]:
            prefix = due_prefix(task.get("due"), today)
            lines.append(fit_line(f"{prefix} {task['title']}" if prefix else f"・{task['title']}", width))
        if len(ordered) > BODY_LINES:
            # 入りきらない件数を最終行で示す（9 行目を置き換える）。
            lines[-1] = f"ほか{len(ordered) - BODY_LINES + 1}件"
        return clamp_bytes("\n".join(lines))

    return {"header": clamp_bytes(header), "card": body(CARD_BODY_WIDTH), "expanded": body(EXPANDED_BODY_WIDTH)}


class WidgetCache:
    """build_widget の結果を短時間キャッシュする。複数スレッドから呼ばれる前提でロックする。"""

    def __init__(self, loader: Callable[[], list[dict[str, Any]]], ttl_sec: float = WIDGET_CACHE_SEC):
        self._loader = loader
        self._ttl = ttl_sec
        self._lock = threading.Lock()
        self._value: dict[str, str] | None = None
        self._at = 0.0

    def invalidate(self) -> None:
        """タスクを変更した後に呼び、次の取得で最新の状態を読み直させる。"""
        with self._lock:
            self._value = None

    def get(self) -> dict[str, str]:
        with self._lock:
            now = time.monotonic()
            if self._value is None or now - self._at > self._ttl:
                self._value = build_widget(self._loader(), date.today())
                self._at = now
            return self._value


def load_open_tasks() -> list[dict[str, Any]]:
    """全タスクリストの未完了タスクを集める。"""
    tasks: list[dict[str, Any]] = []
    for tasklist in tasks_backend.list_tasklists():
        tasks.extend(tasks_backend.list_tasks(tasklist["id"]))
    return tasks


CACHE = WidgetCache(load_open_tasks)
