import { chromium } from "playwright";

const BASE_URL = process.env.BASE_URL || "http://127.0.0.1:4173/";
const results = [];

function record(name, ok, detail) {
  results.push({ name, ok, detail });
  console.log(`${ok ? "PASS" : "FAIL"} ${name}${detail ? `: ${detail}` : ""}`);
}

function launchOptions() {
  if (process.env.PLAYWRIGHT_CHANNEL) {
    return { channel: process.env.PLAYWRIGHT_CHANNEL, headless: true };
  }
  if (process.platform === "win32") {
    return { channel: "msedge", headless: true };
  }
  return { headless: true };
}

async function waitForSummary(page, predicate, timeout = 15000) {
  await page.waitForFunction(
    (source) => {
      const node = document.querySelector('[data-testid="summary"]');
      if (!node) return false;
      // eslint-disable-next-line no-new-func
      return new Function("text", `return (${source})(text)`)(node.textContent || "");
    },
    predicate.toString(),
    { timeout },
  );
}

const browser = await chromium.launch(launchOptions());
const context = await browser.newContext({ viewport: { width: 1440, height: 900 } });
const page = await context.newPage();
const pageErrors = [];
page.on("pageerror", (error) => pageErrors.push(String(error)));

try {
  const started = Date.now();
  await page.goto(BASE_URL, { waitUntil: "domcontentloaded", timeout: 30000 });
  await page.waitForSelector("[data-task-row]", { timeout: 30000 });
  const firstRowMs = Date.now() - started;
  await page.waitForTimeout(300);

  record("first_row_visible_under_1500ms", firstRowMs <= 1500, `${firstRowMs}ms`);

  const rowsAfterLoad = await page.locator("[data-task-row]").count();
  record("dom_rows_at_most_200", rowsAfterLoad <= 200, `${rowsAfterLoad} rendered row nodes`);

  const summary = await page.locator('[data-testid="summary"]').innerText();
  record("summary_reports_5000_tasks", summary.includes("5000 tasks"), summary);

  const firstId = await page.locator("[data-task-row]").first().getAttribute("data-task-id");
  record("first_row_is_task_5000", firstId === "5000", `first id=${firstId}`);

  if ((await page.locator('[data-testid="page-info"]').count()) === 0) {
    record("pagination_control_present", false, "page-info control is missing");
    throw new Error("pagination controls are missing; filter and last-page checks skipped");
  }
  const pageInfo = await page.locator('[data-testid="page-info"]').innerText();
  record("pagination_control_present", /Page\s+1\s+of\s+\d+/.test(pageInfo), pageInfo);

  // Filter interaction: one matching task.
  await page.fill('input[name="q"]', "batch 0042");
  await page.click('button[type="submit"]');
  await waitForSummary(page, (text) => text.startsWith("1 tasks"));
  await page.waitForSelector('[data-task-id="42"]', { timeout: 15000 });
  const filteredRows = await page.locator("[data-task-row]").count();
  record("search_filter_returns_task_42", filteredRows >= 1 && filteredRows <= 200, `${filteredRows} row nodes`);

  await page.click('button:has-text("Clear")');
  await waitForSummary(page, (text) => text.startsWith("5000 tasks"));

  // Navigate to the last page and verify the 5000th row is reachable.
  await page.click('[data-testid="page-last"]');
  await page.waitForFunction(
    () => {
      const node = document.querySelector('[data-testid="page-info"]');
      return !!node && !/^Page\s+1\s+of\s+/.test(node.textContent || "");
    },
    undefined,
    { timeout: 15000 },
  );
  const wrap = page.locator('[data-testid="table-wrap"]');
  await wrap.evaluate((element) => {
    element.scrollTop = element.scrollHeight;
  });
  await page.waitForSelector('[data-task-id="1"]', { timeout: 15000 });
  const lastRows = await page.locator("[data-task-row]").count();
  const lastPageInfo = await page.locator('[data-testid="page-info"]').innerText();
  record("last_page_reaches_task_1", lastRows >= 1 && lastRows <= 200, `${lastPageInfo}; ${lastRows} row nodes`);
  record("no_page_errors", pageErrors.length === 0, pageErrors.join(" | ") || "none");
} catch (error) {
  record("ui_test_completed", false, error instanceof Error ? error.message : String(error));
} finally {
  await browser.close();
}

const failed = results.filter((item) => !item.ok);
console.log(`\nUI_CHECK_SUMMARY passed=${results.length - failed.length} failed=${failed.length}`);
process.exit(failed.length ? 1 : 0);
