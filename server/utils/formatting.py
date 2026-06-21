import datetime


def human_date(date_str: str) -> str:
    target = datetime.date.fromisoformat(date_str)
    today = datetime.date.today()
    delta = (target - today).days

    if delta == 0:
        return "today"
    elif delta == 1:
        return "tomorrow"
    elif 2 <= delta <= 6:
        return f"on {target.strftime('%A')}"
    else:
        day = target.day
        suffix = "th" if 11 <= day <= 13 else {1: "st", 2: "nd", 3: "rd"}.get(day % 10, "th")
        return f"on {target.strftime('%B')} {day}{suffix}"


def human_time(time_str: str) -> str:
    h, m = map(int, time_str.split(":"))
    if h == 0:
        return "midnight" if m == 0 else f"12:{m:02d}am"
    elif h == 12:
        return "noon" if m == 0 else f"12:{m:02d}pm"
    elif h < 12:
        return f"{h}am" if m == 0 else f"{h}:{m:02d}am"
    else:
        return f"{h - 12}pm" if m == 0 else f"{h - 12}:{m:02d}pm"
