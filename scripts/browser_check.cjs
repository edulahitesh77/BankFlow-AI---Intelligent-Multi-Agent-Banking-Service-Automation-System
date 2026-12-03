// Optional local smoke with Playwright and installed Chrome. Pin only the generated leaf.
const { chromium } = require("playwright");
const fs = require("node:fs");
const crypto = require("node:crypto");
const cfg = Object.fromEntries(
  fs
    .readFileSync(".env", "utf8")
    .split(/\r?\n/)
    .map((s) => s.split("=")),
);
const cert = new crypto.X509Certificate(
  fs.readFileSync(".phase11/frontend/cert.pem"),
);
const pin = crypto
  .createHash("sha256")
  .update(cert.publicKey.export({ type: "spki", format: "der" }))
  .digest("base64");
(async () => {
  const browser = await chromium.launch({
    channel: "chrome",
    args: ["--ignore-certificate-errors-spki-list=" + pin],
  });
  try {
    const page = await browser.newPage({
      viewport: { width: 1480, height: 1030 },
    });
    const errors = [];
    page.on("pageerror", (e) => errors.push(e.name));
    page.setDefaultTimeout(15000);
    await page.goto(
      "https://localhost:" + cfg.FRONTEND_HOST_PORT + "/bank/login",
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
    const shot = async (name) => {
      await page.waitForTimeout(1850);
      await page.screenshot({ path: "docs/" + name + ".png" });
    };
    await click("AI Workflow Visualizer");
    await click("Start lesson");
    await page
      .getByRole("button", { name: /v0.*COMPLETED/i })
      .first()
      .waitFor();
    await shot("phase11-demo");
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
    await page
      .locator("section")
      .filter({ has: page.getByLabel("Agent instance") })
      .last()
      .screenshot({
        path: "docs/phase11-agent.png",
      });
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
    await page.getByLabel("Lesson", { exact: true }).selectOption("8");
    await click("Start lesson");
    await page
      .getByRole("button", { name: /v1.*COMPLETED/i })
      .first()
      .waitFor();
    await page.getByText("RECOVERED", { exact: true }).first().waitFor();
    await shot("phase11-recovery");
    await click("Security Operations");
    await page.getByLabel("Envelope preset").selectOption("ciphertext");
    await click("Encrypt fixture");
    await click("Publish to RabbitMQ");
    await page
      .getByText("INVALID SIGNATURE", { exact: true })
      .first()
      .waitFor();
    await shot("phase11-lab");
    await page.getByRole("button", { name: "Federation", exact: true }).click();
    await click("Send fixture");
    await page.getByText("CONFIRMED", { exact: true }).first().waitFor();
    await shot("phase11-federation");
    await click("Mesa & replay");
    await page.getByText("Database schematic").first().waitFor();
    await page.waitForTimeout(1500);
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
