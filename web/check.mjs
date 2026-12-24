import { chromium } from "playwright";
import assert from "node:assert/strict";
const browser = await chromium.launch({ channel: "chrome" });
try {
  const p = await browser.newPage();
  p.on("pageerror", console.error);
  p.setDefaultTimeout(10000);
  await p.goto("http://127.0.0.1:8764");
  const click = (text) => p.getByText(text, { exact: true }).first().click();
  await click("打开示例项目");
  await p.locator(".bar").first().waitFor();
  await p.reload();
  await click("答卷明细");
  await click("新增答卷");
  await click("保存修改");
  await click("模型分析");
  await click("运行分析");
  const download = p.waitForEvent("download");
  await click("Word");
  assert.equal(await (await download).failure(), null);
  await p.setViewportSize({ width: 390, height: 844 });
  await click("数据概览");
  await p.locator(".bar").first().waitFor();
  console.log(
    "mobile width",
    await p.evaluate(() => document.documentElement.scrollWidth),
  );
  console.log("passed");
} finally {
  await browser.close();
}
