# Changelog

## 1.8.3
- **Fix: "I didn't run yesterday, I want to run today" moved nothing**, while the coach said it did. The coach could only change sessions from today on, so a missed one was out of reach. A session you missed in the last seven days can now be moved to today or later, only when you ask for it, with **↩️ Undo**
- **The coach no longer says something was moved when it wasn't**: when a change comes to nothing it's tried once more by itself. If it still doesn't work, or there's a reason not to do it, you get that instead of "done"
- **No more telling the same thing twice**: after the coach's reply you only see what really changed in your calendar, and why when it's different from what you asked
- **Fix: "The coach returned an incomplete answer, please try again"**: an unreadable or cut-off answer from the AI is now asked again automatically, with more room. If you do still get this message, it's in your own language

## 1.8.2
- **Fix: a session you asked to move while answering about your training stayed where it was**, and the coach told you to change it yourself. In the check-in after a session the coach couldn't change anything and didn't see your calendar. "Put the FTP test on Monday" is now carried out in intervals.icu right away there too, with the list of what changed and **↩️ Undo**
- **Your intervals.icu calendar is the plan** ⭐: for the coming two weeks the coach reads it again every time you talk, with the day each session is really on, instead of going by what it remembers. What it planned further ahead is shown to it separately. Moved or deleted something yourself? Then the coach knows that in its very next answer
- **Sessions you put in your calendar yourself can be moved or taken out by the coach too**, only when you ask for it. The rest of that session stays as it is
- When you ask for a change and nothing changed, the coach always says so
- **Fix**: a session you deleted in intervals.icu could still be part of the plan the coach talked about

## 1.8.1
- **Fix: asked for your average over 20 minutes when you had already said you stopped early**: the part that reads a threshold test didn't know what you told in the check-in. A test without a complete, evenly held block is now judged with the recording and with what you said about it: how long you held it, why you stopped, and what it says about your threshold, knowing that it wasn't a complete test. The coaches use that for the coming sessions and the next test; your threshold stays as it is
- **Fix: a test cut short after 13 to 18 minutes could be read as a lower threshold**, because the easy minutes after it were counted in
- **Fix: watts or a pace in a message about something else** ("I held 252 watts for 8 minutes") was taken as your test result while that question was open. Only a plain answer counts right away now; anything else is read with the rest of what you said
- A test that was cut short doesn't count as done: a new one can be planned after a few days instead of after six weeks

## 1.8.0
- **The coach tells you about the update**: once after updating you get a message with what's new and what the coach can do now, with an apology for the confusing messages of before. Everyone in the household gets it from their own coach. Not at night: then it's part of the morning message
- **Safety limits on every plan** ⭐: because the sessions go into your calendar by themselves, they're now held against fixed rules first. Plain arithmetic against what you really did, no AI: a week (and your running hours) grows only so much, the longest session grows in steps, no hard days in a row and at most three a week, a lighter week after at most four, and short and easy sessions in the days after an illness. A plan that goes over is sent back to the head coach once; what's still too much is made lighter. You see what and why (🛡️). Asked for it yourself? Then it happens, with a word of warning
- **Threshold tests** ⭐: every six to eight weeks the coach plans a test (20 minutes running or cycling, 400 + 200 metres swimming) instead of a hard session, not around a race, an injury or an illness. It reads the result, tells you how much you gained and asks whether the new threshold may go into intervals.icu, so your zones and targets are right again. Can't it be read from your watch, then the coach asks for your average
- **Your profile, complete** ⭐: the coach reads back everything you ever wrote to it and adds the lasting facts that were missing from your profile (days you can't train, allergies, equipment…), only with your own words as proof. You see in the morning message what was added. After that once a week
  - **`/profile` also shows what the coach doesn't know yet**, and your age, height and weight from intervals.icu. The coaches now know those too, and your heart-rate and power zones (never your date of birth, name or e-mail address)
  - **Nothing disappears unnoticed**: an update, a second intake or tidying up could drop lines from your profile. Those are now put back, unless you asked for it or the coach says why
  - A lasting fact you mention in a check-in or write in intervals.icu now reaches your profile as well
  - A heart condition or heart medication in your profile without a doctor's OK keeps hard sessions and tests out of your plan
- **Fix: minutes that didn't match the workout**: a session of "60 minutes" with steps of 100 minutes on your watch. The steps now decide. A swim step written as `400m` (400 minutes in intervals.icu) becomes metres

## 1.7.0
- **The coach sees what you do in intervals.icu yourself** ⭐: with every check for new activities it also looks at your calendar and at what you wrote. In the morning it goes in the one morning message
  - **A race** you put in your calendar becomes a goal right away, and the road to it is worked out. Moved it? The coach moves along. Gone from the calendar? The coach asks whether it's off
  - **Holiday, sick or injured** marked in the calendar goes into the logbook with its period, and the sessions ahead are adjusted
  - **Your own sessions** (a club ride, a run with friends) are respected and planned around. A session of the coach you move or delete stays that way
  - **What you write**: notes in the calendar, a comment with a day and notes with an activity are read. What matters goes to the logbook, the team or your goals. Up to now the coaches saw only the title of a calendar item
- **Goals measured every week**: weight, FTP and other numbers are recorded per goal. `/goals` shows whether you're ahead of, on or behind schedule (for goals with a target number and a date, e.g. 75 kg by 1 June), and the coaches adjust to it
- **Fix**: a session that came in later (logged by hand, or a late sync) no longer counts as missed

## 1.6.0
- **The coach plans, you steer** ⭐: with *Plan review* on **the coach plans** the sessions go straight into your intervals.icu calendar. No more approving each session: look at your calendar and say what can't be done or should be different. **Already coached? Nothing changes until you say so**: the coach asks once, in a morning message. For new installations it's the default; *session by session* and *all at once* work as before
- **The road to your goal** (`/season`, new button in the panel): the whole period up to your next race or goal in phases (e.g. base, build, peak, taper) with load, key sessions and a milestone per phase. All coaches plan from it, and each phase start is a note in your calendar. It's worked out again when your goal changes or progress asks for it
- **Always weeks ahead**: the staff writes out the next four weeks in time, so your plan never runs out. What comes after a race is planned once it's run
- **Ill? Into the calendar, sessions out**: an illness you tell about becomes a sick period in intervals.icu that grows until you're better, sessions that don't go ahead are taken out, and afterwards the coach builds up step by step. Also for injuries and days away the coming sessions are adjusted. Even when the AI can't be reached, today's and tomorrow's sessions come out when you're ill
- **Changes only what has to change**: a change from the chat moves, shortens, removes or adds those sessions, instead of a new version of the whole plan to go through. You see exactly what changed, with **↩️ Undo**
- **Adjusts to your progress**: at the weekend your week, pace, weight and recovery are held against the road to your goal, and what's ahead is adjusted. In between only with a reason: missed sessions, or poor recovery two days in a row
- **One message in the morning**: changes, advice, race day, a look back and the question are always one message with at most one question, also when the two morning times differ (on question days at the *Morning check-in time*). Reminders about yesterday wait until noon

## 1.5.2
- **Fix: "are you free of symptoms tomorrow morning (Thu 24/12)?" on the 24th itself**: a question the head coach planned for the next day was sent exactly as written the day before. It's now always put in the words of the moment it's asked, also when you said nothing in between
- **Fix: three messages in one morning**: the morning advice, a planned question and the morning question came one after the other. A planned question now goes into the morning question (or under the morning advice on other days), and as long as a question of today is unanswered no second one is added
- **One morning message when you want it**: set *Morning time* and *Morning check-in time* to the same time (the default) and the advice and the question come as one message
- **One question at a time, that fits the day**: the morning question asks one thing (at most one short extra), and doesn't ask if you look forward to a session when you're ill or were advised to rest
- **Days and dates**: the coaches see the weekday, "today" and "tomorrow" with every planned session, and in the chat when each message was written, so "tomorrow" in yesterday's message isn't read as from today
- **The go/skip advice doesn't claim to move a session**: it wrote "moved to Sunday" while nothing changed in the calendar. It now names the day and says you can have it moved
- **Fix: a check-in that waited for an answer to a question you never saw**: the coach's follow-up question was sometimes missing from the message. It's now always in there, and no longer twice in the coach's memory
- **Remembered now**: what you say while going through a plan, the mid-week check and its proposal, what you kept, removed or put back, and a message the AI couldn't answer ("try again" is enough)
- **Logbook**: news with a missing or wrong entry number was dropped silently; it's now matched by title or saved as a new entry. An end date that isn't a date is left out
- A planned question, a profile question or a logbook question isn't lost any more when the AI can't be reached at that moment

## 1.5.1
- **Fix: a coach's advice came in two versions**: some models (Mistral in particular) wrote a note for the head coach and a text for you in one message, in telegram style. A consulted coach now writes one message, to you, in normal sentences
- **A stricter coach when you ask for it**: when you ask for a tougher coach (or your profile says so), the coach says plainly when a session was too hard or skipped, holds you to the plan and rest days, and names the consequence for your goal. Without that request nothing changes
- **No more "let's look at your workout later"**: once a session has been checked in on, the coach gives its view right away instead of promising a review

## 1.5.0
- **Plan several weeks at once** ⭐: "plan the coming four weeks" in the chat, the new **🗓️ Plan the next 4 weeks** button in the Sunday message (and in the Monday message when there's no plan yet), or `/meeting 4` (2 to 5 weeks works too). Up to now a plan was one week, at most two
- **A block, not four weeks in a row**: the head coach first outlines the whole block, working back from your races and goals: what comes first (the biggest limiter or the base for what follows), which weeks build, where a lighter week or a taper belongs, how a race inside the period fits (taper before, recovery after). Then every week is written out from that outline, all weeks at the same time, so the answers stay as short and reliable as a one-week plan. The staff reports (sports scientist, sport coaches, nutrition…) are written for the whole block
- **Your agenda is taken into account**: holidays and festive days (Christmas, New Year's Eve…), parties, trips, busy days, the logbook (injury, illness, absences with an end date), what you told the coach lately and what's already in your intervals.icu calendar. No key session on a day that's taken: that day gets lighter, shorter or becomes a rest day and the key session moves. The review ends with what was taken into account and asks if something is missing. When the coach doesn't know your agenda for those weeks yet, it asks once ("any parties, trips, busy days?") before planning
- **One overview per week**: the plan comes as one message per block with a header per week and the purpose of each session (the full workouts go into your calendar), instead of going through 20+ sessions one by one. Tap a number to leave a session out, then write the rest to your calendar in one go. The settings for "session by session" apply to normal weeks as before
- **Move days yourself**: a session you moved to another day in intervals.icu is followed by the coach (before, it was seen as removed, and the new day was unknown). Sessions you delete are forgotten as before
- **During the block** the staff doesn't plan again at the weekend: on the last meeting day the head coach looks back at your week and at whether next week still fits (your plan stays unless you agree to a change). The mid-week check looks at this week only. Changing a block from the chat or with ✏️ works as for a week, with more room for the answer
- A request longer than two weeks is also accepted from the chat for up to five weeks (35 days), and the coach knows which days "the coming four weeks" are

## 1.4.13
- **Fix: "this morning's message again… what time do you start?" in the evening after the race**: the once-after-the-update race-day message also came when the add-on was updated in the evening and the start time wasn't known. It no longer comes after 15:00, nor when today's run is already in
- **Fix: today's race offered for removal**: after planning on race day, "these sessions from your previous plan are still in your calendar" listed the race you'd just run. A session of today that's already done isn't offered any more (removing it never happened anyway)
- **The coach no longer promises a new plan it doesn't send**: it only says an adjusted version is coming when it actually asks for one, and it doesn't hand your own request back as its proposal ("I propose: max 15 min on run days…") but adds what it brings as a coach
- **No questions about a planned session on a day that's over** in the reply after a check-in

## 1.4.12
- **Fix: the look back after a race asked again what you'd already told**: the reflection moment the morning after a race didn't see the chat, so it congratulated again, repeated the analysis and asked how it felt and why you skipped the gel, while you'd answered that the evening before. It now gets the conversation since the race day (your check-in, your answers and the staff meeting's review), builds on it and only asks what's still open
- **The staff meeting's review is remembered in the chat**: what the head coach wrote about the week (and the race) is now part of the conversation, so later messages don't tell it again as news
- **"Done: 3 sessions in your calendar" after discussing 4 was confusing**: the count included your fixed session (which isn't discussed) and didn't say what was left out. The end of the review now lists what's in your calendar by day, with the fixed session marked, and what wasn't scheduled. The coach remembers that list too

## 1.4.11
- **Race day gets a race-day message**: on the morning of a race the coach no longer offers "plan the coming week?" (and asks if there's a race to take into account), but sends the plan for the day around the start time: meals and snack with times, warm-up, pacing for your goal and afterwards
- **Asked once, only when needed**: the start time is taken from the race, the intervals.icu calendar or what you told the coach lately. Only when it's nowhere to be found the coach asks for it, and your answer brings the race-day plan. Races now keep a start time
- **The coming week is planned in the evening**: on race day the staff doesn't meet right after your race check-in, but at the meeting time, and with a late race no sooner than three hours after the start
- **Once after this update**: if this morning's message on race day was still "plan the coming week?", you get the race-day message instead

## 1.4.10
- **Fix: answers twice in the coach log**: when your answer to the coach's follow-up question repeated what you'd already said, it was added to the log a second time ("Felt good; Felt good"). Now only what's new is added
- **Once after this update**: check-ins of the last three months with a doubled answer are cleaned up, and their coach log in intervals.icu is written again
- **Fix: "how did it go?" after you already told**: while a follow-up question was open, the reminder a few hours later asked "how did it go?" again. There's no reminder for a follow-up question any more; when you don't answer, what you said still goes into the coach log. The reminder for an unanswered check-in now says "your training of today" instead of the (often cut-off) title, and the coach knows it sent it
- **A richer coach log**: next to your answers, the log in intervals.icu now holds the coach's view on the session (against the plan, pace per block, heart rate and why it drifted) and, after a key session, the comparison with an earlier one
- **The check-in starts like a person**: no title and stats line any more, but "I see you've done your easy run in Drimmelen!", then the coach's view with only the numbers that matter, and its questions
- **"Don't keep asking about X" is remembered**: the coach saves it as a lasting preference in your profile and doesn't bring it up after sessions; you say so yourself when something's wrong

## 1.4.9
- **The morning advice no longer forgets your other training**: the go/skip advice for an optional session now sees the day's planned sessions, names them and says how the optional one fits around them. The morning message lists them first ("Planned today")
- **Once after this update**: if the morning round already gave advice today, you get it again with all of today's sessions in view
- **Tip about notifications**: when no phone is chosen for notifications yet, the morning message says where to turn them on (at most once a week, three times in all)

## 1.4.8
- **Fix: tapping a notification showed "Unable to connect to Home Assistant"**: the notification pointed the app to `/hassio/ingress/<add-on>`, which Home Assistant no longer serves. It now opens the Coach panel in the sidebar

## 1.4.7
- **Fix: a plan with the whole week in the review, but nothing in your calendar**: some models (Mistral in particular) now and then gave the sessions in a form the app couldn't use (a date with a time, "30 min" as duration, "Running" as sport) or no sessions at all, next to a review that described the whole week. Those sessions were dropped without a word, and you got "your plan is in your calendar; nothing new to approve". Now such answers are repaired where it's clear, and when no session is usable the head coach is asked once more for just the sessions
- When a plan still comes back without any session, you're told so honestly (nothing went into your calendar, ask again) instead of "it's in your calendar"

## 1.4.6
- **Plan next week on Sunday, straight from the chat**: when your plan ended that day, a change like "put the race week in my calendar" only made a new version of that one day. You got "nothing new to approve", no buttons and nothing in intervals.icu, and the coach said to ask again on Monday. Now the staff plans the coming week right away, with what you agreed in the chat, and sends it with the approve buttons
- The same for a plan that already ended: a change request no longer gets "there's no current plan", but a plan for the coming week
- **Plan any week from the chat**: "plan next week", "the week after" or "plan 14 to 20 December" gives a separate plan for exactly those days (up to two weeks, up to eight weeks ahead), with approve buttons, also while this week's plan still runs. The coach no longer says it can't be done. `/plan` shows all coming plans
- **The meeting without a long session is on Sunday again**: as the documentation said, it starts on the last meeting day at the meeting time (default Sunday 19:00), not on Monday evening. Monday evening is only a safety net when there's still no plan
- **Sunday morning**: no plan for the coming week yet? The coach offers to plan it right away (📅 button), and you can first say what to take into account
- **Monday morning**: still no plan for this week, or one waiting for your approval? The coach gets in touch instead of staying silent
- No second staff meeting on Monday evening when the weekend already gave a plan for this week

## 1.4.5
- **The check-in after training is no longer the same text every time**: the coach now holds the session against what was planned that day (duration, pace, the purpose such as "keep it easy") and against what was said lately (a bad night, feeling off, a niggle, advice to take it easy), gives an honest view on it (fine, or not really the idea and what that means for the coming days) and asks questions that fit this session. Fuel questions only for long or hard sessions. When the AI can't be reached, the standard questions come as before
- The reply after your check-in builds on that first view instead of repeating it

## 1.4.4
- **Fix for Mistral: "list indices must be integers or slices, not str"**: Mistral now and then wraps its answer in a list (`[{...}]`) instead of giving the object itself. Every chat message then failed with that error, and the message wasn't remembered either. The answer is now unwrapped, and a chat answer with missing or oddly shaped fields no longer trips up the coach
- **No "you didn't do your session, all OK?" after you already said so**: the evening check for a missed session now reads the conversation of that day first. If you told the coach you had no time, it doesn't ask again

## 1.4.3
- **Life-changing events are never forgotten** ⭐: the death of someone close, the birth of a child, a broken bone, surgery, a serious diagnosis, a move. The coach marks them in the logbook and always keeps them in view, with what you said, also years after they're over. Before, a resolved item dropped out of the coach's view after 40 newer ones, and then only with its title. A cold or a busy week still drops out after a while (it stays in your logbook). Something that turns out to be serious later gets the ⭐ then
- **What you say in passing is remembered for four weeks**: sleep, stress, work, family, how your legs feel. The coach now sees all of it from the last four weeks (up to 40 notes; before: the last 12, which with daily contact could be less than two weeks), and it's kept for three months for the weekly diary
- Your logbook (`/log`) shows life-changing events with a ⭐ and always lists them
- **Honest cost estimates** in the documentation: per action (meeting, check-in, chat question) and per month, depending on how much you chat. The old €5–10 a month for Claude was too low for someone who talks with the coach every day

## 1.4.2
- **Cheaper with Claude, same answers**: the part of the prompt that stays the same for a while (your profile, logbook, diary, races, goals and the staff's notes) is now cached on its own, with the time of day after it. Before, the time stood at the top, so the cache was lost every hour, and the chat didn't share its cached part with the other tasks (check-ins, the morning check-in)
- **No full profile rewrite after every note**: what you tell the coach still goes into your profile straight away, but putting it under the right heading now happens in the morning round, once a day, instead of after every chat message with a note
- The log shows per call how many tokens were written to and read from the cache

## 1.4.1
- **The coach no longer asks what you just told**: the morning check-in, the check-in after training and a question the coach planned for later now all get the conversation of the last day or so, with day and time. Before, the morning check-in only saw your data and the plan, so it could ask "how do your legs feel?" half an hour after you said so
- **No morning check-in when you've already talked that day**: you've had your contact, so the "how are you doing?" isn't sent
- **No more "how did the training go?" after your check-in**: the coach no longer plans questions about how a session went (the check-in after every session already asks that), and a question planned earlier is checked against your check-in with the times next to it, more carefully than before
- **The coach remembers its morning advice** ("optional today: …"), so a reply to it is understood in the chat

## 1.4.0
- **Training diary** (`/diary` or `/dagboek`): every week the coach writes down what was planned and what was done, what went well and what less well, concretely (sessions, paces, what you said), and keeps it for years. Every coach reads it, so the staff builds on what works for you
- **The same kind of session again**: after a key session (intervals, tempo, long, a test) the coach compares it with one of the same kind from at least about three weeks ago, on the values (pace or power per block, heart rate at that pace, how even, RPE, feel, circumstances), not only on how it felt. The comparison goes into the diary
- **Reflection moments**: a debrief after a race, a look back after a goal, when several sessions were missed, when an injury or illness is over, and about every four weeks on the block. At most one every few days and none in the week before an A or B race. Your answer is kept with it; lasting lessons go into the logbook
- **Your profile stays current**: corrections replace the old line, and what is over (an illness that's resolved, a request that's done) goes. About once a week the coach reads the whole profile again and asks you when a line may be outdated. Every earlier version is kept, so nothing is lost
- **Races and goals in your intervals.icu calendar by themselves**: races on their date with their priority (also months ahead), goals with a date as a 🎯 note. No button needed; races you already added yourself are linked, not doubled. The coach no longer says it can't do this
- **The coach is honest about what it saves**: it only says it changed your profile (or logbook, or plan) when it actually did, and doesn't add details you didn't say
- Nothing is converted on the update: the diary is a new table, and all your data stays where it is

## 1.3.5
- **The coach sees your intervals**: until now the coaches only got the average over the whole session, so after 3x2 km they had to ask what pace the blocks were. Now they get the blocks from intervals.icu (warm-up, work, recovery, cool-down with pace or speed, heart rate and power) for the check-in after training and for the sessions of the last week. The check-in also gets the planned session, so the coach can say whether the blocks were on target, even or fading
- **Ask "how did my training go?"** and the coach looks at the data itself: for the sessions of the last week it has the blocks and the planned workout with its targets. After training, the check-in also gives its own verdict on the session
- Without interval data (or when intervals.icu can't give it) everything works as before, with the averages
- **The logbook only logs what's new**: a chat about something else no longer re-confirms an older item ("📓 In your logbook: … (updated)" for something you discussed earlier). Only what you say in your newest message counts, and an update must say something the item doesn't say yet

## 1.3.4
- **No more "how did it go?" after you've already told**: a question the head coach planned for later in the day is now checked against what you said since. When your check-in after the session already answered it, it isn't asked; when something is still open (e.g. how you feel a while later), the coach asks only that, building on what you told
- **The head coach knows your check-ins**: what you say after a session is now part of the conversation, so later chat replies don't ignore it
- A new session is checked in on first; a planned question waits until after that check-in

## 1.3.3
- **"The coach is typing…" during a staff meeting**: the panel now shows that the staff is still working while the meeting runs, instead of looking like nothing happens
- **Mistral: no more "empty answer"**: Mistral's large model thinks before it answers, and that thinking counts towards the answer's limit. Short tasks (checking your profile, tidying it) ran out of room and came back empty, over and over. Mistral now gets room to think, and an answer that was cut off is asked again with twice the room
- **The first plan can't get lost**: when the app restarted halfway the first meeting (an update, saved settings), the first assessment and plan never came. Now the first meeting starts again, unless you already have a plan: then it isn't held at all (that was the message that came after the update without anything following)

## 1.3.2
- **✏️ Adjust on the team proposal asks what you'd like different** and the head coach makes a new proposal from your answer, instead of sending you to ⚙️ Settings
- **The coach knows what day and time it is**: no more "sleep well" at ten in the morning, and "this week" and "next week" are the right days. The plan review now says "the sessions of the new plan" instead of "next week's"
- **Messages in quick succession are answered together**: what you send while the coach is still answering is answered in one go afterwards, instead of several replies crossing each other
- **Known events**: name a race like "the Enschede marathon" and the coach suggests when it usually is and asks which distance (full or half), and saves it once you've confirmed
- **Fixed sessions no longer appear twice or go missing**: after a change to the plan, a fixed session (like a weekly lunch run) that was already in your calendar was added again. Now it's part of every plan, linked to the session already in your calendar, so `/plan` shows it and it's never written twice or offered for removal. Doubles from earlier versions are cleaned up by themselves, and a fixed session you changed earlier (e.g. a pace added with `/fixed`) is updated in your calendar after the update (only sessions the coach put there)
- **Change a fixed session by just saying it**: "the Friday lunch run is 6:00–6:30/km" saves the new pace and updates that session in your calendar from today on, in place. `/fixed` does the same
- **A plan change never empties your plan**: when a new version would have no sessions of its own (e.g. after "I miss my Friday runs"), your plan stays as it is, and you're no longer asked to remove the sessions of your previous plan
- **Settings in the panel**: "Not saved yet" appears as soon as you change something, and you're warned when you leave without saving
- **Fewer "empty answer" errors**: when the AI provider (Mistral in particular) answers with nothing, a server error or a timeout, the coach tries once more before showing an error; an empty answer to a structured request is asked again as plain JSON

## 1.3.1
- **Mistral works again**: the recommended and most capable levels asked Mistral for `mistral-large`, a model ID Mistral doesn't accept. They now use `mistral-large-latest`

## 1.3.0
- **The intake by the head coach**: new users first talk only to the head coach, in a shorter intake (health with the PAR-Q, goal and sports, time, data, points of attention, how much guidance you want). The rest is asked later, one thing at a time
- **A proposal for your team**: after the intake the head coach proposes your fixed staff, with a reason per coach, and the guidance you chose (light, normal or close: morning questions, reminders). **✅ Start like this** saves it in your settings, **✏️ Adjust** lets you change it under ⚙️ Settings. `/team` gives a new proposal any time
- **Start before intervals.icu is connected**: with an AI key the head coach can already hold the intake. Commands that need your training data explain how to connect intervals.icu (in ⚙️ Settings, never in the chat). Once it's connected the head coach reads your history and the staff makes your first assessment and plan
- **Mid-week check by the head coach**: `/meeting` mid-week no longer asks the whole staff; the head coach looks at your week and only brings in a coach on call when there's a reason. Cheaper, same buttons, the plan stays
- **Follow-up questions**: when the head coach misses something it needs (how your calf feels after today's run), it may ask later that day or the next morning. Never at night, at most one open question
- **Photos and videos** in Telegram are recognised: a form & video analyst is coming; for now the coach asks you to describe it in words. Nothing is downloaded or kept
- If you were already coached, nothing changes: no new intake, your team stays, your data stays

## 1.2.0
- **Fixed staff and coaches on call**: the coaches on your team (now called the fixed staff) join every weekly meeting, as before. The others are on call: the head coach brings them in only when there's a reason, e.g. the recovery coach for a cramping calf or a new injury in your logbook, the mental coach for a dip, the nutrition coach when a race is less than three weeks away (as a guest in the weekly meeting). Their advice comes right after the head coach's reply ("Advice from the recovery coach: …") and the whole staff sees it. At most one consult per coach per day, so costs stay low. Turn it off under ⚙️ Settings → On call
- **Settings**: the fixed staff is a list with ✕ to remove a coach and **+ Add**; below it the coaches on call
- **The head coach doesn't depend on a sport**: guards your goals, the season plan and the training phase, and does what the triathlon coach did (balance between sports, bricks, race-specific work) when your goal combines sports. The triathlon coach is no longer a separate coach; if you had it, the rest of your team stays exactly as it was. Old meeting minutes still show it
- Sports are modules (swim, bike, run, strength), so new sports can be added later without changing the rest
- **Security rating 8** (was 7): the app has its own AppArmor profile. For now it only logs what it would block, so nothing can break; it will be enforced in a later version
- Nothing changes in your data or settings: conversation, profile, goals, logbook and plans stay where they are

## 1.1.1
- The Info and Documentation tabs are in English, with a step-by-step installation and screenshots of the app. Dutch versions are on GitHub (README.nl.md, DOCS.nl.md)
- Settings → Notifications no longer shows a stray "null" under the list of phones

## 1.1.0
- **Several users**: everyone in the household with a Home Assistant account can get their own coach, e.g. your partner. Each has their own conversation, data and settings and only sees their own. Choose who on the Configuration tab: **Users → You (the owner)** and **Other users**. Your existing conversation, profile, goals, logbook and plans stay yours and stay where they were; others get their own folder in `/data/athletes/`
- **Settings in the panel**: ⚙️ Settings in the Coach panel, for everyone: intervals.icu (with a connection test), team, meeting and wellbeing days, times, training targets, notifications, Telegram. The owner's settings are the same as on the Configuration tab and are saved there. The AI is shared by default (**Share the AI key**); others can enter their own key instead
- **Telegram is optional**: talk to the coach only in Home Assistant if you like. The coach keeps its own schedule (check-ins, meetings, morning messages) without Telegram; a Telegram outage no longer stops anything
- **Notifications in the Home Assistant app**: pick your phone under ⚙️ Settings → Notifications. You get one when the coach writes while you're not in the chat; tapping it opens the chat
- The Coach panel is now in the sidebar for users who aren't administrators too; who gets a coach is decided by the list of users
- Fixed: "typing…" in Telegram didn't show

## 1.0.2
- `/restore` put back several versions of the same session when the week had been planned more than once (it matched old sessions by name). Now only the newest version of each session comes back, once
- Sessions you remove by hand in intervals.icu are forgotten by the coach: no "you didn't do …" question, no moving or offering them again

## 1.0.1
- **Mid-week `/meeting` is a check**: while your plan still has a few days to go, the team looks at how your week is going instead of making a new plan. The plan stays; at most you get one proposed change with ✅ Change it / 👍 Keep it as it is. The weekly meeting at the weekend still makes the new plan (a check no longer counts as this week's meeting). `/meeting new` makes a new plan anyway
- **The coach no longer removes sessions on its own.** A mid-week `/meeting` (or a plan change) used to wipe every session of the previous plan from the rest of the week as soon as the first new session or a fixed session was written, before you'd approved anything else. Now an approved session only replaces the earlier version of that same session (same day, same sport); fixed sessions replace nothing. Sessions from the previous plan that are left over stay, and the coach asks whether you want them removed
- **Put sessions back**: `/restore` (or `/herstel`), or just tell the coach "put my sessions back", also while going through a new plan. It stops the plan being discussed, puts back what the coach removed (from today on) and takes the replacing sessions off again. Sessions removed by older versions are found back from the plan's snapshot of your calendar

## 1.0.0
- **Logbook, kept for years**: injuries, illness, wellbeing, absences (holiday, busy weeks), and lessons about fuelling and training. Filled from your conversations, morning check-ins and the check-ins after training; started once from what the coach already knew (your check-ins of the last year, shared notes and profile). Active items stay in view of every coach until resolved; the coach asks how it's going after a few days, and plans around them. `/log` (or 📓 Logbook) shows it, with a ✅ Resolved button per active item; `/log <text>` adds something
- **Long session follows you**: by default 80% of your usual longest session per week (last 8 weeks) instead of a fixed 90 minutes; a fixed number still works. The old default 90 becomes automatic
- 1.0 completes the roadmap: grouped settings, info page, sidebar chat, AI providers, SMART goals, fuller intake, logbook

## 0.13.0
- SMART goals: goals that aren't races are checked (specific, measurable, acceptable, realistic, time-bound). A vague goal gets a SMART proposal with buttons: take it, adjust it or keep your own. The coaches see each goal's measure, start and target value, dates and whether it's realistic
- Fuller intake: health & medical first (the 7 standard PAR-Q questions, medical conditions, medication such as beta blockers, injuries), goals and motivation (why, what worked before), likes and dislikes, work, sleep and stress, allergies and diet, minutes per session, location and equipment, how you want contact
- Safety: with a PAR-Q "yes", a heart condition or such medication and no doctor's clearance, the staff keeps the intensity low and advises seeing a doctor; with beta blockers no heart-rate targets
- Ask the coach "what do you still miss about me?" (e.g. after this update): it checks your profile first and asks about up to three things, health first, with the 7 PAR-Q questions when they're missing. What you answer is saved in full and put under the right heading of your profile
- Missing information is asked later, one thing at a time (health first), in a morning check-in or when it fits in a conversation. Existing profiles are checked too
- The profile gets clearer headings (Health & medical, Goals & motivation, Preferences, Lifestyle & recovery, Location & equipment, …) the next time it's updated

## 0.12.0
- **More AI providers**: Anthropic (Claude), OpenAI (GPT), Google (Gemini) and Mistral. Pick a provider and a level (recommended, most capable, cheaper, cheapest); the add-on picks the model. Your current Claude model is carried over as the matching level
- **Goals beyond races**: losing weight, getting fitter, a faster 5 km, a habit… with a start measurement from intervals.icu, a start test for fitness goals, and progress (start → now) under `/goals`. Measurements you mention in chat are saved with the goal. All coaches see your goals
- Clearer buttons in the sidebar chat, each with a short explanation; 🎯 Goals replaces Races
- Telegram shows a command menu with an explanation for every command

## 0.11.0
- **Coach in the Home Assistant sidebar**: the same conversation as in Telegram. Type, answer check-ins and tap the plan buttons from Home Assistant (also in the app on your phone)
- Info tab: icon, logo and an overview of what the coach does, with illustrations
- Messages that couldn't reach Telegram still appear in the sidebar conversation

## 0.10.0
- Configuration tab regrouped: intervals.icu, AI, Telegram, Coach, Planning and Training targets, with readable names and an explanation under every field (English and Dutch)
- Your settings from 0.9 are carried over automatically on the first start (a copy of the old settings is kept as `options_before_0.10.json`)
- Language, timezone, model and plan review are dropdowns; timezone `auto` follows Home Assistant
- Training targets per sport: swim, bike and run each on pace/power or heart rate, as a zone or a range
- New defaults: check for activities every 25 minutes, morning time and morning check-in at 08:00 (only changed for you if you never changed them)
- Renamed: fallback meeting time → meeting time without a long session, run target → training targets

## 0.9.0
- One reminder for unanswered check-ins (training, morning, missed session) after reminder_hours, never at night
- Evening missed-session check (missed_check_time): "I see your session from today isn't done. Everything OK?"

## 0.8.0
- Choose your team (option team), incl. new strength & mobility coach and mental coach; the data analyst is now the sports scientist
- Morning wellbeing check-ins (wellbeing_days, wellbeing_time); what you share becomes a team note all coaches see
- The plan is discussed one session at a time (plan_review: one_by_one); approved sessions go into the calendar right away
- More natural chat style

## 0.7.0
- Races: saved from the intake or /races, added to the intervals.icu calendar as RACE_A/B/C after approval
- /races reads races from an existing profile, links races already in the calendar, removes bot-created race events
- Coaches see upcoming races with days to go

## 0.6.0
- Dutch texts for buttons, calendar notes, check-ins and dates when language is Nederlands; coaches write section headers in your language
- New option heart_rate_guidance: turn off heart-rate targets, caps and advice
- Profile preferences override the coaches' defaults
- Pace zones from intervals.icu converted to min/km; every run of the last 3 weeks in the data
- Pace logic: easy/long runs follow your recent comfortable pace, consistent ranges per run type

## 0.5.0
- Run workouts use absolute pace ranges (e.g. `- 2km 4:45-5:00/km Pace`); new option run_target (pace | heart_rate)
- Threshold pace from intervals.icu is converted from m/s to min/km for the coaches
- Plans can be changed after they are written: the new version replaces the old workouts in the calendar on approval
- Asking for a change in normal chat now actually creates a new version of the plan
- /change command, and a hint for unknown commands
- Lasting preferences from chat are saved to the profile

## 0.4.0
- Fixed sessions (/fixed): set once, added to every plan exactly as set (e.g. Friday 35 min social run at 6:15/km)
- The intake picks up fixed sessions

## 0.3.0
- Weekly template with fixed, flexible (group of days) and optional sessions
- Morning job: unfinished flexible sessions move to the next day of their window
- Morning go/skip advice for optional sessions from the recovery coach
- New option: morning_time

## 0.2.0
- Intake conversation on first start, baseline assessment of the last 2 months and 12-month history
- Coaches keep what already works

## 0.1.0
- Check-ins after each training, weekend staff meeting, plan approval, chat
