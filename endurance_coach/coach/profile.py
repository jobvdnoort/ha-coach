"""1.8: the athlete profile, complete and correct. What intervals.icu knows (age, height, weight), what the athlete ever
said that didn't make it into the profile, and nothing that drops out of it unnoticed."""

import json
import logging
import re
import time
from datetime import date, datetime

from . import prompts

log = logging.getLogger(__name__)

NOTED = re.compile(r"\(noted \d{4}-\d\d-\d\d\)")
OLDER = "(from the earlier profile)"
# The athlete wants something out: then a line that's gone is what was asked.
REMOVE = re.compile(r"verwijder|\bweg\b|schrap|\bhaal\b|niet meer|klopt niet|onjuist|\bfout\b|remove|delete|no longer|not true|"
                    r"wrong|instead of|in plaats van", re.I)
# What the athlete reads when a topic is still open.
TOPIC_LABELS = {
    "parq": "the 7 health questions", "medical": "medical conditions", "medication": "medication you use",
    "injuries": "injuries and pains, also earlier ones", "basics": "your age, sex and height",
    "goals_why": "why your goals matter to you", "past_experience": "what worked and didn't work in earlier training",
    "sport_history": "your sport history and best results", "current_level": "how much you train now",
    "preferences": "what kind of training you like and dislike", "work_load": "your work: sitting or physical",
    "sleep": "how much and how well you sleep", "stress": "how busy or stressful life is now",
    "nutrition": "how you eat and drink around training", "diet": "allergies and what you don't eat",
    "availability": "which days you can train and for how long", "equipment": "where you train and with what",
    "communication": "how often and how directly you want to hear from me",
}


def _words(text: str) -> set[str]:
    return {w for w in re.findall(r"\w+", (text or "").lower()) if len(w) > 2 or w.isdigit()}


def overlap(text: str, other: set[str]) -> float:
    """The part of the words of `text` that is in `other`."""
    mine = _words(text)
    return len(mine & other) / len(mine) if mine else 1.0


class ProfileMixin:
    """Part of Staff."""

    LOST_BELOW = 0.4  # a line of which less than this part of the words is left, has gone
    READ_DAYS = 7
    READ_CHUNK, READ_MAX = 15000, 90000  # characters of the athlete's own messages

    # --- keeping it whole ------------------------------------------------------------------
    def add_profile_note(self, note, today: date, reason: str = "chat") -> bool:
        """A lasting fact at the end of the profile. It goes under its heading in the morning round."""
        note = re.sub(r"\s+", " ", str(note or "")).strip(" -")
        profile = self.store.get("profile") or ""
        if not note or note.lower() in profile.lower():
            return False
        self.store.set_profile(f"{profile}\n- {note} (noted {today.isoformat()})".strip(), reason)
        self.store.set("profile_review_due", True)
        return True

    def lost_lines(self, before: str, after: str, explained: list[str] | tuple = ()) -> list[str]:
        """Lines of the profile that are gone in the new version while nobody said why. New notes don't count: they are
        rewritten (and translated) when they are filed."""
        def named(text: str) -> bool:
            return any(overlap(text, _words(x)) >= self.LOST_BELOW
                       or _words(label := x.partition("(")[0]) and overlap(label, _words(text)) >= 0.5 for x in explained)
        left, lost = _words(after), []
        for line in before.split("\n"):
            text = re.sub(r"^[\s\-*•#]+", "", line).strip()
            if len(_words(text)) < 3 or NOTED.search(line) or text.endswith(":"):
                continue
            if overlap(text, left) < self.LOST_BELOW and not named(text):
                lost.append(text)
        return lost

    def after_intake_profile(self, new: str) -> str:
        """A second intake writes a new profile. What was known before and isn't in it anymore stays, marked as older."""
        lost = self.lost_lines(self.store.get("profile") or "", new)
        if not lost:
            return new
        self.store.set("profile_review_due", True)
        return new + "\n\n" + "\n".join(f"- {x} {OLDER}" for x in lost)

    async def update_profile(self, update: str) -> str:
        before = self.store.get("profile") or ""
        task = prompts.PROFILE_TASK.format(language=self.language, profile=before or "(empty)", update=update,
                                           headings=prompts.PROFILE_HEADINGS, rules=prompts.PROFILE_RULES)
        profile = (await self.llm.text("You maintain an athlete profile for a coaching staff.",
                                       [{"role": "user", "content": task}], effort="low", max_tokens=6000) or "").strip()
        if not profile or before and (self.store.get("profile") != before or len(profile) < 0.6 * len(before)):
            # Changed meanwhile, or a "profile" that lost half of what was in it: only the new part is added.
            log.warning("The updated profile isn't usable; adding the update as a note")
            self.add_profile_note(update, self.today(), "/profile")
            return self.store.get("profile")
        lost = [] if REMOVE.search(update) else self.lost_lines(before, profile, [update])
        if lost:
            log.info("Kept %d line(s) of the profile that the update dropped", len(lost))
            profile += "\n" + "\n".join(f"- {x} {OLDER}" for x in lost)
            self.store.set("profile_review_due", True)  # e.g. an old line the update replaced: sorted out there
        self.store.set_profile(profile, "/profile")
        return profile

    # --- what the athlete said that isn't in it --------------------------------------------------
    def _own_messages(self, since: float) -> list[tuple[float, str]]:
        rows = self.store.db.execute("SELECT ts, text FROM conversation WHERE role='user' AND ts>? ORDER BY id", (since,))
        return [(r["ts"], r["text"].strip()) for r in rows
                if len((r["text"] or "").strip()) >= 15 and not r["text"].strip().startswith("/")]

    async def complete_profile(self, today: date, force: bool = False) -> list[str]:
        """Once a week, and the first time over everything: reads back what the athlete wrote and adds the lasting facts
        that aren't in the profile. A fact only counts with the athlete's own words, which are looked up."""
        if not self.store.get("profile") or self.intake_active():
            return []
        read = self.store.get("profile_read") or {"ts": 0, "day": ""}
        if not force and read["day"] and (today - date.fromisoformat(read["day"])).days < self.READ_DAYS:
            return []
        now, messages = time.time(), self._own_messages(read["ts"])
        chunks, size, left = [[]], 0, self.READ_MAX
        for ts, text in reversed(messages):  # the newest matter most when there's too much
            text = text[:3000]
            left -= len(text)
            if left < 0:
                break
            if size + len(text) > self.READ_CHUNK and chunks[-1]:
                chunks.append([])
                size = 0
            chunks[-1].append((ts, text))
            size += len(text)
        added: list[str] = []
        for chunk in reversed([c[::-1] for c in chunks if c]):
            added += await self._read_back(chunk, today)
        self.store.set("profile_read", {"ts": now, "day": today.isoformat()})
        return added

    async def _read_back(self, chunk: list[tuple[float, str]], today: date) -> list[str]:
        said = "\n".join(f"[{datetime.fromtimestamp(ts).date().isoformat()}] {text}" for ts, text in chunk)
        task = prompts.PROFILE_READ_TASK.format(
            today=today.isoformat(), language=self.language, rules=prompts.PROFILE_RULES, profile=self.store.get("profile"),
            basics=self.basics_text() or "(nothing)", log=self.log_text(today), races=self.races_text(today),
            goals=self.goals_text(today), fixed=self.fixed_text(), said=said)
        result = await self.llm.json("You maintain an athlete profile for a coaching staff.",
                                     [{"role": "user", "content": task}], prompts.PROFILE_READ_SCHEMA, effort="low",
                                     max_tokens=3000)
        texts, added = [_words(text) for _, text in chunk], []
        for x in result.get("facts") if isinstance(result.get("facts"), list) else []:
            if not isinstance(x, dict):
                continue
            fact, quote = (str(x.get(k) or "").strip() for k in ("fact", "quote"))
            if not fact or not _words(quote) or max(overlap(quote, t) for t in texts) < 0.75:
                log.info("Not in the athlete's own words, so not in the profile: %s", fact)
                continue
            if self.add_profile_note(fact, today, "read back"):
                added.append(fact)
        if added:
            self.store.set("profile_learned", (self.store.get("profile_learned") or []) + added)
        return added

    def learned_text(self) -> str:
        """For the morning message: what was added to the profile, so the athlete can correct it."""
        facts = self.store.get("profile_learned") or []
        if not facts:
            return ""
        self.store.delete("profile_learned")
        more = [self.t("… and {n} more, see /profile", n=len(facts) - 6)] if len(facts) > 6 else []
        return "\n".join([self.t("👤 I read back what you told me and added this to your profile:")]
                         + [f"• {x}" for x in facts[:6] + more] + [self.t("Something wrong? Just tell me.")])

    # --- what is known otherwise ---------------------------------------------------------------------
    def basics_text(self) -> str:
        b = self.store.get("basics") or {}
        return json.dumps(b, ensure_ascii=False) if b else ""

    def medical_hold(self) -> str:
        """The line in the profile that asks for a doctor's OK before training hard, or empty."""
        return (self.store.get("profile_gaps") or {}).get("hold") or ""

    def _checked_hold(self, quote, profile: str) -> str:
        """Only when that line really is in the profile: it takes the hard sessions out."""
        quote = str(quote or "").strip()
        return quote[:160] if len(_words(quote)) > 1 and overlap(quote, _words(profile)) >= 0.8 else ""

    def knowledge_text(self) -> str:
        """Under the profile: what was measured, and what the coach still wants to know."""
        b, lines = self.store.get("basics") or {}, []
        parts = [self.t("{n} years", n=b["age"]) if b.get("age") else "",
                 {"M": self.t("man"), "F": self.t("woman")}.get(b.get("sex"), ""),
                 f"{b['height_cm']} cm" if b.get("height_cm") else "", f"{self.t.number(b['weight_kg'])} kg" if b.get("weight_kg") else "",
                 self.t("resting heart rate {n}", n=b["resting_hr"]) if b.get("resting_hr") else ""]
        if any(parts):
            lines.append(f"📏 {self.t('From intervals.icu')}: " + " · ".join(p for p in parts if p))
        gaps = self.profile_gaps()
        if gaps:
            lines.append("❓ " + self.t("What I don't know yet:") + "\n" + "\n".join(
                f"• {self.t(TOPIC_LABELS[g])}" for g in gaps) + "\n" + self.t(
                "Answer as much as you like in one message; otherwise I'll ask now and then."))
        elif self.store.get("profile_gaps"):
            lines.append("✅ " + self.t("I know everything I need to coach you well. Something changed? Just tell me."))
        return "\n\n".join(lines)
