// Screenshots of the real Coach panel (run demo_server.py for en on 8101 and nl on 8102 first).
//   node tools/screenshots/shoot.js
// Writes endurance_coach/images/<lang>/*.png
const path = require("path");
const { chromium } = require("playwright");

const OUT = path.join(__dirname, "..", "..", "endurance_coach", "images");
const PORTS = { en: 8101, nl: 8102 };
const USERS = {
  job: { id: "aaaa1111", name: "job", display: "Job" },
  anne: { id: "bbbb2222", name: "anne", display: "Anne" },
  plan: { id: "plan", name: "plan", display: "Sam" },
  kid: { id: "cccc3333", name: "kid", display: "Max" },
};

async function page(browser, lang, user, size) {
  const u = USERS[user];
  const ctx = await browser.newContext({
    viewport: size, deviceScaleFactor: 2, locale: lang === "nl" ? "nl-NL" : "en-GB", colorScheme: "light",
    extraHTTPHeaders: { "X-Remote-User-Id": u.id, "X-Remote-User-Name": u.name, "X-Remote-User-Display-Name": u.display },
  });
  const p = await ctx.newPage();
  p.on("pageerror", (e) => console.log(lang, user, "ERROR", e.message));
  await p.goto(`http://127.0.0.1:${PORTS[lang]}/`);
  await p.waitForTimeout(1200);
  return p;
}

async function shot(p, lang, name) {
  await p.screenshot({ path: path.join(OUT, lang, `${name}.png`) });
  console.log(lang, name);
}

async function scrollTo(p, legendText) {
  await p.evaluate((t) => {
    const l = [...document.querySelectorAll("legend")].find((x) => x.textContent.startsWith(t));
    document.getElementById("settings").scrollTop = l.closest("fieldset").offsetTop - 90;
  }, legendText);
  await p.waitForTimeout(300);
}

(async () => {
  const browser = await chromium.launch();
  const phone = { width: 400, height: 820 };
  for (const lang of ["en", "nl"]) {
    const nl = lang === "nl";
    // The conversation: a morning question and a check-in after training.
    let p = await page(browser, lang, "job", { width: 400, height: 1010 });
    await shot(p, lang, "chat");
    // The same on a computer.
    p = await page(browser, lang, "job", { width: 1100, height: 680 });
    await shot(p, lang, "chat-desktop");
    // Going through next week's plan, session by session.
    p = await page(browser, lang, "plan", phone);
    await shot(p, lang, "plan");
    // A new user: the head coach's intake and the proposal for the team.
    p = await page(browser, lang, "anne", { width: 400, height: 1010 });
    await shot(p, lang, "intake");
    // The same new user's settings: connect intervals.icu.
    p = await page(browser, lang, "anne", phone);
    await p.click("#toggle");
    await p.waitForTimeout(800);
    await shot(p, lang, "setup");
    await scrollTo(p, nl ? "Vaste staf" : "Fixed staff");
    await p.selectOption("#notify", "mobile_app_pixel_8");
    await shot(p, lang, "team-notifications");
    // The owner's settings: Telegram (optional).
    p = await page(browser, lang, "job", phone);
    await p.click("#toggle");
    await p.waitForTimeout(800);
    await scrollTo(p, "Telegram");
    await shot(p, lang, "telegram");
    // Someone without a coach.
    p = await page(browser, lang, "kid", { width: 400, height: 520 });
    await shot(p, lang, "no-access");
  }
  // The example week (an illustration, not a screenshot).
  for (const lang of ["en", "nl"]) {
    const ctx = await browser.newContext({ viewport: { width: 1200, height: 600 }, deviceScaleFactor: 2 });
    const p = await ctx.newPage();
    await p.goto("file://" + path.join(__dirname, "week.html") + "?lang=" + lang);
    await p.waitForTimeout(300);
    await (await p.$("#page")).screenshot({ path: path.join(OUT, lang, "week.png") });
    console.log(lang, "week");
  }
  await browser.close();
})();
