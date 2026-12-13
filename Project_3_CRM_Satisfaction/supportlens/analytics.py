"""Descriptive cohort comparisons; every percentage retains its denominator."""

from dataclasses import asdict
from datetime import timedelta
from statistics import median


def percent(numerator, denominator):
    return round(100 * numerator / denominator, 1) if denominator else None


def summary(rows):
    scores = [r.rating for r in rows if r.rating is not None]
    invited = sum(r.surveyed for r in rows)
    satisfied = sum(s >= 4 for s in scores)
    return {
        "closed": len(rows),
        "surveyed": invited,
        "rated": len(scores),
        "satisfied": satisfied,
        "low": sum(s <= 2 for s in scores),
        "csat": percent(satisfied, len(scores)),
        "response_rate": percent(len(scores), invited),
        "invitation_rate": percent(invited, len(rows)),
        "median_reply_min": median(r.first_reply_min for r in rows) if rows else None,
    }


def report(tickets, days, channel=None, topic=None, page=1):
    end = max(t.closed_on for t in tickets)
    start = end - timedelta(days=days - 1)
    prior_start = start - timedelta(days=days)
    filtered = [
        t
        for t in tickets
        if (channel is None or t.channel == channel)
        and (topic is None or t.topic == topic)
    ]
    current = [t for t in filtered if start <= t.closed_on <= end]
    previous = [t for t in filtered if prior_start <= t.closed_on < start]
    now, prior = summary(current), summary(previous)
    # A short import may only cover part of the preceding window.
    comparable = min(t.closed_on for t in tickets) <= prior_start
    delta = (
        round(
            100
            * (now["satisfied"] / now["rated"] - prior["satisfied"] / prior["rated"]),
            1,
        )
        if comparable and now["rated"] and prior["rated"]
        else None
    )
    trend = []
    for offset in range(0, days, 7):
        left = start + timedelta(days=offset)
        right = left + timedelta(days=6)
        trend.append(
            {
                "start": left,
                "end": right,
                **summary([t for t in current if left <= t.closed_on <= right]),
            }
        )
    groups = []
    for name in sorted({t.topic for t in current}):
        metrics = summary([t for t in current if t.topic == name])
        groups.append({"topic": name, **metrics, "small_sample": metrics["rated"] < 10})
    groups.sort(key=lambda g: (-g["low"], g["topic"]))
    low = sorted(
        (t for t in current if t.rating is not None and t.rating <= 2),
        key=lambda t: (t.rating, not t.reopened, -t.resolution_min, t.ticket_id),
    )
    size = 5
    return {
        "start": start,
        "end": end,
        "previous_start": prior_start,
        "previous_end": start - timedelta(days=1),
        "previous_window_covered": comparable,
        "summary": now,
        "previous": prior,
        "delta_pp": delta,
        "trend": trend,
        "topics": groups,
        "queue": {
            "total": len(low),
            "page": page,
            "size": size,
            "tickets": [asdict(t) for t in low[(page - 1) * size : page * size]],
        },
    }
