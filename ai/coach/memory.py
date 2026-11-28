"""Memory: missed topics are remembered and suggested for the next session (review after 1, 3, 7 days)."""
import datetime

INTERVALS = (1, 3, 7)

class Memory:
    def __init__(self): self.topics = {}   # topic -> {"first": date, "stage": int}
    def add_missed(self, topics, today):
        for t in topics:
            self.topics.setdefault(t, {"first": today, "stage": 0})
    def due(self, today):
        t0 = datetime.date.fromisoformat(today); out = []
        for t, m in self.topics.items():
            if m["stage"] < len(INTERVALS) and (t0 - datetime.date.fromisoformat(m["first"])).days >= INTERVALS[m["stage"]]:
                out.append(t)
        return out
    def mark_reviewed(self, topic):
        if topic in self.topics: self.topics[topic]["stage"] += 1
