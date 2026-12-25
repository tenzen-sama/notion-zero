// Runs Daniel's 10 lookups, then the extra checks, in a real browser.
// Expected values come from call_list.csv, not from the page.
// Usage: npm install playwright && npx playwright install chromium && node test_lookups.js
const { chromium } = require("playwright");
const fs = require("fs"), os = require("os"), path = require("path");
const { pathToFileURL } = require("url");

const PAGE = path.join(__dirname, "call-list-dashboard.html");
const lines = fs.readFileSync(path.join(__dirname, "call_list.csv"), "utf8").trim().split(/\r?\n/);
const names = lines[0].split(",");
const rows = lines.slice(1).map(line => {
  const cells = [...line.matchAll(/(?:^|,)(?:"((?:[^"]|"")*)"|([^,]*))/g)].map(m => m[1] !== undefined ? m[1].replace(/""/g, '"') : m[2]);
  return Object.fromEntries(names.map((n, i) => [n, cells[i]]));
});
const byId = Object.fromEntries(rows.map(r => [r.account_id, r]));

let failed = 0;
function same(actual, expected, what) {
  if (JSON.stringify(actual) !== JSON.stringify(expected)) throw new Error(`${what}: got ${JSON.stringify(actual)}, wanted ${JSON.stringify(expected)}`);
}
async function check(name, run) {
  try { console.log(`PASS  ${name}: ${await run()}`); }
  catch (e) { failed++; console.log(`FAIL  ${name}: ${e.message}`); }
}

(async () => {
  const browser = await chromium.launch(process.env.CHROME ? { executablePath: process.env.CHROME } : {});
  const page = await browser.newPage({ viewport: { width: 1280, height: 650 } });
  const errors = [];
  page.on("pageerror", e => errors.push(e.message));
  await page.goto(pathToFileURL(PAGE).href);

  const text = async s => (await page.locator(`#output ${s}`).allTextContents()).join("|");
  const type = async id => { await page.fill("#account-id", id); await page.press("#account-id", "Enter"); };
  async function shows(a) {
    const paid = a.already_pays === "yes", stop = a.call_priority_band === "Do not call";
    same({ banner: await text(".banner"), name: await text("h2"), ids: await text(".ids"), band: await text(".band"),
           reason: await text(".reason"), rank: await text(".rank"), score: await text(".score") },
         { banner: paid ? "Already a customer" : stop ? "Do not call" : "", name: a.workspace_name,
           ids: `${a.account_id} · ${a.company_domain}`, band: a.call_priority_band, reason: a.call_reason,
           rank: `Rank ${Number(a.call_rank).toLocaleString("en-US")} of 1,200`, score: `Score: ${a.score} out of 100` }, a.account_id);
    return `${a.account_id}, rank ${a.call_rank}, score ${a.score}, ${a.call_priority_band}`;
  }
  const typedShows = (typed, id) => async () => { await type(typed); return shows(byId[id]); };

  await check("1 ACC-10001", typedShows("ACC-10001", "ACC-10001"));
  await check("2 ACC-10587", typedShows("ACC-10587", "ACC-10587"));
  await check("3 ACC-11200", typedShows("ACC-11200", "ACC-11200"));
  await check("4 leading space", typedShows(" ACC-10342", "ACC-10342"));
  await check("5 lower case", typedShows("acc-10918", "ACC-10918"));
  await check("6 not in the list", async () => {
    await type("ACC-11347");
    same(await text("*"), "This account isn't in the Q3 call list, so it has no score.", "message");
    return "plain message, no score";
  });
  await check("7 pick from the list", async () => {
    const a = byId["ACC-10342"];
    await page.fill("#picker", a.workspace_name.toLowerCase());
    same(await page.locator("#options li").count(), rows.filter(r => r.workspace_name === a.workspace_name).length, "choices");
    await page.locator("#options li", { hasText: a.account_id }).click();
    const result = await shows(a), picked = await page.innerHTML("#output");
    await type(a.account_id);
    same(await page.innerHTML("#output") === picked, true, "picked and typed results match");
    return result;
  });
  await check("8 top school account", async () => {
    const a = rows.filter(r => ["university", "k12_school"].includes(r.domain_type)).sort((x, y) => x.call_rank - y.call_rank)[0];
    await page.click("#show-school");
    same(a.call_rank > 100, true, "outside the top 100");
    same(a.call_reason.includes("student sign-ups"), true, "mentions student sign-ups");
    return shows(a);
  });
  await check("9 Call now list", async () => {
    const wanted = rows.filter(r => r.call_priority_band === "Call now").sort((x, y) => x.call_rank - y.call_rank);
    same(wanted.every(r => r.score >= 80 && r.already_pays === "no"), true, "scores 80+, none paying");
    await page.click("#show-call-now");
    const shown = await page.locator(".list button").evaluateAll(b => b.map(x => [...x.children].map(c => c.textContent)));
    same(shown, wanted.map(r => [`Rank ${r.call_rank}`, `${r.workspace_name}${r.account_id} · ${r.company_domain}`, `${r.score} out of 100`, r.call_reason]), "rows");
    await page.locator(".list button").nth(1).click();
    await shows(wanted[1]);
    await page.click(".back");
    same(await page.locator(".list button").count(), wanted.length, "back to the list");
    return `${wanted.length} accounts in rank order`;
  });
  await check("10 paying accounts", async () => {
    const paying = rows.filter(r => r.already_pays === "yes");
    same(paying.length, 60, "paying accounts");
    for (const a of paying) { await type(a.account_id); await shows(a); }
    return "all 60 show the Already a customer banner";
  });

  // Reads the list on screen and compares it with the matching rows of the CSV, in rank order.
  async function listShows(wanted) {
    const shown = await page.locator(".list button").evaluateAll(b => b.map(x =>
      [x.querySelector(".n").textContent, x.querySelector(".who span").textContent, x.querySelector(".score").textContent, x.querySelector(".why").textContent]));
    same(shown, [...wanted].sort((x, y) => x.call_rank - y.call_rank).map(r =>
      [`Rank ${Number(r.call_rank).toLocaleString("en-US")}`, `${r.account_id} · ${r.company_domain}`, `${r.score} out of 100`, r.call_reason]), "list");
  }
  await check("Call this week list", async () => {
    const wanted = rows.filter(r => r.call_priority_band === "Call this week");
    same(wanted.every(r => r.score >= 50 && r.already_pays === "no"), true, "scores 50+, none paying");
    await page.click("#show-call-this-week");
    await listShows(wanted);
    return `${wanted.length} accounts in rank order, no Do not call`;
  });
  await check("Each rep's own lists", async () => {
    const reps = [...new Set(rows.map(r => r.rep_owner))].sort(), counts = [];
    same(await page.locator("#rep option").allTextContents(), ["All reps", ...reps], "rep names");
    for (const rep of reps) {
      const own = rows.filter(r => r.rep_owner === rep);
      await page.click("#show-all");
      await page.selectOption("#rep", rep);
      await listShows(own);
      await page.click("#show-call-now");
      await listShows(own.filter(r => r.call_priority_band === "Call now"));
      await page.click("#show-call-this-week");
      await listShows(own.filter(r => r.call_priority_band === "Call this week"));
      counts.push(`${rep} ${own.length} (${own.filter(r => r.call_priority_band === "Call now").length} Call now, ${own.filter(r => r.call_priority_band === "Call this week").length} Call this week)`);
    }
    await type("ACC-10001");
    await shows(byId["ACC-10001"]); // typing an ID finds any account, whoever the list is set to
    await page.selectOption("#rep", "");
    await page.click("#show-all");
    await listShows(rows);
    return counts.join(", ");
  });

  await check("All accounts, no blanks", async () => {
    same(rows.length, 1200, "accounts");
    for (const a of rows) {
      same(names.every(n => a[n].trim()), true, `${a.account_id} has no blanks`);
      await page.evaluate(id => lookUp(id), a.account_id);
      await shows(a);
    }
    return "1,200 results match the call list";
  });
  await check("Empty search", async () => {
    await type("  ");
    same(await text("*"), "Enter an account ID, such as ACC-10001.", "message");
    return "asks for an ID";
  });
  await check("Picker by keyboard", async () => {
    await page.fill("#picker", "ACC-10663");
    await page.press("#picker", "ArrowDown");
    await page.press("#picker", "Enter");
    return shows(byId["ACC-10663"]);
  });
  await check("Call list missing", async () => {
    const dir = fs.mkdtempSync(path.join(os.tmpdir(), "dash-")), file = path.join(dir, "broken.html");
    fs.writeFileSync(file, fs.readFileSync(PAGE, "utf8").replace(/(id="call-list">)[\s\S]*?(<\/script>)/, "$1$2"));
    const broken = await browser.newPage();
    await broken.goto(pathToFileURL(file).href);
    same((await broken.textContent("#output")).startsWith("The call list couldn't be loaded"), true, "message");
    await broken.close();
    fs.rmSync(dir, { recursive: true });
    return "plain message";
  });
  await check("No page errors", async () => { same(errors, [], "errors"); return "none"; });

  if (process.env.SHOTS) {
    const shot = n => page.screenshot({ path: path.join(process.env.SHOTS, `${n}.png`) });
    await type("ACC-10059"); await shot("paying");
    await page.selectOption("#rep", "Ethan Brooks"); await page.click("#show-all"); await shot("rep"); await page.click("#show-call-this-week"); await shot("callnow");
    await page.fill("#picker", "design"); await shot("picker");
    await page.setViewportSize({ width: 390, height: 760 }); await page.press("#picker", "Escape"); await shot("mobile-list");
    await type("ACC-10809"); await shot("mobile");
  }
  await browser.close();
  process.exit(failed ? 1 : 0);
})();
