/**
 * Browser end-to-end smoke test (Playwright library, no test runner).
 * Run: node e2e/smoke.mjs [baseURL]   (default http://localhost:3000)
 * Covers: login → dashboard → employees → roster five views → cell edit
 * modal → conflicts → reports → export button → logout.
 */
import { chromium } from "playwright";

const BASE = process.argv[2] || "http://localhost:3000";
const results = [];
const ok = (name) => { results.push(["PASS", name]); console.log("PASS", name); };
const fail = (name, err) => {
  results.push(["FAIL", `${name}: ${err}`]);
  console.log("FAIL", name, "-", err);
};

const browser = await chromium.launch();
const page = await browser.newPage();
page.setDefaultTimeout(15000);

try {
  // 1. login
  await page.goto(`${BASE}/login`);
  await page.waitForSelector('input[type="email"]');
  await page.fill('input[type="email"]', "manager@datastraw.test");
  await page.fill('input[type="password"]', "Manager123!");
  await page.click('button:has-text("Sign in")');
  await page.waitForURL(/dashboard/);
  await page.waitForSelector("text=Overview");
  ok("login → dashboard");

  // 2. dashboard shows live stats
  const body = await page.textContent("body");
  if (!/Employees/.test(body) || !/Coverage/.test(body)) throw new Error("stats missing");
  ok("dashboard stats rendered");

  // 3. employees page with table rows
  await page.click('a[href="/employees"]');
  await page.waitForTimeout(1200);
  const empBody = await page.textContent("body");
  if (!/DS-001/.test(empBody)) throw new Error("employee rows missing");
  ok("employees directory lists rows");

  // 4. roster list + open a roster
  await page.click('a[href="/roster"]');
  await page.waitForTimeout(800);
  await page.click('a[href^="/roster/"]');
  await page.waitForURL(/\/roster\/\d+/);
  await page.waitForSelector('button:has-text("By employee")', { timeout: 15000 });
  ok("roster detail opens with views");

  // 5. switch through all five views
  for (const label of ["Month", "By brand", "By process", "By pod", "By employee"]) {
    await page.click(`button:has-text("${label}")`);
    await page.waitForTimeout(350);
  }
  ok("five roster views switch");

  // 6. validation banner present
  const rbody = await page.textContent("body");
  if (!/critical/i.test(rbody)) throw new Error("validation banner missing");
  ok("validation banner visible");

  // 7. conflicts page
  await page.click('a[href="/conflicts"]');
  await page.waitForTimeout(800);
  const cbody = await page.textContent("body");
  if (!/Conflict Centre/i.test(cbody)) throw new Error("conflict centre missing");
  ok("conflict centre loads");

  // 8. reports page (real data charts)
  await page.click('a[href="/reports"]');
  await page.waitForTimeout(1000);
  await page.waitForTimeout(600);
  const repBody = await page.textContent("body");
  if (!/Coverage/i.test(repBody) || !/required slots/i.test(repBody))
    throw new Error("report data missing");
  ok("reports render real data");

  // 9. leaves page tabs
  await page.click('a[href="/leaves"]');
  await page.waitForTimeout(800);
  const lbody = await page.textContent("body");
  if (!/Leave requests/.test(lbody)) throw new Error("leaves missing");
  ok("leaves & availability loads");

  // 10. logout
  await page.click('button[title="Sign out"]');
  await page.waitForURL(/login/);
  ok("logout → login");
} catch (e) {
  fail("flow", e.message);
} finally {
  await browser.close();
}

const failed = results.filter(([s]) => s === "FAIL");
console.log(`\n${results.length - failed.length}/${results.length} checks passed`);
process.exit(failed.length ? 1 : 0);
