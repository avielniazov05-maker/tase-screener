"""כמה שניות לחכות עד העדכון הבא, או כלום אם נגמר יום המסחר. הפעלה: python next_run.py success|failure

GitHub מאחר מאוד בהרצות לפי שעון, ולכן כל עדכון מפעיל את הבא אחריו (update.yml).
הנתונים מגיעים בעיכוב של כ-18 דקות, ולכן העדכונים מתחילים ונגמרים אחרי שעות המסחר."""
import datetime as dt
import sys
from zoneinfo import ZoneInfo

EARLIEST, OPEN = dt.time(7, 0), dt.time(10, 20)
CLOSE, CLOSE_FRIDAY = dt.time(17, 50), dt.time(14, 25)
EVERY, AFTER_FAILURE = 13 * 60, 45 * 60


def wait(now, ok=True):
    end = dt.datetime.combine(now.date(), CLOSE_FRIDAY if now.weekday() == 4 else CLOSE)
    if now.weekday() > 4 or now.time() < EARLIEST or now >= end:
        return None
    opening = (dt.datetime.combine(now.date(), OPEN) - now).total_seconds()
    seconds = max(EVERY if ok else AFTER_FAILURE, opening)
    return int(min(seconds, (end - now).total_seconds())) + 1  # האחרון תמיד אחרי הסגירה


if __name__ == "__main__":
    seconds = wait(dt.datetime.now(ZoneInfo("Asia/Jerusalem")).replace(tzinfo=None), sys.argv[1] == "success")
    print(seconds or "")
