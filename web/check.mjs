import { chromium } from "playwright";
import assert from "node:assert/strict";
const browser = await chromium.launch({ channel: "chrome" });
try {
  const p = await browser.newPage();
  p.on("pageerror", console.error);
  p.setDefaultTimeout(10000);
  await p.goto("http://127.0.0.1:8764");
  const click = (text) => p.getByText(text, { exact: true }).first().click();
  await p.getByText("功能导览", { exact: true }).first().waitFor();
  await p.locator(".method").first().waitFor()
  assert.equal(await p.locator(".method").count(),35)
  assert.equal(await p.locator("small").count(),0)
  await click("外观");
  for (const theme of ["海松","靛蓝","陶土","夜航"]) {
    await click(theme)
    assert.equal(await p.locator("html").getAttribute("data-theme"),theme)
    if(process.env.PREVIEW) await p.screenshot({path:process.env.PREVIEW+"/"+theme+".png",fullPage:true})
  }
  await click("夜航");
  await click("紧凑布局");
  await p.getByPlaceholder("搜索分析方法").fill("spearman");
  await p.getByLabel("收藏 Spearman 秩相关").click();
  await p.reload();
  await click("收藏");
  assert.equal(await p.locator("html").getAttribute("data-theme"), "夜航");
  assert.equal(await p.locator(".method").count(), 1);
  await click("Spearman 秩相关");
  await click("使用示例");
  await p.locator(".params select").nth(0).selectOption({ index: 1 });
  await p.locator(".params select").nth(1).selectOption({ index: 2 });
  await click("运行分析");
  await p.getByText("统计量", { exact: true }).first().waitFor();
  const preset=p.getByLabel("表格预设")
  await preset.selectOption("青绿竞赛")
  await click("自定义表格")
  await p.getByLabel("正文字号 (pt)").fill("13")
  await p.getByLabel("小数位",{exact:true}).selectOption("2")
  p.once("dialog",d=>d.accept("测试表"))
  await click("另存预设")
  await preset.selectOption("精简网格")
  await preset.selectOption("测试表")
  assert.equal(await p.locator(".output td").first().evaluate(el=>el.style.fontSize),"13pt")
  await p.getByLabel("正文字号 (pt)").fill("14")
  await click("更新预设")
  p.once("dialog",d=>d.accept("新表"))
  await click("重命名预设")
  await click("数据概览");
  await p.locator(".bar").first().waitFor();
  await p.reload();
  await click("答卷明细");
  await click("新增答卷");
  await click("保存修改");
  await click("模型分析");
  await click("运行分析");
  assert.equal(await preset.inputValue(),"新表")
  assert.equal(await p.locator(".output td").first().evaluate(el=>el.style.fontSize),"14pt")
  const download = p.waitForEvent("download");
  await click("Word");
  assert.equal(await (await download).failure(), null);
  await click("模型分析");
  await click("聚类分析");
  await p.locator("summary").filter({ hasText: "选择题项" }).click();
  await click("试用前四个数值题");
  await click("生成聚类图表");
  await p.locator(".clusterplot").waitFor({ timeout: 60000 });
  assert.ok(
    await p.locator(".clusterplot").evaluate(async (img) => {
      await img.decode();
      return img.naturalWidth > 500;
    }),
  );
  assert.equal(await preset.inputValue(),"新表")
  const zip = p.waitForEvent("download", { timeout: 30000 });
  await click("下载完整资料包");
  assert.equal(await (await zip).failure(), null);
  p.once("dialog",d=>d.accept())
  await click("删除预设")
  assert.equal(await preset.inputValue(),"学术三线")
  await p.setViewportSize({ width: 390, height: 844 });
  await click("数据概览");
  await p.locator(".bar").first().waitFor();
  console.log(
    "mobile width",
    await p.evaluate(() => document.documentElement.scrollWidth),
  );
  await click("功能导览")
  await p.locator(".catalog").waitFor()
  assert.equal(await p.evaluate(()=>document.documentElement.scrollWidth),390)
  console.log("passed");
} finally {
  await browser.close();
}
