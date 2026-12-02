"""The coaching staff and the sports, in one place.

The head coach is always there and doesn't depend on a sport. Specialists and sport coaches are either on the
fixed staff (the athlete's `team` setting: they join every weekly meeting) or on call: the head coach brings them in
when there's a concrete reason (a niggle, a dip, a race coming up).

Adding a sport (e.g. Hyrox) = one Sport and its coach Role below, translations (panel.html, translations/*.yaml)
and the team list in config.yaml. A test checks that config.yaml matches this file.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class Role:
    id: str
    title: str
    emoji: str
    focus: str  # one line: what this coach covers (every coach sees it)
    task: str  # what this coach does in the weekly meeting
    when: str  # when the head coach brings this coach in on call
    sport: str = ""  # the sport module this coach belongs to
    fixed: bool = True  # can be on the fixed staff (False: only on call)
    media_only: bool = False  # only started by a photo or video the athlete sends, never by the head coach


@dataclass(frozen=True)
class Sport:
    id: str
    label: str
    coach: str  # role id
    activity_types: tuple[str, ...]  # intervals.icu activity types that count as this sport
    workout_types: tuple[str, ...]  # sport values the plan may use for this sport
    race_types: tuple[str, ...] = ()  # sport values for races in this sport
    target_choices: tuple[str, ...] = ()  # how training targets can be given (first = default); () = no setting
    default_target: str = ""


SPORTS: dict[str, Sport] = {s.id: s for s in (
    Sport("swim", "Swim", "swim", ("Swim", "OpenWaterSwim"), ("Swim",), ("Swim",),
          ("pace zone", "pace range", "heart rate zone", "heart rate range"), "pace zone"),
    Sport("bike", "Bike", "bike", ("Ride", "VirtualRide", "GravelRide", "MountainBikeRide", "EBikeRide"),
          ("Ride", "VirtualRide"), ("Ride",),
          ("power zone", "power range", "heart rate zone", "heart rate range"), "power range"),
    Sport("run", "Run", "run", ("Run", "VirtualRun", "TrailRun"), ("Run",), ("Run",),
          ("pace zone", "pace range", "heart rate zone", "heart rate range"), "pace range"),
    Sport("strength", "Strength", "strength", ("WeightTraining", "Workout"), ("WeightTraining", "Workout")),
)}

# Activity types that belong to no sport module but still get a group in the data.
EXTRA_GROUPS = {"Yoga": "mobility"}
# Race kinds that span several sports or none.
EXTRA_RACE_TYPES = ("Triathlon", "Other")

SPECIALISTS = (
    Role("analyst", "Sports scientist", "📊",
         "training load, trends, intensity distribution, compliance, physiology",
         """Review the data pack as the team's sports scientist. Report: weekly volume and load trend per
sport, CTL/ATL/TSB and ramp rate, intensity distribution if you can infer it, planned-vs-done compliance, standout sessions,
and anything unusual in the numbers. End with 3 numbered facts the other coaches must take into account. Max 250 words.""",
         "the numbers look unusual (a big jump in load, form far below normal, sessions far off plan)"),
    Role("recovery", "Recovery coach", "😴",
         "HRV, sleep, fatigue, wellbeing, injuries and niggles (physio questions), mobility",
         """Review HRV, resting HR, sleep, subjective wellness, the athlete's check-ins and what they
told the coach recently. Judge readiness for next week (green / amber / red) with reasons, flag injury signals, and give
concrete recommendations (rest days, easy weeks, sleep, mobility). For niggles and injuries: what to watch, what to
avoid, and when to see a physio or doctor. Max 200 words.""",
         "pain, a niggle, cramp, an injury or illness, bad sleep, very low HRV or high fatigue"),
    Role("nutrition", "Nutrition coach", "🍌",
         "daily fuelling, fuelling during sessions, race nutrition",
         """Review what the athlete ate and drank around sessions (from check-ins) against duration and
intensity. Estimate carbs per hour and fluid per hour where possible, link fuelling to how sessions went (fading late, GI
issues), and give specific fuelling targets for next week's key sessions, especially the long ones. Max 200 words.""",
         "a race within a few weeks, fading late in long sessions, stomach problems, questions about food or weight"),
    Role("mental", "Mental coach", "🧠",
         "motivation, stress, race nerves, balance with life",
         """Look at how the athlete feels (check-ins, what they told the coach: motivation, stress, nerves,
life outside sport) and at the upcoming races. Give 2-3 concrete tips for this week: mindset, race nerves, balance with work
and life, keeping it fun. Max 150 words.""",
         "low motivation, stress, a dip in mood, race nerves, trouble combining training with life"),
)

SPORT_COACHES = (
    Role("swim", "Swim coach", "🏊", "swim technique, key swim sessions, progression",
         """Review the swim sessions: frequency, volume, pace per 100m, consistency.
Propose 1-3 swim sessions for next week with purpose and rough structure. Max 180 words.""",
         "a question about swimming, swim technique or open water", sport="swim"),
    Role("bike", "Bike coach", "🚴", "bike training, power, key rides, progression",
         """Review the bike sessions: volume, power/HR, intensity, long ride quality.
Propose the bike key sessions for next week with purpose and rough structure. Max 180 words.""",
         "a question about cycling, power, the bike position or a key ride", sport="bike"),
    Role("run", "Run coach", "🏃", "running technique, key runs, paces, progression",
         """Review the run sessions: volume, pace, long run, signs of overload (impact sport, watch the ramp).
Propose the run key sessions for next week with purpose and rough structure. Max 180 words.""",
         "a question about running, paces or running technique", sport="run"),
    Role("strength", "Strength & mobility coach", "🏋️", "strength, mobility, injury prevention",
         """Look at the training load, niggles and the athlete's sports. Propose 1-2 short
strength/mobility sessions that support the other training without hurting the key sessions (placement in the week
matters). Max 150 words.""",
         "a question about strength training or exercises, or a recurring niggle that strength work could help", sport="strength"),
)

# Reserved: started only when the athlete sends a photo or video (squat, swim stroke, bike position). The analysis
# itself comes in a later version; until then the athlete is asked to describe it in words.
FORM = Role("form", "Form & video analyst", "🎥", "technique from photos and videos (squat, swim stroke, bike position)",
            "", "the athlete sends a photo or video", fixed=False, media_only=True)

# Order as shown in the settings (and as in the team list of earlier versions).
ROLES: dict[str, Role] = {r.id: r for r in (SPECIALISTS[0], SPECIALISTS[1], SPECIALISTS[2], *SPORT_COACHES,
                                            SPECIALISTS[3])}
FIXED_ROLES = [r.id for r in ROLES.values() if r.fixed]
MEDIA_ROLES: dict[str, Role] = {FORM.id: FORM}

# Roles of earlier versions. Still accepted in stored settings (Home Assistant refuses options with an unknown value),
# ignored when loading, and still shown in the minutes of old meetings.
LEGACY_ROLES = {"triathlon": ("Triathlon coach", "🏅")}  # merged into the head coach in 1.2

DEFAULT_TEAM = ["analyst", "recovery", "nutrition", "swim", "bike", "run"]


def title_emoji(role: str) -> tuple[str, str] | None:
    """Title and emoji of a role, also for roles of earlier versions (minutes of old meetings)."""
    if role in ROLES:
        return ROLES[role].title, ROLES[role].emoji
    if role in MEDIA_ROLES:
        return MEDIA_ROLES[role].title, MEDIA_ROLES[role].emoji
    return LEGACY_ROLES.get(role)


def clean_team(team) -> list[str]:
    """The fixed staff in a stored team list: known roles only, in the usual order (drops roles of earlier versions)."""
    team = list(team or [])
    return [r for r in FIXED_ROLES if r in team]


def activity_groups() -> dict[str, str]:
    """intervals.icu activity type -> sport id."""
    out = {t: s.id for s in SPORTS.values() for t in s.activity_types}
    return {**out, **EXTRA_GROUPS}


def workout_types() -> list[str]:
    return [t for s in SPORTS.values() for t in s.workout_types]


def race_types() -> list[str]:
    return [t for s in SPORTS.values() for t in s.race_types] + list(EXTRA_RACE_TYPES)


def target_choices() -> dict[str, list[str]]:
    return {s.id: list(s.target_choices) for s in SPORTS.values() if s.target_choices}


def default_targets() -> dict[str, str]:
    return {s.id: s.default_target for s in SPORTS.values() if s.target_choices}
