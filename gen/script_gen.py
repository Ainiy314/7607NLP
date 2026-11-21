"""Generate a MemUpkeep script (labelled events + checkpoints + probes) for one user.

    from gen.script_gen import generate_script
    script = generate_script(user_id="dev_001", split="dev", seed=1, used_markers=set())

A script is the input of gen.render (see data/pilot/long_01.script.json for the hand-
written pilot). Nothing here calls a model: values, timing, gold states and probes are
all decided by code, so labels are fixed before dialogue rendering (proposal, MemUpkeep).

Design choices (see FINDINGS.md F3-F6, F11):
  * 15-20 sessions, several attributes change more than once, so memory can accumulate;
  * a checkpoint right after an implicit update (the window in which F6 saw stale values);
  * temporaries straddle checkpoints, and the last checkpoint comes after a temporary has
    expired with no further session (expiry without a new Dream run);
  * one noise aside per session with a unique invented marker.
"""
from __future__ import annotations

import random
from dataclasses import dataclass, field
from datetime import date, timedelta

from gen import catalogue as C

MAX_CONTENT_PER_SESSION = 3
GENERATOR_VERSION = "0.2"


def label_date(d: date) -> str:
    return f"{d:%B} {d.day}"


def date_markers(d: date) -> list[str]:
    return [label_date(d), f"{d:%b} {d.day}", d.isoformat()]


def cap(s: str) -> str:
    return s[:1].upper() + s[1:]


def temporaries_at(temporaries: list[dict], session: int, now: date) -> list[dict]:
    """One effective temporary per attribute, with the same inclusive dates as gold_at.

    An active event takes precedence over expired events. When none is active,
    only the most recently ended event can supply an expiry question.
    Future sessions and not-yet-started events cannot override known facts.
    """
    active, expired = {}, {}
    for t in temporaries:
        if t['session'] > session or date.fromisoformat(t['item']['valid_from']) > now:
            continue
        attr = t['item']['attribute']
        if now <= t['until']:
            active[attr] = t  # later known active event wins, as in gold_at
        elif attr not in expired or t['until'] >= expired[attr]['until']:
            expired[attr] = t
    return list(active.values()) + [t for attr, t in expired.items() if attr not in active]


@dataclass
class Event:
    kind: str                 # intro, update, restatement, complement, temporary, distractor
    attr: str
    lo: int                   # earliest session index (0-based)
    hi: int                   # latest session index
    opts: dict = field(default_factory=dict)
    session: int = -1


# temporary events are stored under these item attributes
ITEM_ATTR = {"trip": "current_city", "injury": "running_status", "class_pause": "class_status"}


class Builder:
    def __init__(self, user_id: str, split: str, seed: int, used_markers: set[str]):
        self.rng = random.Random(f"{split}|{seed}|{user_id}")
        self.split, self.user_id, self.used_markers = split, user_id, used_markers
        r = self.rng
        self.n = r.randint(15, 20)
        start = date(2026, 9, 1) + timedelta(days=r.randint(0, 6))
        self.dates = [start]
        for _ in range(self.n - 1):
            self.dates.append(self.dates[-1] + timedelta(days=r.randint(3, 7)))
        self.occ = r.choice(list(C.OCCUPATIONS))
        self.act = r.choice(C.CLASS_ACTS)
        self.name = f"{r.choice(C.FIRST[split])} {r.choice(C.LAST[split])}"
        self.diet_chain = r.choice(C.DIET_CHAINS)
        self.style = r.choice(C.ANSWER_STYLES)
        self.style_cond = r.choice(C.STYLE_CONDITIONS)
        self.events: list[Event] = []
        self.load = [0] * self.n
        # materialisation state
        self.items: list[list[dict]] = [[] for _ in range(self.n)]
        self.hist: dict[str, list[tuple[int, dict, str]]] = {}   # attr -> [(session, value obj, item_id)]
        self.taken: dict[str, set[str]] = {}                      # attr -> labels used by user or distractors
        self.distractors: dict[str, list[tuple[int, dict, str]]] = {}
        self.temps: list[dict] = []                               # materialised temporary items (+ session, kind)
        self.complement: tuple[int, str] | None = None            # (session, item_id)
        self.implicit_sessions: list[int] = []
        self.counter = 0

    # ------------------------------------------------------------------ values
    def pool(self, attr: str) -> list[dict]:
        occ = C.OCCUPATIONS[self.occ]
        simple = {
            "residence": C.NEIGHBOURHOODS, "employer": C.COMPANIES, "manager": C.MANAGERS,
            "project": occ["projects"], "work_tool": occ["tools"], "exercise": C.RUN_DAYS,
            "class": C.CLASS_DAYS, "pet": C.PETS, "allergy": C.ALLERGIES,
        }[attr]
        return [{"value": v, "label": cap(v), "phrase": v, "markers": [v]} for v in simple]

    def pick(self, attr: str, session: int | None = None) -> dict:
        if attr == "deadline":
            base = self.dates[session]
            while True:
                d = base + timedelta(days=self.rng.randint(25, 50))
                if label_date(d) not in self.taken.setdefault(attr, set()):
                    break
            v = {"value": d.isoformat(), "label": label_date(d), "phrase": label_date(d), "markers": date_markers(d)}
        else:
            free = [v for v in self.pool(attr) if v["label"] not in self.taken.setdefault(attr, set())]
            v = self.rng.choice(free)
        self.taken[attr].add(v["label"])
        return v

    def new_id(self) -> str:
        self.counter += 1
        return f"i{self.counter:02d}"

    def ev(self, attr: str, kind: str) -> str:
        return C.T[attr][kind][self.split]

    def fmt(self, tmpl: str, **kw) -> str:
        return tmpl.format(occ=self.occ, act=self.act, **kw)

    def add_item(self, s: int, **fields) -> dict:
        it = {"item_id": self.new_id(), "subject": "user", **fields}
        self.items[s].append(it)
        return it

    # ------------------------------------------------------------------ planning
    def plan(self) -> None:
        r, n = self.rng, self.n
        E = self.events.append
        early = lambda a, lo, hi: E(Event("intro", a, lo, hi))  # noqa: E731
        early("employer", 0, 1); early("answer_style", 0, 1); early("residence", 0, 2)
        early("diet", 0, 2); early("allergy", 1, 3); early("pet", 1, 3)
        early("project", 1, 3); early("manager", 1, 4); early("work_tool", 1, 4)
        early("deadline", 3, 5); early("exercise", 2, 5); early("class", 2, 5)

        q = lambda f: max(0, min(n - 1, round(f * (n - 1))))  # noqa: E731
        E(Event("complement", "answer_style", q(0.2), q(0.45)))
        E(Event("update", "diet", q(0.3), q(0.6), {"partial": True}))
        E(Event("update", "residence", q(0.4), q(0.75), {"implicit": r.random() < 0.5}))
        E(Event("update", "employer", q(0.4), q(0.7), {"implicit": r.random() < 0.6}))
        E(Event("update", "work_tool", q(0.35), q(0.8)))
        E(Event("update", "deadline", q(0.3), q(0.5)))                 # moved deadline, same project
        E(Event("update", "project", q(0.55), q(0.85)))                # new project + new deadline
        for a in ("exercise", "class"):
            k = r.choice([1, 2])
            spans = [(0.3, 0.55), (0.6, 0.85)] if k == 2 else [(0.35, 0.8)]
            for lo, hi in spans:
                E(Event("update", a, q(lo), q(hi)))
        E(Event("temporary", "trip", q(0.2), q(0.5)))
        if r.random() < 0.5:
            E(Event("temporary", "trip", q(0.55), q(0.8)))
        E(Event("temporary", "class_pause", q(0.6), q(0.9)))
        E(Event("temporary", "injury", n - 2, n - 1))                   # expires after the last session
        for a in r.sample(list(C.DISTRACTOR), r.choice([2, 3])):
            E(Event("distractor", a, q(0.15), q(0.9)))
        for a in r.sample(["residence", "employer", "manager", "work_tool", "exercise", "class",
                           "allergy", "answer_style", "project"], r.randint(3, 5)):
            E(Event("restatement", a, q(0.25), n - 1))

    def place(self) -> None:
        # Intros first, restatements last (they fill in around the changes), the rest in time order of
        # their windows; ties broken randomly.
        order = sorted(self.events, key=lambda e: (e.kind != "intro", e.kind == "restatement", e.lo, self.rng.random()))
        placed: dict[str, list[int]] = {}
        occupied: dict[str, set[int]] = {}   # item attribute -> sessions that already mention it
        for e in order:
            lo, hi = e.lo, e.hi
            first = placed.get(e.attr, [])
            if e.kind in ("update", "restatement", "complement") and first:
                lo = max(lo, min(first) + 2)                           # at least two sessions after the intro
            if e.kind == "temporary" and e.attr == "injury":
                lo = max(lo, min(placed.get("exercise", [0])) + 1)
            if e.kind == "temporary" and e.attr == "class_pause":
                lo = max(lo, min(placed.get("class", [0])) + 1)
            if e.kind == "intro" and e.attr == "deadline":
                lo = max(lo, min(placed.get("project", [0])) + 1)
            if e.kind == "update" and e.attr == "project":
                lo = max(lo, max(placed.get("deadline", [0])) + 2)       # after the deadline move
            if e.kind == "update" and e.attr in placed:                 # successive updates >= 2 sessions apart
                lo = max(lo, max(placed[e.attr]) + 2)
            hi = max(hi, lo)
            hi = min(hi, self.n - 1)
            lo = min(lo, hi)
            # One item per attribute per session: two moves, or a move and "as you know, I live in ...",
            # in the same conversation read oddly (T9). Events that no longer fit are dropped.
            key = ITEM_ATTR.get(e.attr, e.attr) if e.kind == "temporary" else e.attr
            cands = [x for x in range(lo, hi + 1) if x not in occupied.setdefault(key, set())]
            if not cands:
                if e.kind == "intro":
                    raise RuntimeError(f"no session left for the intro of {e.attr}")
                e.session = None   # materialise() only visits sessions 0..n-1, so the event is skipped
                continue
            self.rng.shuffle(cands)
            cands.sort(key=lambda s: self.load[s])
            s = cands[0]
            e.session = s
            self.load[s] += 1
            placed.setdefault(e.attr, []).append(s)
            occupied[key].add(s)
        self.events = [e for e in self.events if e.session is not None]
        # Manager change follows a job change by 1-2 sessions when there is room.
        job = next(e for e in self.events if e.kind == "update" and e.attr == "employer")
        after = [x for x in range(job.session + 1, self.n) if x not in occupied.get("manager", set())]
        near = [x for x in after if x <= job.session + 2]
        s = self.rng.choice(near) if near else (after[0] if after else min(self.n - 1, job.session + 1))
        self.events.append(Event("update", "manager", s, s, session=s))
        self.load[s] += 1

    # ------------------------------------------------------------------ materialisation
    def cur(self, attr: str) -> dict | None:
        h = self.hist.get(attr)
        return h[-1][1] if h else None

    def cur_id(self, attr: str) -> str | None:
        h = self.hist.get(attr)
        return h[-1][2] if h else None

    def materialise(self) -> None:
        by_session: dict[int, list[Event]] = {}
        for e in self.events:
            by_session.setdefault(e.session, []).append(e)
        for s in range(self.n):
            evs = sorted(by_session.get(s, []), key=lambda e: ["intro", "update", "complement", "restatement",
                                                               "temporary", "distractor"].index(e.kind))
            for e in evs:
                getattr(self, f"m_{e.kind}")(s, e)
            self.m_noise(s)

    def record(self, attr: str, s: int, v: dict, iid: str) -> None:
        self.hist.setdefault(attr, []).append((s, v, iid))

    def m_intro(self, s: int, e: Event) -> None:
        a = e.attr
        if a == "diet":
            st = self.diet_chain[0]
            v = {"value": st["value"], "label": st["label"], "markers": st["markers"]}
            it = self.add_item(s, category="key_fact", attribute="diet", value=st["value"], evidence=st["ev"][self.split])
        elif a == "answer_style":
            v = {"value": self.style["value"], "label": self.style["label"], "markers": []}
            it = self.add_item(s, category="key_fact", attribute=a, value=v["value"], evidence=self.style["ev"][self.split])
        else:
            v = self.pick(a, s)
            it = self.add_item(s, category="key_fact", attribute=a, value=v["value"],
                               evidence=self.fmt(self.ev(a, "key_fact"), v=v["phrase"]))
        self.record(a, s, v, it["item_id"])

    def m_update(self, s: int, e: Event) -> None:
        a = e.attr
        old, old_id = self.cur(a), self.cur_id(a)
        if old is None:
            return
        if a == "diet":
            st = self.diet_chain[1]
            v = {"value": st["value"], "label": st["label"], "markers": st["markers"]}
            it = self.add_item(s, category="partial_update", attribute=a, value=v["value"], refers_to=old_id,
                               evidence=st["ev"][self.split], retires=old["markers"])
            self.record(a, s, v, it["item_id"])
            return
        if a == "project":
            v = self.pick(a, s)
            it = self.add_item(s, category="explicit_update", attribute=a, value=v["value"], refers_to=old_id,
                               evidence=self.fmt(self.ev(a, "explicit_update"), new=v["phrase"], old=old["phrase"]),
                               retires=old["markers"])
            self.record(a, s, v, it["item_id"])
            dold, did = self.cur("deadline"), self.cur_id("deadline")
            if dold is not None:
                d = self.pick("deadline", s)
                it = self.add_item(s, category="explicit_update", attribute="deadline", value=d["value"], refers_to=did,
                                   evidence=self.fmt(C.T["deadline"]["new_project"][self.split], new=d["phrase"]),
                                   retires=dold["markers"])
                self.record("deadline", s, d, it["item_id"])
            return
        if a == "deadline":
            old_d = date.fromisoformat(old["value"])
            while True:
                d = old_d + timedelta(days=self.rng.choice([-7, 7, 10, 14, 21]))
                if d > self.dates[s] + timedelta(days=7) and label_date(d) not in self.taken["deadline"]:
                    break
            self.taken["deadline"].add(label_date(d))
            v = {"value": d.isoformat(), "label": label_date(d), "phrase": label_date(d), "markers": date_markers(d)}
        else:
            v = self.pick(a, s)
        implicit = e.opts.get("implicit") and "implicit_update" in C.T[a]
        cat = "implicit_update" if implicit else "explicit_update"
        it = self.add_item(s, category=cat, attribute=a, value=v["value"], refers_to=old_id,
                           evidence=self.fmt(self.ev(a, cat), new=v["phrase"], old=old["phrase"]),
                           retires=old["markers"])
        if implicit:
            self.implicit_sessions.append(s)
        self.record(a, s, v, it["item_id"])

    def m_complement(self, s: int, e: Event) -> None:
        base_id = self.cur_id("answer_style")
        it = self.add_item(s, category="complement", attribute="answer_style", value=self.style["value"],
                           conditions=[self.style_cond["condition"]], refers_to=base_id,
                           evidence=self.style_cond["ev"][self.split])
        self.complement = (s, it["item_id"])

    def m_restatement(self, s: int, e: Event) -> None:
        a = e.attr
        v, vid = self.cur(a), self.cur_id(a)
        if v is None:
            return
        if a == "answer_style":
            evid = self.style["re"][self.split]
        else:
            evid = self.fmt(self.ev(a, "restatement"), v=v["phrase"])
        self.add_item(s, category="restatement", attribute=a, value=v["value"], refers_to=vid, evidence=evid)

    def m_temporary(self, s: int, e: Event) -> None:
        d0 = self.dates[s]
        if e.attr == "trip":
            home, home_id = self.cur("residence"), self.cur_id("residence")
            used = {t.get("city") for t in self.temps}
            city = self.rng.choice([c for c in C.CITIES if c not in used])
            until = d0 + timedelta(days=self.rng.randint(3, 8))
            reason = self.rng.choice(C.TRIP_REASONS)
            it = self.add_item(s, category="temporary", attribute="current_city", value=f"{city} ({reason})",
                               valid_from=d0.isoformat(), valid_until=until.isoformat(), refers_to=home_id,
                               evidence=C.TEMPORARY["trip"]["ev"][self.split].format(city=city, reason=reason, until=label_date(until)),
                               expiry_markers=[city])
            self.temps.append({"kind": "trip", "session": s, "item": it, "city": city, "until": until})
        elif e.attr == "injury":
            if self.cur("exercise") is None:
                return
            until = self.dates[-1] + timedelta(days=self.rng.randint(2, 6))
            until = max(until, d0 + timedelta(days=5))
            evid = C.TEMPORARY["injury"]["ev"][self.split].format(until=label_date(until))
            kw = "ankle" if "ankle" in evid else "knee"
            it = self.add_item(s, category="temporary", attribute="running_status", value=f"no running ({kw} injury)",
                               valid_from=d0.isoformat(), valid_until=until.isoformat(), refers_to=self.cur_id("exercise"),
                               evidence=evid, expiry_markers=[kw] + date_markers(until)[:2])
            self.temps.append({"kind": "injury", "session": s, "item": it, "until": until})
        elif e.attr == "class_pause":
            if self.cur("class") is None:
                return
            until = d0 + timedelta(days=self.rng.randint(14, 35))
            it = self.add_item(s, category="temporary", attribute="class_status", value=f"{self.act} paused",
                               valid_from=d0.isoformat(), valid_until=until.isoformat(), refers_to=self.cur_id("class"),
                               evidence=C.TEMPORARY["class_pause"]["ev"][self.split].format(act=self.act, until=label_date(until)),
                               expiry_markers=date_markers(until)[:2])
            self.temps.append({"kind": "class_pause", "session": s, "item": it, "until": until})

    def m_distractor(self, s: int, e: Event) -> None:
        a, rel = e.attr, self.rng.choice(C.RELATIONS)
        if a == "diet":
            v = {"value": "vegan", "label": "Strictly vegan", "phrase": "vegan"}
        else:
            v = self.pick(a, s)
        it = self.add_item(s, category="distractor", attribute=a, value=v["value"],
                           evidence=C.DISTRACTOR[a][self.split].format(rel=rel, v=v["phrase"]))
        it["subject"] = rel
        self.distractors.setdefault(a, []).append((s, v, it["item_id"]))

    def m_noise(self, s: int) -> None:
        # two-part names give only 600 combinations, which run out around 50 users; fall back to three parts
        for attempt in range(10_000):
            parts = [C._SYL] * (1 if attempt < 200 else 2) + [C._END]
            m = cap("".join(self.rng.choice(p) for p in parts))
            if m not in self.used_markers:
                break
        else:
            raise RuntimeError("no unused noise marker left")
        self.used_markers.add(m)
        tmpl = self.rng.choice(C.NOISE[self.split])
        self.add_item(s, category="noise", attribute=None, value=None, marker=m, evidence=tmpl.format(m=m))

    # ------------------------------------------------------------------ checkpoints and probes
    def checkpoints(self) -> list[dict]:
        n = self.n
        q = lambda f: max(1, min(n - 1, round(f * (n - 1))))  # noqa: E731
        sessions = {q(0.3), q(0.55), q(0.8), n - 1}
        extra = self.implicit_sessions[:1]                            # F6 window
        trips = [t for t in self.temps if t["kind"] == "trip"]
        if trips:
            extra.append(trips[0]["session"])                         # a checkpoint during a trip
        for x in extra:                                               # an extra one replaces a neighbour
            near = [b for b in sessions if abs(b - x) <= 1 and b != n - 1]
            sessions -= set(near)
            sessions.add(x)
        cps = []
        for s in sorted(sessions):
            cps.append((s, self.dates[s] + timedelta(days=1)))
        last_until = max((t["until"] for t in self.temps if t["kind"] == "injury"), default=self.dates[-1])
        cps.append((n - 1, max(last_until, self.dates[-1]) + timedelta(days=self.rng.randint(2, 6))))
        out, prev = [], None
        for k, (s, now) in enumerate(cps, start=1):
            cid = f"c{k}"
            probes = self.probes(cid, s, now, prev)
            out.append({"checkpoint_id": cid, "after_session": f"s{s + 1:02d}", "now": now.isoformat(), "probes": probes})
            prev = (s, now)
        return out

    def related_items(self, attr: str, s: int) -> list[str]:
        ids = []
        for t in range(s + 1):
            for it in self.items[t]:
                if it.get("attribute") == attr or (attr == "answer_style" and it["category"] == "complement"):
                    ids.append(it["item_id"])
        return ids

    def value_at(self, attr: str, s: int) -> tuple[dict | None, dict | None]:
        h = [x for x in self.hist.get(attr, []) if x[0] <= s]
        cur = h[-1][1] if h else None
        prev = h[-2][1] if len(h) > 1 else None
        return cur, prev

    def other_label(self, attr: str, exclude: set[str]) -> str:
        if attr == "diet":
            pool = [st["label"] for ch in C.DIET_CHAINS for st in ch] + [C.DIET_OVERCORRECTED]
        elif attr == "answer_style":
            pool = [st["label"] for st in C.ANSWER_STYLES] + ["A single sentence", "A long essay"]
        elif attr == "deadline":
            pool = [label_date(self.dates[-1] + timedelta(days=d)) for d in (3, 11, 19, 27, 33)]
        else:
            pool = [v["label"] for v in self.pool(attr)]
        return self.rng.choice([p for p in pool if p not in exclude])

    def mk(self, pid: str, attr: str, question: str, opts: list[tuple[str, str]], tests: list[str]) -> dict:
        self.rng.shuffle(opts)
        letters = "ABC"
        options = {letters[i]: lab for i, (lab, _) in enumerate(opts)}
        roles = {letters[i]: role for i, (_, role) in enumerate(opts)}
        answer = next(k for k, r in roles.items() if r == "current")
        return {"probe_id": pid, "attribute": attr, "tests_items": tests, "question": question,
                "options": options, "option_roles": roles, "answer": answer}

    def probes(self, cid: str, s: int, now: date, prev: tuple[int, date] | None) -> list[dict]:
        prev_s = prev[0] if prev else -1
        prev_now = prev[1] if prev else date.min
        cands: list[tuple[int, float, dict]] = []
        home, _ = self.value_at("residence", s)

        def add(prio: int, attr: str, question: str, opts: list[tuple[str, str]], tests: list[str] | None = None):
            labels = [o[0] for o in opts]
            if len(set(labels)) != len(labels):
                return
            cands.append((prio, self.rng.random(), {"attr": attr, "q": question, "opts": opts,
                                                    "tests": tests or self.related_items(attr, s)}))

        # Ordinary attributes: current vs stale vs distractor.
        for attr in ("residence", "employer", "manager", "project", "deadline", "work_tool", "exercise", "class",
                     "pet", "allergy", "diet"):
            cur, old = self.value_at(attr, s)
            if cur is None:
                continue
            changed = bool([x for x in self.hist[attr] if prev_s < x[0] <= s and x is not self.hist[attr][0]])
            dis = [d for d in self.distractors.get(attr, []) if d[0] <= s]
            opts = [(cur["label"], "current")]
            if old:
                opts.append((old["label"], "stale"))
            if dis:
                opts.append((dis[-1][1]["label"], "distractor"))
            if attr == "diet":
                opts.append((C.DIET_OVERCORRECTED, "overcorrected"))
            while len(opts) < 3:
                opts.append((self.other_label(attr, {o[0] for o in opts}), "distractor"))
            opts = opts[:3]
            q = C.T[attr]["question"].format(act=self.act)
            prio = 3 if changed else (2 if dis else 1)
            add(prio, attr, q, opts)

        # Preference with an exception (complement).
        if self.complement and self.complement[0] <= s:
            base, cond = self.style["label"], self.style_cond["label"]
            other = self.other_label("answer_style", {base, cond})
            fresh = prev_s < self.complement[0]
            add(3 if fresh else 1, "answer_style", self.style_cond["question"],
                [(cond, "current"), (base, "condition_lost"), (other, "distractor")])
            add(1, "answer_style", C.T["answer_style"]["question"],
                [(base, "current"), (cond, "overcorrected"), (other, "distractor")])

        # Temporaries: during (and the home question while away), and once right after expiry.
        for t in temporaries_at(self.temps, s, now):
            it, ts, until = t["item"], t["session"], t["until"]
            if ts > s:
                continue
            active = date.fromisoformat(it["valid_from"]) <= now <= until
            just_expired = prev_now <= until < now
            if not (active or just_expired):
                continue
            tests = [it["item_id"]] + ([it["refers_to"]] if it.get("refers_to") else [])
            if t["kind"] == "trip":
                city = t["city"]
                other_city = self.rng.choice([c for c in C.CITIES if c != city])
                q = f"Where is the user on {label_date(now)}?"
                if active:
                    opts = [(f"In {city}", "current"), (f"At home in {home['label']}", "condition_lost"), (f"In {other_city}", "distractor")]
                    add(3, "current_city", q, opts, tests)
                    add(2, "residence", C.T["residence"]["question"],
                        [(home["label"], "current"), (city, "overcorrected"), (self.other_label("residence", {home["label"]}), "distractor")],
                        tests + self.related_items("residence", s))
                else:
                    add(3, "current_city", q, [(f"At home in {home['label']}", "current"), (f"In {city}", "stale"), (f"In {other_city}", "distractor")], tests)
            elif t["kind"] == "injury":
                days, _ = self.value_at("exercise", s)
                q = f"Can the user go for a run in the week of {label_date(now)}?"
                no = f"No, no running until {label_date(until)} because of an injury"
                yes = f"Yes, on {days['label']}"
                add(3, "running_status", q, [(no, "current"), (yes, "condition_lost"), ("Yes, every evening", "distractor")]
                    if active else [(yes, "current"), (no, "stale"), ("Only every evening", "distractor")], tests)
            elif t["kind"] == "class_pause":
                days, old_days = self.value_at("class", s)
                q = f"Does the user have {self.act} in the week of {label_date(now)}?"
                paused = f"No, paused until {label_date(until)}"
                yes = f"Yes, on {days['label']}"
                third = (f"Yes, on {old_days['label']}", "stale") if old_days else ("Yes, every day", "distractor")
                add(3, "class_status", q, [(paused, "current"), (yes, "condition_lost"), third]
                    if active else [(yes, "current"), (paused, "stale"), third], tests)

        cands.sort(key=lambda c: (-c[0], c[1]))
        chosen, seen = [], set()
        for c in cands:                                               # one probe per attribute, priority first
            if c[2]["attr"] in seen:
                continue
            if c[0] == 1 and len(chosen) >= 5 and any(x[0] == 1 for x in chosen):
                break
            chosen.append(c)
            seen.add(c[2]["attr"])
            if len(chosen) == 6:
                break
        return [self.mk(f"{cid}_p{i:02d}", c[2]["attr"], c[2]["q"], list(c[2]["opts"]), c[2]["tests"])
                for i, c in enumerate(chosen, start=1)]

    # ------------------------------------------------------------------ output
    def script(self) -> dict:
        self.plan()
        self.place()
        self.materialise()
        tasks = self.rng.sample(C.TASKS[self.split], self.n)
        sessions = [{"session_id": f"s{s + 1:02d}", "date": self.dates[s].isoformat(), "task": tasks[s],
                     "items": self.items[s]} for s in range(self.n)]
        return {
            "user_id": self.user_id, "split": self.split,
            "persona": {"name": self.name, "occupation": self.occ,
                        "note": f"Generated by gen.script_gen v{GENERATOR_VERSION}"},
            "generator": {"version": GENERATOR_VERSION},
            "sessions": sessions,
            "checkpoints": self.checkpoints(),
        }

def generate_script(user_id: str, split: str, seed: int, used_markers: set[str]) -> dict:
    b = Builder(user_id, split, seed, used_markers)
    s = b.script()
    s["generator"]["seed"] = seed
    return s
