require("node:fs").mkdirSync("private", { recursive: true });
const { chromium } = require("playwright");
const assert = require("node:assert/strict");
(async () => {
  const browser = await chromium.launch({ channel: "chrome", headless: true });
  try {
    const failures = [];
    for (const width of [1440, 1280, 820, 390, 320]) {
      const mobile = width <= 400;
      const ctx = await browser.newContext({
        viewport: { width, height: mobile ? 844 : 940 },
        hasTouch: mobile,
        isMobile: mobile,
      });
      const page = await ctx.newPage();
      page.setDefaultTimeout(5000);
      page.setDefaultNavigationTimeout(30000);
      page.on("pageerror", (e) => failures.push(e.message));
      page.on("console", (m) => {
        if (m.type() === "error") failures.push(m.text());
      });
      page.on("response", (r) => {
        if (r.status() >= 400) failures.push(r.url());
      });
      const base = process.argv[2] || "http://127.0.0.1:8764/";
      await page.goto(base);
      await page.waitForSelector(".cell");
      assert.equal(await page.locator(".clue").count(), 8);
      assert.equal(await page.locator(".cell,.block").count(), 81);
      await page.screenshot({
        path: "private/board" + width + ".png",
        fullPage: true,
      });
      async function fits() {
        assert.equal(
          await page.evaluate(
            () => document.documentElement.scrollWidth <= innerWidth,
          ),
          true,
        );
      }
      await fits();
      const input = page.locator(".board input");
      if (mobile) {
        await page.locator(".cell").first().tap();
        await input.fill("Z");
      } else {
        await page.locator(".cell").first().click();
        await page.keyboard.press("Z");
      }
      assert.equal(await page.locator(".cell strong").first().innerText(), "Z");
      await page.keyboard.press("Backspace");
      assert.equal(await page.locator(".cell strong").first().innerText(), "");
      await page.keyboard.press("ArrowDown");
      await page.locator(".clue").first().click();
      await page.locator("#check").click();
      await page.waitForSelector("#status:text('blank')");
      await page.locator("#reveal").click();
      await page.locator("#proceed").click();
      await page.waitForSelector("#sources a");
      assert.equal(await page.locator("#sources a").count(), 8);
      await page.locator("#reset").click();
      await page.locator("#proceed").click();
      assert.equal(await page.locator("#sources a").count(), 0);
      await page.selectOption("select", { index: 2 });
      await page.waitForSelector("#c1A");
      for (const name of ["players", "learning", "method", "play"]) {
        await page.locator('nav a[href="#' + name + '"]').click();
        await page.waitForSelector(
          {
            players: "details",
            learning: "table",
            method: "article",
            play: ".cell",
          }[name],
        );
        if (name === "players" || name === "learning") {
          await page.locator("summary").first().click();
          await page.waitForSelector("details[open]");
        }
        await fits();
        if (width === 390 || width === 1280)
          await page.screenshot({
            path: "private/" + name + width + ".png",
            fullPage: true,
          });
      }
      await page.reload();
      await page.waitForSelector(".board");
      if (width === 1280) {
        const urls = [];
        page.on("request", (r) => urls.push(r.url()));
        await page.route(
          "**/data/index.json",
          (route) =>
            route.fulfill({
              status: 200,
              contentType: "application/json",
              body: "{}",
            }),
          { times: 1 },
        );
        await page.reload();
        await page.getByRole("alert").waitFor();
        await page.getByText("Try again").click();
        await page.waitForSelector(".board");
        assert.ok(!urls.some((u) => u.includes("/answers/")));
        const data = await (
          await page.request.get(base + "data/index.json")
        ).json();
        for (const entry of data.puzzles) {
          const board = await (
            await page.request.get(base + "data/" + entry.id + ".json")
          ).json();
          assert.equal(board.entries.length, 8);
          assert.equal(board.mask.length, 9);
          assert.ok(!JSON.stringify(board).includes('"answer"'));
          await page.selectOption("select", entry.id);
          await page.waitForFunction(
            (c) => document.querySelector(".clue")?.innerText.includes(c),
            board.entries.find((w) => w.direction === "across").clue,
            { timeout: 8000 },
          );
        }
        for (const file of [
          "health.json",
          "source-audit.json",
          "training-check.txt",
          "learning.json",
          "evaluation.json",
          data.kind === "final" ? "final-check.txt" : "demo-check.txt",
        ]) {
          assert.equal(
            (await page.request.get(base + "data/" + file)).status(),
            200,
          );
        }
        if (data.kind === "final")
          assert.equal(
            (await page.request.get(base + "submission.zip")).status(),
            200,
          );
      }
      console.log("Passed", width);
      await ctx.close();
    }
    assert.deepEqual(failures, []);
  } finally {
    await browser.close();
  }
})();
