import { expect, test, type Page } from "@playwright/test";
import ru from "../messages/ru.json";
import ky from "../messages/ky.json";

const password = "Tаp-At-Clouds-682!";
const originalText = "Көгүлтүр тоолордун арасынан таң атат.";
const translatedText = "Утро встаёт среди голубых гор.";

async function register(page: Page, username: string, displayName = username) {
  await page.goto("/ru/register");
  await page.getByLabel(ru.displayName).fill(displayName);
  await page.getByLabel(ru.email).fill(`${username}@example.test`);
  await page.getByLabel(ru.username).fill(username);
  await page.getByLabel(ru.password).fill(password);
  await page.getByRole("button", { name: ru.needAccount }).click();
  await expect(page).toHaveURL(/\/ru\/account$/);
}

test("uploaded avatar opens in settings and on the public profile", async ({ page }) => {
  const username = `avatar-${Date.now().toString(36)}`;
  await register(page, username);
  await page.goto("/ru/account/settings");
  const open = page.getByRole("button", { name: ru.viewAvatar });
  await expect(page.getByLabel(ru.avatar, { exact: true })).toBeVisible();
  await expect(open).toHaveCount(0);
  const buffer = await page.locator(".site-header .brand:visible").screenshot();
  await page.locator('input[name="avatar"]:visible').setInputFiles({ name: "brand.png", mimeType: "image/png", buffer });
  await page.getByRole("button", { name: ru.save, exact: true }).click();
  await open.click();
  const dialog = page.getByRole("dialog");
  await expect(dialog).toBeVisible();
  await expect.poll(() => dialog.getByRole("img").evaluate(img => (img as HTMLImageElement).naturalWidth)).toBeGreaterThan(0);
  await page.keyboard.press("Escape");
  await expect(dialog).toHaveCount(0);
  await expect(open).toBeFocused();
  await page.setViewportSize({ width: 320, height: 640 });
  await page.goto(`/ky/authors/${username}`);
  const preview = page.getByRole("button", { name: ky.viewAvatar });
  await preview.click();
  await expect(dialog.getByRole("img")).toBeInViewport({ ratio: 1 });
  await dialog.getByRole("button", { name: ky.close }).click();
  await expect(dialog).toHaveCount(0);
  await preview.click();
  await page.mouse.click(5, 5);
  await expect(dialog).toHaveCount(0);
});

test("work kinds switch between links and a picker with a separate writing action", async ({ page }) => {
  await page.setViewportSize({ width: 320, height: 640 });
  await page.goto("/ky");
  const nav = page.getByRole("navigation", { name: ky.browseTypes });
  const picker = nav.locator("summary");
  const write = nav.getByRole("link", { name: ky.writeWork });
  for (const path of ["/ky", "/ky/works?kind=other"]) {
    await expect(page).toHaveURL(path);
    await expect(picker).toBeVisible();
    await expect(write).toHaveAttribute("href", "/ky/account/works/new");
    await expect(nav.getByRole("link")).toHaveCount(1);
    const selectBox = await picker.boundingBox();
    const writeBox = await write.boundingBox();
    expect(writeBox!.x).toBeGreaterThan(selectBox!.x + selectBox!.width);
    expect(writeBox!.y).toBe(selectBox!.y);
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(320);

    await page.setViewportSize({ width: 900, height: 640 });
    await expect(picker).toHaveCount(0);
    await expect(nav.getByRole("list").getByRole("link")).toHaveCount(path === "/ky" ? 5 : 6);
    if (path === "/ky") await expect(write).toBeVisible();
    else await expect(nav.locator('[aria-current="page"]')).toHaveText(ky.other);

    await page.setViewportSize({ width: 320, height: 640 });
    await expect(picker).toHaveText(path === "/ky" ? ky.browseTypes : ky.other);
    await picker.click();
    const list = nav.getByRole("list");
    await expect(list).toBeInViewport({ ratio: 0.99 });
    const button = await picker.boundingBox();
    const menu = await list.boundingBox();
    expect(menu!.x).toBeCloseTo(button!.x);
    expect(menu!.width).toBeCloseTo(button!.width);
    expect(menu!.y).toBeGreaterThanOrEqual(button!.y + button!.height);
    await page.keyboard.press("Escape");
    await expect(list).toBeHidden();
    await expect(picker).toBeFocused();
    await picker.click();
    await page.mouse.click(5, 5);
    await expect(list).toBeHidden();
    await picker.click();
    await list.getByRole("link", { name: path === "/ky" ? ky.other : ky.any, exact: true }).click();
  }
  await expect(page).toHaveURL("/ky/works");
});

test("localized homepage and navigation fit a phone viewport", async ({ page }) => {
  await page.setViewportSize({ width: 375, height: 812 });
  await page.goto("/");
  await expect(page).toHaveURL(/\/ky$/);
  await expect(page.locator("html")).toHaveAttribute("lang", "ky");
  await expect(page.getByRole("heading", { name: ky.homeTitle })).toBeVisible();
  await page.getByRole("banner").getByRole("link", { name: "РУС", exact: true }).click();
  await expect(page.locator("html")).toHaveAttribute("lang", "ru");
  await expect(page.getByRole("heading", { name: ru.homeTitle })).toBeVisible();
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(375);
  await expect(page.getByRole("link", { name: ru.translationNav, exact: true })).toBeInViewport({ ratio: 1 });
  const nav = page.getByRole("navigation", { name: ru.browseTypes });
  const kinds = nav.locator("summary");
  await kinds.click();
  await nav.getByRole("link", { name: ru.poetry }).click();
  await expect(page).toHaveURL(/\/ru\/works\?kind=poetry$/);
  await expect(page.getByRole("heading", { name: ru.catalog, exact: true })).toBeVisible();
  await expect(kinds).toHaveText(ru.poetry);
  await kinds.click();
  await expect(nav.getByRole("list").getByRole("link")).toHaveText([ru.any, ru.poetry, ru.prose, ru.folklore, ru.essay, ru.other]);
  await nav.getByRole("link", { name: ru.prose }).click();
  await expect(page).toHaveURL("/ru/works?kind=prose");
  await expect(kinds).toHaveText(ru.prose);
  const filters = page.locator(".catalog-filters:visible");
  await expect(filters).not.toHaveAttribute("open");
  await filters.getByText(`${ru.catalogFilters} · 1`, { exact: true }).click();
  await expect(page.locator('select[name="kind"]:visible')).toHaveValue("prose");
  await page.getByRole("link", { name: ru.resetFilters }).click();
  await expect(page).toHaveURL(/\/ru\/works$/);
  await expect(kinds).toHaveText(ru.any);
  await expect(filters).not.toHaveAttribute("open");
  await filters.getByText(ru.catalogFilters, { exact: true }).click();
  await page.locator('select[name="language"]:visible').selectOption("ky");
  await page.getByRole("button", { name: ru.applyFilters }).click();
  await expect(page).toHaveURL(/[?&]language=ky(?:&|$)/);
  await page.goto("/ru/works?ordering=-likes_count");
  await page.getByRole("banner").getByRole("link", { name: "КЫР", exact: true }).click();
  await expect(page).toHaveURL(/\/ky\/works\?ordering=-likes_count$/);
  await expect(page.getByRole("heading", { name: ky.catalog, exact: true })).toBeVisible();
  const kyNav = page.getByRole("navigation", { name: ky.browseTypes });
  const kyKinds = kyNav.locator("summary");
  await kyKinds.click();
  await kyNav.getByRole("link", { name: ky.folklore }).click();
  await expect(page).toHaveURL("/ky/works?kind=folklore&ordering=-likes_count");
  await expect(kyKinds).toHaveText(ky.folklore);
  await kyKinds.click();
  await kyNav.getByRole("link", { name: ky.any, exact: true }).click();
  await expect(page).toHaveURL("/ky/works?ordering=-likes_count");
  await expect(kyKinds).toHaveText(ky.any);
});

test("catalog numbers link to the last page and preserve the sort order", async ({ page }) => {
  await page.setViewportSize({ width: 320, height: 812 });
  await page.goto("/ru/works?ordering=-likes_count");
  const response = await page.request.get("/api/v1/works/?ordering=-likes_count");
  expect(response.ok()).toBeTruthy();
  const { count, results } = await response.json();
  const pagination = page.getByRole("navigation", { name: ru.page, exact: true });
  if (count <= results.length) {
    await expect(pagination).toHaveCount(0);
    return;
  }
  const last = Math.ceil(count / results.length);
  const numbers = Array.from({ length: Math.min(5, last) }, (_, index) => String(index + 1));
  if (last > 5) numbers.push("…", String(last));
  await expect(pagination.locator(":scope > *")).toHaveText(numbers);
  await expect(pagination.locator('[aria-current="page"]')).toHaveText("1");
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(320);
  await pagination.getByRole("link", { name: `${ru.page} ${last}`, exact: true }).click();
  await expect(page).toHaveURL(`/ru/works?ordering=-likes_count&page=${last}`);
  await expect(pagination.locator('[aria-current="page"]')).toHaveText(String(last));
  await expect(page.locator(".work-row:visible")).toHaveCount(count - (last - 1) * results.length);
  await page.setViewportSize({ width: 900, height: 812 });
  const poetry = page.getByRole("navigation", { name: ru.browseTypes }).getByRole("link", { name: ru.poetry });
  await expect(poetry).toHaveAttribute("href", "/ru/works?kind=poetry&ordering=-likes_count");
  await pagination.getByRole("link", { name: `${ru.page} 1`, exact: true }).click();
  await expect(pagination.locator('[aria-current="page"]')).toHaveText("1");
});

test("authors and translators publish, readers compare, moderation withdraws", async ({ browser, baseURL }) => {
  const adminUsername = process.env.E2E_ADMIN_USERNAME;
  const adminPassword = process.env.E2E_ADMIN_PASSWORD;
  if (!adminUsername || !adminPassword) throw new Error("Set E2E_ADMIN_USERNAME and E2E_ADMIN_PASSWORD for the isolated demo environment.");

  const runId = Date.now().toString(36);
  const authorContext = await browser.newContext({ baseURL });
  const readerContext = await browser.newContext({ baseURL });
  const translatorContext = await browser.newContext({ baseURL });
  const adminContext = await browser.newContext({ baseURL });
  try {
    const author = await authorContext.newPage();
    const reader = await readerContext.newPage();
    const translator = await translatorContext.newPage();
    const moderator = await adminContext.newPage();

    const title = `Өрөөндөгү жаңы таң ${runId}`;
    const translatedTitle = `Новое утро ${runId}`;
    const authorUsername = `e2e-author-${runId}`;
    const translatorName = "Переводчик".repeat(10);
    await test.step("Register and log in again with a fresh session", async () => {
      await register(author, authorUsername);
      await author.getByRole("button", { name: ru.logout }).click();
      await expect(author).toHaveURL(/\/ru$/);
      expect((await author.request.get("/api/v1/auth/me/")).status()).toBe(403);
      await author.goto("/ru/login");
      await author.getByLabel(ru.username).fill(authorUsername);
      await author.getByLabel(ru.password).fill(password);
      await author.getByRole("button", { name: ru.login, exact: true }).click();
      await expect(author).toHaveURL(/\/ru\/account$/);
      await register(reader, `e2e-reader-${runId}`);
      await register(translator, `e2e-translator-${runId}`, translatorName);
    });

    let workId = "";
    await test.step("Save a draft, preview and publish it", async () => {
      await author.goto("/ru/account/works/new");
      await author.getByRole("textbox", { name: ru.fieldTitle, exact: true }).fill(title);
      await author.locator('select[name="language"]:visible').selectOption("ky");
      await author.locator('select[name="genre"]:visible').selectOption("lyric");
      await author.locator('select[name="kind"]:visible').selectOption("poetry");
      await author.getByRole("textbox", { name: ru.fieldDescription, exact: true }).fill("Демонстрационный текст сквозного теста.");
      await author.getByRole("textbox", { name: ru.fieldText, exact: true }).fill(originalText);
      await author.getByRole("button", { name: ru.preview }).click();
      await expect(author.getByRole("region", { name: ru.preview }).getByText(originalText)).toBeVisible();
      await author.getByRole("button", { name: ru.save, exact: true }).click();
      await expect(author).toHaveURL(/\/ru\/account\/works\/[0-9a-f-]{36}$/);
      workId = new URL(author.url()).pathname.split("/").at(-1)!;
      await author.getByRole("button", { name: ru.publish, exact: true }).click();
      await expect(author).toHaveURL(`/ru/works/${workId}`);
      await expect(author.getByText(originalText, { exact: true })).toBeVisible();
      await expect(author.getByRole("navigation", { name: ru.readingLanguage })).toHaveCount(0);
      const passport = author.locator(".work-passport:visible");
      await expect(passport).not.toHaveAttribute("open");
      await passport.getByText(ru.digitalPassport, { exact: true }).click();
      await expect(passport.getByText(workId, { exact: true })).toBeVisible();
    });

    let requestPath = "";
    await test.step("Find the work, react, review and request a translation", async () => {
      await reader.goto("/ru/works");
      await reader.getByRole("textbox", { name: ru.workSearch, exact: true }).fill(title.toUpperCase());
      await reader.getByRole("button", { name: ru.search }).click();
      const row = reader.getByRole("listitem").filter({ has: reader.getByRole("link", { name: title }) });
      await row.click({ position: { x: 3, y: 3 } });
      await expect(reader).toHaveURL(`/ru/works/${workId}`);
      await reader.getByRole("button", { name: new RegExp(ru.like) }).click();
      await expect(reader.getByRole("button", { name: new RegExp(ru.unlike) })).toBeVisible();
      await reader.getByRole("button", { name: ru.saveBookmark }).click();
      await expect(reader.getByRole("button", { name: ru.removeBookmark })).toBeVisible();
      await reader.getByRole("textbox", { name: ru.writeReview, exact: true }).fill("Мне понравилось описание рассвета.");
      await reader.getByRole("button", { name: ru.send, exact: true }).click();
      await expect(reader.getByText("Мне понравилось описание рассвета.", { exact: true })).toBeVisible();
      await reader.locator('select[name="target_language"]:visible').selectOption("ru");
      await reader.getByRole("button", { name: ru.requestTranslation }).click();
      await expect(reader).toHaveURL(/\/ru\/lab\/[0-9a-f-]{36}$/);
      requestPath = new URL(reader.url()).pathname;
      await expect(reader.getByRole("button", { name: ru.withdrawVote })).toBeVisible();
    });

    let translationId = "";
    let alternativeId = "";
    await test.step("Apply, authorize, submit and approve a translation", async () => {
      await translator.goto(requestPath);
      await translator.getByRole("button", { name: ru.apply }).click();
      await expect(translator).toHaveURL(/\/ru\/account\/translations\/[0-9a-f-]{36}$/);
      translationId = new URL(translator.url()).pathname.split("/").at(-1)!;
      await expect(translator.getByText(ru.requested, { exact: true })).toBeVisible();

      await author.goto("/ru/account/translations?role=author");
      await author.getByRole("link", { name: title }).click();
      await author.getByRole("button", { name: ru.authorize }).click();
      await expect(author.getByText(ru.authorized, { exact: true })).toBeVisible();

      await reader.goto(requestPath.replace("/ru/", "/ky/"));
      await expect(reader.getByRole("main").getByText(ky.independentTranslation)).toBeVisible();
      await reader.getByRole("button", { name: ky.apply }).click();
      await expect(reader).toHaveURL(/\/ky\/account\/translations\/[0-9a-f-]{36}$/);
      alternativeId = new URL(reader.url()).pathname.split("/").at(-1)!;
      expect(alternativeId).not.toBe(translationId);
      await expect(reader.getByText(ky.requested, { exact: true })).toBeVisible();

      await translator.reload();
      await translator.getByRole("link", { name: ru.unreadNotifications }).click();
      await expect(translator.getByText(ru.notificationAuthorize)).toBeVisible();
      await translator.getByRole("button", { name: ru.markRead }).click();
      await expect(translator.getByRole("button", { name: ru.markRead })).toHaveCount(0);
      await expect(translator.getByText(ru.notificationAuthorize)).toBeVisible();
      await translator.goto(requestPath);
      await translator.getByRole("link", { name: ru.openMyApplication }).click();
      await expect(translator).toHaveURL(`/ru/account/translations/${translationId}`);
      await translator.getByRole("textbox", { name: ru.fieldTitle, exact: true }).fill(translatedTitle);
      await translator.getByRole("textbox", { name: ru.fieldText, exact: true }).fill(translatedText);
      await translator.getByRole("button", { name: ru.save, exact: true }).click();
      await translator.getByRole("button", { name: ru.submit, exact: true }).click();
      await expect(translator.getByText(ru.submitted, { exact: true })).toBeVisible();

      await author.reload();
      await expect(author.getByText(translatedText, { exact: true })).toBeVisible();
      await author.getByRole("button", { name: ru.approve }).click();
      await expect(author.getByRole("link", { name: ru.publishedTranslation })).toBeVisible();
    });

    await test.step("Read and compare the pinned original and translation", async () => {
      await reader.goto(`/ru/works/${workId}`);
      await reader.getByRole("navigation", { name: ru.readingLanguage }).getByRole("link", { name: /русский.*№1/i }).click();
      await expect(reader.getByRole("heading", { name: translatedTitle, exact: true })).toBeVisible();
      await expect(reader.getByText(translatedText, { exact: true })).toBeVisible();
      await reader.getByRole("link", { name: ru.compare }).click();
      await expect(reader.getByText(originalText, { exact: true })).toBeVisible();
      await expect(reader.getByText(translatedText, { exact: true })).toBeVisible();
      await reader.setViewportSize({ width: 375, height: 812 });
      await expect(reader.getByRole("link", { name: translatorName })).toBeVisible();
      expect(await reader.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(375);
      await reader.getByRole("button", { name: ru.translation, exact: true }).click();
      await expect(reader.getByText(translatedText, { exact: true })).toBeVisible();
      await expect(reader.getByText(originalText, { exact: true })).toBeHidden();
    });

    await test.step("Publish an independent translation and switch between both variants", async () => {
      const path = `/ru/account/translations/${alternativeId}`;
      await author.goto(path);
      await author.getByRole("button", { name: ru.authorize }).click();
      await expect(author.getByText(ru.authorized, { exact: true })).toBeVisible();
      await reader.goto(path);
      await reader.getByRole("textbox", { name: ru.fieldTitle, exact: true }).fill("Другой вариант");
      await reader.getByRole("textbox", { name: ru.fieldText, exact: true }).fill("За горами светает.");
      await reader.getByRole("button", { name: ru.save, exact: true }).click();
      await reader.getByRole("button", { name: ru.submit, exact: true }).click();
      await expect(reader.getByText(ru.submitted, { exact: true })).toBeVisible();
      await author.reload();
      await author.getByRole("button", { name: ru.approve }).click();
      await expect(author.getByRole("link", { name: ru.publishedTranslation })).toBeVisible();
      await reader.goto(`/ru/works/${workId}`);
      const choices = reader.getByRole("navigation", { name: ru.readingLanguage });
      await choices.getByRole("link", { name: new RegExp(`@e2e-reader-${runId}`) }).click();
      await expect(reader.getByRole("heading", { name: "Другой вариант" })).toBeVisible();
      await choices.getByRole("link", { name: new RegExp(`@e2e-translator-${runId}`) }).click();
      await expect(reader.getByRole("heading", { name: translatedTitle })).toBeVisible();
    });

    await test.step("Hide the original in Django Admin and verify both disappear publicly", async () => {
      await moderator.goto("/admin/login/?next=/admin/publications/work/");
      await moderator.locator("#id_username").fill(adminUsername);
      await moderator.locator("#id_password").fill(adminPassword);
      await moderator.locator('input[type="submit"]').click();
      await expect(moderator).toHaveURL(/\/admin\/publications\/work\//);
      await moderator.goto(`/admin/publications/work/?q=${encodeURIComponent(title)}`);
      await moderator.locator(`input[name="_selected_action"][value="${workId}"]`).check();
      await moderator.locator('select[name="action"]').selectOption("hide_works");
      await moderator.locator('button[name="index"]').click();
      await expect.poll(async () => (await reader.request.get(`/api/v1/works/${workId}/`)).status()).toBe(404);
      expect((await reader.request.get(`/api/v1/translations/${translationId}/published/`)).status()).toBe(404);
      await reader.goto(`/ru/works/${workId}?translation=${translationId}`);
      await expect(reader.getByRole("heading", { name: ru.notFound })).toBeVisible();
      await expect(reader.getByText(translatedText, { exact: true })).toBeHidden();
    });
  } finally {
    await Promise.all([authorContext.close(), readerContext.close(), translatorContext.close(), adminContext.close()]);
  }
});
