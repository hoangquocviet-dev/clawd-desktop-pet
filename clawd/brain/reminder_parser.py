from __future__ import annotations

import datetime
import re
import unicodedata
from dataclasses import dataclass
from typing import Optional

DEFAULT_LABEL = "Hết giờ rồi đó!"
MAX_SECONDS = 30 * 86400.0

_HOUR = r"(?:tiếng|tieng|giờ|gio|hours?|h)"
_MIN = r"(?:phút|phut|minutes?|mins?|p|m)"
_SEC = r"(?:giây|giay|seconds?|secs?|s)"
_HALF = r"(?:rưỡi|ruoi)"

_TRIGGER = re.compile(
    r"(?<!\w)(?:(?:đặt|dat)\s+)?"
    r"(?P<verb>nhắc(?:\s+nhở)?|nhac|hẹn\s*giờ|hen\s*gio|đặt\s*giờ|dat\s*gio|báo\s*thức|bao\s*thuc|đếm\s*ngược|dem\s*nguoc|timer|remind)"
    r"(?!\w)(?!\s+(?:lại|lai)(?!\w))"
    r"(?:\s+(?:cho|giúp|giup|giùm|gium|hộ)(?!\w))?"
    r"(?P<who>\s+(?:tôi|toi|mình|minh|tui|tớ|tao|me)(?!\w))?",
    re.IGNORECASE,
)

_TIME = re.compile(
    rf"(?<![\w:.,/])(?:"
    rf"(?P<ch>[01]?\d|2[0-4]):(?P<cm>[0-5]\d)(?![\d:])"
    rf"|(?P<half>nửa|nua)\s*(?:tiếng|tieng|giờ|gio)(?!\w)"
    rf"|(?P<h>\d+(?:[.,]\d+)?)\s*(?P<hu>{_HOUR})"
    rf"(?:\s*(?P<hm>\d+)\s*{_MIN}(?!\w)|\s*(?P<hm2>[0-5]\d)(?!\w)(?!\s*{_SEC}(?!\w))|\s*(?P<hr>{_HALF})(?!\w)|(?!\w))"
    rf"(?:\s*(?P<hs>\d+)\s*{_SEC}(?!\w))?"
    rf"|(?P<m>\d+(?:[.,]\d+)?)\s*{_MIN}(?:\s*(?P<ms>\d+)\s*{_SEC}(?!\w)|\s*(?P<mr>{_HALF})(?!\w)|(?!\w))"
    rf"|(?P<s>\d+(?:[.,]\d+)?)\s*{_SEC}(?!\w)"
    rf")",
    re.IGNORECASE,
)

_PERIODS = {
    "sáng": r"sáng(?!\s+(?:tạo|kiến))",
    "trưa": r"trưa",
    "chiều": r"chiều",
    "tối": r"tối(?!\s+(?:ưu|đa|thiểu|giản))",
    "đêm": r"(?:đêm|khuya)",
}
_PERIODS_PLAIN = {
    "sáng": r"sang",
    "trưa": r"trua",
    "chiều": r"chieu",
    "tối": r"toi(?!\s+(?:uu|da|thieu|gian))",
    "đêm": r"(?:dem|khuya)",
}

_OTHER_DAY = (
    r"(?:(?:thứ|thu)\s*(?:[2-7]|hai|ba|tư|tu|năm|nam|sáu|sau|bảy|bay)|chủ\s*nhật|chu\s*nhat|cn"
    r"|(?:ngày|ngay)\s*\d+|\d{1,2}/\d{1,2}|(?:tuần|tuan|tháng|thang)\s*(?:sau|tới|toi)"
    r"|(?:ngày|ngay)\s*(?:kia|mốt|mot)|mốt"
    r"|(?:hàng|hằng|hang|mỗi|moi)\s*(?:ngày|ngay|sáng|sang|trưa|trua|chiều|chieu|tối|toi|đêm|dem|tuần|tuan))"
)
_REPEAT = r"(?:mỗi|moi|cứ|hàng|hằng|hang)"


@dataclass
class ReminderRequest:
    seconds: float = 0.0
    label: str = DEFAULT_LABEL
    is_clock: bool = False
    problem: str = ""


class _Hints:
    def __init__(self) -> None:
        self.relative = False
        self.at = False
        self.period = ""
        self.tomorrow = False
        self.today = False
        self.minus = 0

    @property
    def any(self) -> bool:
        return self.relative or self.at or bool(self.period) or self.tomorrow or self.today


def _number(raw: str) -> float:
    return float(raw.replace(",", "."))


def _has_accents(text: str) -> bool:
    return any(c in "đĐ" or unicodedata.combining(c) for c in unicodedata.normalize("NFD", text))


def _read_prefix(text: str, start: int, end: int, periods: dict[str, str], hints: _Hints) -> int:
    while True:
        seg = text[start:end]
        m = re.search(r"(?<!\w)(?:trong\s+vòng|trong\s+vong|trong|sau|khoảng|khoang|thêm|them)\s*$", seg, re.I)
        if m:
            hints.relative = True
            end = start + m.start()
            continue
        m = re.search(r"(?<!\w)(?:lúc|luc|vào|vao|tầm|at)\s*$", seg, re.I)
        if m:
            hints.at = True
            end = start + m.start()
            continue
        m = re.search(r"(?<!\w)(?:ngày\s+|ngay\s+)?(mai)\s*$", seg, re.I)
        if m and not hints.tomorrow and (m.group(1) != "Mai" or start + m.start(1) == 0 or m.group(0).lower().startswith("ng")):
            hints.tomorrow = True
            end = start + m.start()
            continue
        m = re.search(r"(?<!\w)(?:hôm\s+nay|hom\s+nay|nay)\s*$", seg, re.I)
        if m and not hints.today:
            hints.today = True
            end = start + m.start()
            continue
        hit = None
        if not hints.period:
            for name, pat in periods.items():
                hit = re.search(rf"(?<!\w)(?:buổi\s+|buoi\s+)?{pat}\s*$", seg, re.I)
                if hit:
                    hints.period = name
                    end = start + hit.start()
                    break
        if not hit:
            return end


def _read_suffix(text: str, pos: int, periods: dict[str, str], hints: _Hints) -> int:
    while True:
        m = re.compile(r"\s*(?:nữa|nua)(?!\w)|\s*sau(?!\w)(?!\s+(?:khi|đó|do)(?!\w))", re.I).match(text, pos)
        if m:
            hints.relative = True
            pos = m.end()
            continue
        m = re.compile(r"\s*(?:kém|kem)\s*(\d{1,2})(?!\d)(?:\s*(?:phút|phut|p)(?!\w))?", re.I).match(text, pos)
        if m and not hints.minus and 0 < int(m.group(1)) < 60:
            hints.minus = int(m.group(1))
            pos = m.end()
            continue
        m = re.compile(r"\s*(?:ngày\s+mai|ngay\s+mai|sáng\s+mai|(?-i:mai))(?!\w)", re.I).match(text, pos)
        if m and not hints.tomorrow:
            hints.tomorrow = True
            if "sáng" in m.group(0).lower():
                hints.period = hints.period or "sáng"
            pos = m.end()
            continue
        m = re.compile(r"\s*(?:hôm\s+nay|hom\s+nay|nay)(?!\w)", re.I).match(text, pos)
        if m and not hints.today:
            hints.today = True
            pos = m.end()
            continue
        hit = None
        if not hints.period:
            for name, pat in periods.items():
                hit = re.compile(rf"\s*(?:buổi\s+|buoi\s+)?{pat}(?!\w)", re.I).match(text, pos)
                if hit:
                    hints.period = name
                    pos = hit.end()
                    break
        if not hit:
            return pos


def _duration_seconds(m: re.Match) -> float:
    if m.group("half"):
        return 1800.0
    if m.group("h"):
        total = _number(m.group("h")) * 3600.0
        total += float(m.group("hm") or m.group("hm2") or 0) * 60.0
        total += 1800.0 if m.group("hr") else 0.0
        return total + float(m.group("hs") or 0)
    if m.group("m"):
        total = _number(m.group("m")) * 60.0 + float(m.group("ms") or 0)
        return total + (30.0 if m.group("mr") else 0.0)
    return _number(m.group("s"))


def _wants_clock(m: re.Match, verb: str, hints: _Hints) -> bool:
    if m.group("ch"):
        return True
    raw = m.group("h")
    if not raw or not raw.isdigit() or int(raw) > 24 or m.group("hs") or hints.relative:
        return False
    if m.group("hu").lower() in ("tiếng", "tieng"):
        return False
    if m.group("hm") and int(m.group("hm")) > 59:
        return False
    if hints.any or hints.minus:
        return True
    if verb.startswith(("nhắc", "nhac", "báo", "bao", "remind")):
        return True
    return verb.startswith(("hẹn", "hen", "đặt", "dat")) and int(raw) > 12


def _resolve_clock(raw_h: str, minute: int, hints: _Hints, now: datetime.datetime) -> Optional[datetime.datetime]:
    hour = int(raw_h) % 24
    exact = int(raw_h) > 12 or hour == 0 or raw_h.startswith("0")
    if hints.minus and minute == 0:
        hour = (hour - 1) % 24 if exact or hour > 1 else 12
        minute = 60 - hints.minus

    shift = 1 if hints.tomorrow else 0
    if hints.period and int(raw_h) <= 12:
        if hints.period == "sáng":
            hour = 0 if hour == 12 else hour
        elif hints.period == "trưa":
            hour = hour + 12 if hour <= 3 else hour
        elif hints.period == "chiều":
            hour = hour + 12 if hour < 12 else hour
        elif hour == 12:
            hour = 0
            shift += 1 if hints.tomorrow else 0
        elif hour >= (5 if hints.period == "tối" else 7):
            hour += 12
        options = [hour]
    elif exact:
        options = [hour]
    elif hints.tomorrow:
        options = [hour + 12 if 1 <= hour <= 4 else hour]
    else:
        options = [hour, (hour + 12) % 24]

    base = now.replace(hour=0, minute=0, second=0, microsecond=0)
    if hints.tomorrow:
        return base + datetime.timedelta(days=shift, hours=options[0], minutes=minute)
    times = [base + datetime.timedelta(days=d, hours=h, minutes=minute) for d in (0, 1) for h in options]
    due = min(t for t in times if t > now)
    if hints.today and due.date() != now.date() and due.hour != 0:
        return None
    return due


def _clean_label(raw: str) -> str:
    label = re.sub(r"\s+", " ", raw).strip(" \t:,.;-–!?")
    label = re.sub(r"^(?:là|rằng|để|thì|phải)\s+", "", label, flags=re.I)
    label = re.sub(r"(?:^|\s+)(?:nhé|nha|nhe|với|đi\s+nha|đi\s+nhé)$", "", label, flags=re.I)
    return label.strip(" \t:,.;-–!?")


def parse_reminder(raw: str, now: datetime.datetime) -> Optional[ReminderRequest]:
    text = unicodedata.normalize("NFC", raw).strip()
    trig = _TRIGGER.search(text)
    if trig is None:
        return None
    verb = re.sub(r"\s+", " ", trig.group("verb").lower())
    accented = _has_accents(text)
    lead = text[: trig.start()].lower()
    if verb == "nhac" and (accented or (not trig.group("who") and re.search(r"(?:nghe|mo|bat|phat|tat)\s*$", lead))):
        return None
    if re.search(r"(?:đừng|dung|khỏi|khoi|không cần|khong can|không|khong)\s*$", lead):
        return None

    periods = _PERIODS if accented else _PERIODS_PLAIN
    best = None
    for m in _TIME.finditer(text):
        if m.start() < trig.end() and m.end() > trig.start():
            continue
        after = m.start() >= trig.end()
        floor = trig.end() if after else 0
        ceil = len(text) if after else trig.start()
        hints = _Hints()
        begin = _read_prefix(text, floor, m.start(), periods, hints)
        finish = _read_suffix(text[:ceil], m.end(), periods, hints)
        adjacent = after and not text[floor:begin].strip(" :,-")
        before = text[floor:begin]
        if re.search(rf"(?<!\w){_REPEAT}\s*$", before, re.I):
            return ReminderRequest(problem="Tui chưa biết nhắc lặp lại đâu, bạn hẹn từng lần giúp tui nha!")
        other_day = bool(re.search(rf"(?<!\w){_OTHER_DAY}\s*$", before, re.I))
        rank = 2 if adjacent else (1 if hints.any or m.group("ch") or other_day else 0)
        if rank and (best is None or rank > best[0]):
            best = (rank, m, hints, begin, finish, after, other_day)
    if best is None:
        return None

    _, m, hints, begin, finish, after, other_day = best
    is_clock = _wants_clock(m, verb, hints)
    if is_clock:
        if other_day or re.match(rf"\s*(?:,\s*)?{_OTHER_DAY}(?!\w)", text[finish:], re.I):
            return ReminderRequest(problem="Tui mới hẹn được trong hôm nay với ngày mai thôi, bạn đặt lại giúp tui nha!")
        minute = int(m.group("cm") or m.group("hm") or m.group("hm2") or (30 if m.group("hr") else 0))
        due = _resolve_clock(m.group("ch") or m.group("h"), minute, hints, now)
        if due is None:
            return ReminderRequest(problem="Giờ đó hôm nay qua mất rồi, bạn chọn giờ khác nha!")
        seconds = (due - now).total_seconds()
    else:
        seconds = _duration_seconds(m)
    if seconds > MAX_SECONDS:
        return ReminderRequest(problem="Xa quá tui nhớ không nổi, bạn hẹn trong vòng 30 ngày nha!")

    if after:
        label = _clean_label(text[trig.end() : begin] + " " + text[finish:])
        label = label or _clean_label(re.sub(r"^(?:clawd|ê|này|hey|ơi|hãy|nhớ|\s|,)+", "", text[: trig.start()], flags=re.I))
    else:
        label = _clean_label(text[trig.end() :]) or _clean_label(text[:begin] + " " + text[finish : trig.start()])
    return ReminderRequest(seconds=seconds, label=label or DEFAULT_LABEL, is_clock=is_clock)
