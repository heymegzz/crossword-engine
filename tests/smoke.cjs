require("node:fs").mkdirSync("private", { recursive: true });
const { chromium } = require("playwright");
const assert = require("node:assert/strict");
(async () => {
  const browser = await chromium.launch({ channel: "chrome", headless: true });
  try {
    const failures = [];
    for (const width of [1280, 390, 320, 375, 430, 768, 820, 1024, 1440, 844]) {
      const mobile = width <= 430 || width === 844;
      const ctx = await browser.newContext({
        viewport: { width, height: width === 844 ? 390 : mobile ? 844 : 940 },
        hasTouch: mobile,
        reducedMotion: width === 320 ? "reduce" : "no-preference",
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
      await page.evaluate(() => localStorage.clear());
      await page.reload();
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
      if (width === 1280) {
        await page.screenshot({ path: "private/product.png" });
        await page.locator(".cell[tabindex='0']").focus();
        await page.keyboard.press("A");
        await page.keyboard.press("Backspace");
        await page.keyboard.press("Tab");
        assert.ok(
          await page.evaluate(() => document.activeElement !== document.body),
        );
      }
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
      if (width === 1280 || width === 390) {
        const sq = page.locator(".cell").first();
        await sq.click();
        await page.keyboard.press("X");
        await page.locator("#check").click();
        await page.waitForSelector(".cell.wrong,.cell.right");
        await sq.click();
        await page.keyboard.press("Delete");
        assert.equal(await page.locator(".cell.wrong,.cell.right").count(), 0);
        await page.locator(".strip button:last-child").click();
        await page.locator(".strip button").first().click();
        const cross = page.locator('.cell[aria-label*=" and "]').first();
        await cross.click();
        const old = await page.locator(".strip b").textContent();
        await cross.click();
        assert.notEqual(await page.locator(".strip b").textContent(), old);
      }
      await page.locator("#check").click();
      await page.waitForSelector("#status:text('blank')");
      await page.locator("#reveal").click();
      await page.locator("#proceed").click();
      await page.waitForSelector("#sources a");
      assert.equal(await page.locator("#sources a").count(), 8);
      await page.locator("#check").click();
      await page.waitForSelector("#status:text('revealed')");
      assert.equal(
        await page.locator('.clue[data-state="revealed"]').count(),
        8,
      );
      await page.reload();
      await page.waitForSelector("#status:text('revealed')");
      assert.equal(
        await page.locator(".cell.shown").count(),
        await page.locator(".cell").count(),
      );
      await page.locator("#reset").click();
      await page.locator("#proceed").click();
      assert.equal(await page.locator("#sources a").count(), 0);
      await page.selectOption("select", { index: 2 });
      await page.waitForSelector(".clue");
      for (const name of ["players", "learning", "method", "play"]) {
        await page.locator('nav a[href="#' + name + '"]').click();
        await page.waitForSelector(
          {
            players: "details",
            learning: ".plot button",
            method: "article",
            play: ".cell",
          }[name],
        );
        if (name === "players" || name === "learning") {
          await page.locator("summary").first().click();
          await page.waitForSelector("details[open]");
        }
        if (name === "players") {
          assert.equal(await page.locator(".turns:visible").count(), 1);
          await page.locator(".next").first().click();
          assert.match(
            await page.locator(".transport span").first().textContent(),
            /^2/,
          );
          await page.locator(".prev").first().click();
        }
        if (name === "learning") {
          for (const b of await page.locator(".plot button").all()) {
            await b.click();
            assert.equal(await b.getAttribute("aria-pressed"), "true");
          }
          await page.locator(".try summary").click();
          const previous = await page.locator(".try output").textContent();
          await page.locator(".try button").nth(1).click();
          assert.notEqual(
            await page.locator(".try output").textContent(),
            previous,
          );
          await page.locator(".try button").last().click();
          assert.equal(
            await page.locator(".try output").textContent(),
            previous,
          );
        }
        if (name === "method" && width === 1280) {
          for (const url of await page
            .locator('article a[href]:not([href^="https:"])')
            .evaluateAll((anchors) => anchors.map((a) => a.href))) {
            assert.equal((await page.request.get(url)).status(), 200, url);
          }
        }
        await fits();
        if ([320, 390, 768, 1280].includes(width))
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
        // An old response must never replace a later selection.
        const old = data.puzzles[1].id,
          latest = data.puzzles[3].id;
        const slow = base + "data/" + old + ".json";
        const delay = await page.request.get(slow);
        let release;
        const gate = new Promise((done) => {
          release = done;
        });
        await page.route(
          slow,
          async (route) => {
            await gate;
            await route.fulfill({ response: delay });
          },
          { times: 1 },
        );
        const loading = page.waitForRequest(slow);
        await page.selectOption("select", old);
        await loading;
        await page.selectOption("select", latest);
        await page.waitForSelector(".cell");
        const expected = await page.locator(".clue").allTextContents();
        const returned = page.waitForResponse(slow);
        release();
        await returned;
        await page.evaluate(
          () =>
            new Promise((ok) =>
              requestAnimationFrame(() => requestAnimationFrame(ok)),
            ),
        );
        assert.deepEqual(
          await page.locator(".clue").allTextContents(),
          expected,
        );
        await page.locator(".cell").first().click();
        await page.keyboard.press("X");
        await page.reload();
        await page.waitForSelector(".cell");
        assert.equal(await page.locator("select").inputValue(), latest);
        assert.equal(
          await page.locator(".cell strong").first().innerText(),
          "X",
        );
        await page.locator("#reset").click();
        await page.locator("#proceed").click();
        const solved = await (
          await page.request.get(base + "data/answers/" + latest + ".json")
        ).json();
        for (const [i, letter] of Array.from(solved.grid.join("")).entries()) {
          if (letter === "#") continue;
          await page.locator("#sq" + i).click();
          await page.keyboard.press(letter);
        }
        await page.waitForSelector("#status:text('Solved!')");
        assert.equal(
          await page.locator('.clue[data-state="correct"]').count(),
          8,
        );
        await page.locator(".cell").first().click();
        await page.keyboard.press("Delete");
        assert.equal(await page.locator(".cell.right").count(), 0);
        assert.equal(await page.locator("#sources a").count(), 0);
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
