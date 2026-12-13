// Use a user-selected Chromium binary, the Linux system package, or Playwright's browser.
const { existsSync } = require("node:fs");
const executablePath =
  process.env.CHROMIUM_PATH ||
  (existsSync("/usr/bin/chromium") ? "/usr/bin/chromium" : undefined);
module.exports = { headless: true, executablePath };
