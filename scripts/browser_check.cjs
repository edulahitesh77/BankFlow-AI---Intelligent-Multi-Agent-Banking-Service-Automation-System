// Optional local smoke with Playwright and installed Chrome. Uses normal browser trust.
const { chromium } = require("playwright");
const fs = require("node:fs");

const cfg = Object.fromEntries(
  fs
    .readFileSync(".env", "utf8")
    .split(/\r?\n/)
    .map((s) => s.split("=")),
);
const mode =
  process.env.BANKFLOW_BROWSER_MODE || cfg.BANKFLOW_BROWSER_MODE || "http";
(async () => {
  const browser = await chromium.launch({
    channel: "chrome",
  });
  try {
    const page = await browser.newPage({
      viewport: { width: 1280, height: 800 },
    });
    const errors = [];
    let monitoring = false;
    page.on("websocket", (socket) => {
      if (
        socket
          .url()
          .startsWith(
            (mode === "https" ? "wss" : "ws") +
              "://localhost:" +
              cfg.FRONTEND_HOST_PORT +
              "/ws/agents/monitoring",
          )
      )
        socket.on("framereceived", () => {
          monitoring = true;
        });
    });
    page.on("pageerror", (e) => errors.push(e.name));
    page.setDefaultTimeout(40000);
    await page.goto(
      mode + "://localhost:" + cfg.FRONTEND_HOST_PORT + "/bank/login",
    );
    await page
      .getByPlaceholder("Employee ID or username")
      .fill("demo_supervisor");
    await page
      .locator("input[type=password]")
      .fill(cfg.DEMO_SUPERVISOR_PASSWORD);
    await page.locator("button[type=submit]").click();
    const click = async (name) =>
      page.getByText(name, { exact: true }).first().click();
    const checkLayout = async (name) => {
      await page.waitForTimeout(1850);
      if (
        await page.evaluate(
          () => document.documentElement.scrollWidth > innerWidth,
        )
      )
        throw Error("Overflow " + name);
    };
    await click("AI Workflow Visualizer");
    const me = () =>
      page.evaluate(async () => (await fetch("/api/auth/me")).status);
    const cookie = (await page.context().cookies()).find(
      (c) => c.name === "bankflow_access_token",
    );
    if (
      !cookie?.httpOnly ||
      !cookie.secure ||
      cookie.sameSite !== "Lax" ||
      (await me()) !== 200
    )
      throw Error("Cookie continuity");
    console.log("Chrome cookie-only session passed");
    await click("Start lesson");
    await page
      .getByRole("button", { name: /v0.*COMPLETED/i })
      .first()
      .waitFor();
    await checkLayout("phase11-demo");
    await click("Replay trace");
    await page
      .getByText(/Recorded order/)
      .first()
      .waitFor();
    await click("Stop trace");
    await click("Verification");
    await page
      .getByText(/Ownership and account activity/)
      .first()
      .waitFor();
    await page.getByLabel("Agent instance").scrollIntoViewIfNeeded();
    await click("Verification");
    const event = page.waitForEvent("download");
    await click("Export Unity replay");
    const recording = JSON.parse(
      fs.readFileSync(await (await event).path(), "utf8"),
    );
    if (
      recording.schema_version !== "1.1.0" ||
      !recording.events.some((e) => e.event_type === "SERVICE_COMPLETED")
    )
      throw Error("Missing service replay");
    const completed = () =>
      page
        .getByRole("button", { name: /v[0-9]+.*COMPLETED/i })
        .first()
        .waitFor();
    for (const n of [2, 3, 4, 5, 6, 7, 8, 9, 10, 11]) {
      console.log("React lesson", n);
      await page
        .getByLabel("Lesson", { exact: true })
        .selectOption(String(n - 1));
      await click("Start lesson");
      if (n === 3) await click("Resubmit 50 leaves");
      if ([2, 3, 4, 6].includes(n)) await completed();
      if (n === 2) {
        for (const role of [
          "Customer",
          "Intake",
          "Request",
          "Verification",
          "Service",
          "Supervisor",
        ]) {
          const tile = page
            .getByRole("button")
            .filter({ has: page.getByText(role, { exact: true }) })
            .first();
          await tile.click();
          const instance = page.getByLabel("Agent instance");
          await instance.waitFor();
          for (const label of [
            "Latest input",
            "Rules evaluated",
            "Decision",
            "Reason code",
            "Latest output",
          ]) {
            await page.getByText(label, { exact: true }).first().waitFor();
          }
          if (role === "Request") await instance.selectOption({ index: 1 });
          await tile.click();
        }
      }
      if (n === 4)
        await page
          .getByText(/Ciphertext . tag/)
          .first()
          .waitFor();
      if (n === 5 || n === 7)
        await page
          .getByText("INVALID SIGNATURE", { exact: true })
          .first()
          .waitFor();
      if (n === 8)
        await page.getByText("REPLAY", { exact: true }).first().waitFor();
      if (n === 9) {
        await page
          .getByRole("button", { name: /v1.*COMPLETED/i })
          .first()
          .waitFor();
        await page.getByText("RECOVERED", { exact: true }).first().waitFor();
        await checkLayout("phase11-recovery");
      }
      if (n === 10)
        await page.getByText("HUMAN REVIEW", { exact: true }).first().waitFor();
      if (n === 11)
        await page
          .getByText(/6.6 completed/)
          .nth(1)
          .waitFor();
      if (
        await page.evaluate(
          () => document.documentElement.scrollWidth > innerWidth,
        )
      )
        throw Error("Overflow " + n);
    }
    await click("Recovery");
    await click("Exhaust retries");
    await page
      .getByText(/Staff action required · inspect retry limit/)
      .first()
      .click();
    await click("Authorize restart from intake");
    await completed();
    await click("Security Operations");
    await page.getByLabel("Envelope preset").selectOption("ciphertext");
    await click("Encrypt fixture");
    await click("Publish to RabbitMQ");
    await page
      .getByText("INVALID SIGNATURE", { exact: true })
      .first()
      .waitFor();
    await checkLayout("phase11-lab");
    await page.getByRole("button", { name: "Federation", exact: true }).click();
    await click("Send fixture");
    await page.getByText("CONFIRMED", { exact: true }).first().waitFor();
    await checkLayout("phase11-federation");
    await click("Mesa & replay");
    await page.getByText("Database schematic").first().waitFor();
    await page.waitForTimeout(1500);
    if (!monitoring) throw Error("No live monitoring frame");
    await click("Log Out");
    await page.locator("input[type=password]").waitFor();
    if (
      (await me()) !== 401 ||
      (await page.context().cookies()).some(
        (c) => c.name === "bankflow_access_token",
      )
    )
      throw Error("Logout");
    for (const role of ["CUSTOMER", "EMPLOYEE", "ADMIN"]) {
      const customer = role === "CUSTOMER";
      await page.goto(
        mode +
          "://localhost:" +
          cfg.FRONTEND_HOST_PORT +
          (customer ? "/customer/login" : "/bank/login"),
      );
      await page
        .getByPlaceholder(customer ? /john_doe/ : "Employee ID or username")
        .fill("demo_" + role.toLowerCase());
      await page
        .locator("input[type=password]")
        .fill(cfg["DEMO_" + role + "_PASSWORD"]);
      await page.locator("button[type=submit]").click();
      const exit = page
        .getByText(customer ? "Sign Out" : "Log Out", { exact: true })
        .first();
      await exit.waitFor();
      if ((await me()) !== 200) throw Error(role + " session");
      await exit.click();
      await page.locator("input[type=password]").waitFor();
      if ((await me()) !== 401) throw Error(role + " logout");
      console.log(role, "login and logout passed");
    }
    if (errors.length) throw Error(errors.join(","));
    console.log(
      "Chrome: supervisor login, normal workflow, agent inspection, Mesa view, replay export, recovery, encrypted tamper rejection, federation passed.",
    );
  } finally {
    await browser.close();
  }
})().catch((e) => {
  console.error(e.message.split("\n")[0]);
  process.exit(1);
});
