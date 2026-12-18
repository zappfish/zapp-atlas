/**
 * A smoke test of the whole stack: the server-rendered pages, development
 * sign-in, the React client, and the API behind it.
 *
 * It checks that the pieces are connected, not how each screen behaves. The
 * experiment's page has tests of its own, in experiment.spec.ts.
 *
 * See playwright.config.ts for how the server is started.
 */

import { expect, test } from "@playwright/test";

import { card, GROUP, signIn } from "./support";

test("a signed-out visitor is sent to sign in", async ({ page }) => {
  await page.goto("/my-submissions");
  await expect(page).toHaveURL(/\/login$/);
});

test("signing in shows the caller's research group", async ({ page }) => {
  await signIn(page);
  await expect(page.getByRole("link", { name: GROUP })).toBeVisible();
});

test("My Submissions lists the studies of the caller's groups, each opening its page", async ({
  page,
}) => {
  await signIn(page);

  // One of the studies the seed gives the group, which is public.
  const study = page.locator("#submissions").getByRole("link", { name: "PMID:22194820" });
  await expect(study).toBeVisible();
  await page.getByRole("button", { name: /^Private/ }).click();
  await expect(study).toBeHidden();

  await page.getByRole("button", { name: /^All/ }).click();
  await study.click();
  await expect(page).toHaveURL(/\/research-groups\/\d+\/studies\/\d+$/);
  await expect(page.getByRole("heading", { name: "PMID:22194820" })).toBeVisible();
});

test("a group's page lists its fish tank, chemical cabinet and studies", async ({
  page,
}) => {
  await signIn(page);
  await page.getByRole("link", { name: GROUP }).click();

  await expect(page.getByRole("heading", { name: GROUP })).toBeVisible();
  await expect(page.getByText("ZFIN:ZDB-GENO-960809-7")).toBeVisible();
  await expect(page.getByText("CHEBI:33216")).toBeVisible();
  // One of the studies the seed gives the group.
  await expect(page.getByText("PMID:22194820")).toBeVisible();
});

test("a member is added by their ORCID as pasted, and one that cannot be read is not sent", async ({
  page,
}) => {
  await signIn(page);
  await page.getByRole("link", { name: GROUP }).click();
  await page.getByRole("button", { name: /^Members/ }).click();

  const dialog = page.getByRole("dialog");
  const orcid = dialog.getByRole("textbox", { name: "ORCID" });
  const add = dialog.getByRole("button", { name: "Add member", exact: true });
  let sent = 0;
  page.on("request", (request) => {
    if (request.method() === "POST" && request.url().endsWith("/members")) sent += 1;
  });

  await orcid.fill("https://orcid.org/0000-0002-9079");
  await add.click();
  await expect(dialog.getByRole("alert")).toHaveText(
    "Enter an ORCID, e.g. 0000-0002-1825-0097.",
  );
  await expect(orcid).toHaveAttribute("aria-invalid", "true");
  expect(sent).toBe(0);

  await orcid.fill("https://orcid.org/0000-0002-9079-593x");
  await add.click();
  await expect(dialog.getByText("0000-0002-9079-593X")).toBeVisible();
  await expect(orcid).toHaveValue("");

  // The server's refusal is shown too.
  await orcid.fill("0000-0002-9079-593X");
  await add.click();
  await expect(dialog.getByRole("alert")).toHaveText(
    "That ORCID is already a member of this group",
  );
  expect(sent).toBe(2);
});

test("a member's role and title are changed in the form that adds them", async ({
  page,
}) => {
  await signIn(page);
  await page.getByRole("link", { name: GROUP }).click();
  await page.getByRole("button", { name: /^Members/ }).click();
  const dialog = page.getByRole("dialog");

  await dialog.getByRole("textbox", { name: "ORCID" }).fill("0000-0001-5109-3700");
  await dialog.getByRole("textbox", { name: "Title" }).fill("Postdoc");
  await dialog.getByRole("button", { name: "Add member" }).click();
  const row = dialog.getByRole("listitem").filter({ hasText: "0000-0001-5109-3700" });
  await expect(row.getByText("Postdoc")).toBeVisible();

  await row.getByLabel("Actions for 0000-0001-5109-3700").click();
  await row.getByRole("menuitem", { name: "Edit" }).click();
  await expect(dialog.getByRole("textbox", { name: "ORCID" })).toHaveValue(
    "0000-0001-5109-3700",
  );
  await dialog.getByRole("textbox", { name: "Title" }).fill("Lab manager");
  await dialog.getByRole("combobox", { name: "Role" }).selectOption("admin");
  await dialog.getByRole("button", { name: "Update member" }).click();

  await expect(row.getByText("Lab manager")).toBeVisible();
  await expect(row.getByText("Admin")).toBeVisible();
  // Saved, the form is back to adding.
  await expect(dialog.getByRole("button", { name: "Add member" })).toBeVisible();
});

test("a study added on the group page is saved as a draft, and listed", async ({
  page,
  playwright,
}) => {
  await signIn(page);
  await page.getByRole("link", { name: GROUP }).click();
  await page.getByRole("button", { name: "+ New study" }).click();

  const dialog = page.getByRole("dialog");
  await dialog.getByRole("combobox").selectOption("unpublished");
  await dialog.getByPlaceholder("e.g. Tamoxifen heart study").fill("Smoke test study");
  await dialog.getByRole("button", { name: "Add study" }).click();

  // Creating a study opens its own page.
  await expect(page).toHaveURL(/\/studies\/\d+$/);
  await expect(page.getByText("Smoke test study").first()).toBeVisible();

  const id = page.url().split("/").pop();
  const stored = await (await page.request.get(`/api/studies/${id}`)).json();
  expect(stored).toMatchObject({ nickname: "Smoke test study", status: "draft" });

  // A draft is not visible to someone who is not signed in.
  const anonymous = await playwright.request.newContext({
    baseURL: new URL(page.url()).origin,
  });
  expect((await anonymous.get(`/api/studies/${id}`)).status()).toBe(404);
  await anonymous.dispose();

  // Back on the group's page, the new study is in its list.
  await page.goto(page.url().replace(/\/studies\/\d+$/, ""));
  const studies = page.locator("#studies");
  const more = studies.getByRole("button", { name: /View \d+ more/ });
  const listed = studies.getByText("Smoke test study");
  await expect(listed.or(more)).toBeVisible();
  if (await more.isVisible()) await more.click();
  await expect(listed).toBeVisible();
});

test("a study's own fields are edited on its page, and checked as the schema says", async ({
  page,
}) => {
  await signIn(page);
  const groups = await (await page.request.get("/api/research-groups")).json();
  const study = await (
    await page.request.post("/api/studies", {
      data: { research_group: groups[0].id, status: "draft", nickname: "Edit me" },
    })
  ).json();
  await page.goto(`/research-groups/${groups[0].id}/studies/${study.id}`);

  await page.getByLabel("Actions for Edit me").click();
  await page.getByRole("menuitem", { name: "Edit" }).click();
  const dialog = page.getByRole("dialog");
  // The nickname it was saved with is there to change.
  await expect(dialog.getByPlaceholder("e.g. Tamoxifen heart study")).toHaveValue("Edit me");

  // The schema says what a publication looks like, and gives the example.
  const publication = dialog.getByPlaceholder("PMID:41812223 or DOI:10.1000/xyz123");
  await publication.fill("in press");
  await dialog.getByRole("button", { name: "Save" }).click();
  await expect(dialog.getByText("Enter this in the form PMID:22194820.")).toBeVisible();

  await publication.fill("PMID:41812223");
  await dialog.getByPlaceholder("What the study sets out to do").fill("Edited on its page");
  await dialog.getByRole("button", { name: "Save" }).click();
  await expect(dialog).toBeHidden();
  await expect(page.getByText("Edited on its page")).toBeVisible();
  // Whoever saved it is named, from the server's record of the save.
  await expect(page.getByText("Entered by")).toBeVisible();
  await expect(page.getByText("Josiah Carberry").last()).toBeVisible();

  const stored = await (await page.request.get(`/api/studies/${study.id}`)).json();
  expect(stored).toMatchObject({
    publication: "PMID:41812223",
    nickname: "Edit me",
    description: "Edited on its page",
    // Left as it was: a body carries the group and status it was read with.
    status: "draft",
    research_group: groups[0].id,
  });
});

test("a study is made public, and private again, on its page", async ({
  page,
  playwright,
}) => {
  await signIn(page);
  const groups = await (await page.request.get("/api/research-groups")).json();
  const study = await (
    await page.request.post("/api/studies", {
      data: {
        research_group: groups[0].id,
        status: "draft",
        nickname: "Share me",
        description: "Kept through both changes",
      },
    })
  ).json();
  const anonymous = await playwright.request.newContext({
    baseURL: new URL(page.url()).origin,
  });
  const seenFromOutside = async () =>
    (await anonymous.get(`/api/studies/${study.id}`)).status();

  await page.goto(`/research-groups/${groups[0].id}/studies/${study.id}`);
  await expect(page.getByText("Private, visible to this group only")).toBeVisible();
  expect(await seenFromOutside()).toBe(404);

  await page.getByLabel("Actions for Share me").click();
  await page.getByRole("menuitem", { name: "Make public" }).click();
  const dialog = page.getByRole("dialog");
  await dialog.getByRole("button", { name: "Make public" }).click();
  await expect(page.getByText("Public, visible to everyone")).toBeVisible();
  expect(await seenFromOutside()).toBe(200);
  // The study's other fields are as they were.
  expect((await (await anonymous.get(`/api/studies/${study.id}`)).json()).description).toBe(
    "Kept through both changes",
  );

  await page.getByLabel("Actions for Share me").click();
  await page.getByRole("menuitem", { name: "Make private" }).click();
  await dialog.getByRole("button", { name: "Make private" }).click();
  await expect(page.getByText("Private, visible to this group only")).toBeVisible();
  expect(await seenFromOutside()).toBe(404);
  await anonymous.dispose();
});

test("the signed-in session can save a study, and a draft stays private", async ({
  page,
  playwright,
}) => {
  await signIn(page);
  const groups = await (await page.request.get("/api/research-groups")).json();

  const created = await page.request.post("/api/studies", {
    data: {
      research_group: groups[0].id,
      status: "draft",
      nickname: "Smoke test pilot",
    },
  });
  expect(created.status()).toBe(201);
  const study = await created.json();

  const replaced = await page.request.put(`/api/studies/${study.id}`, {
    data: {
      research_group: groups[0].id,
      status: "draft",
      nickname: "Smoke test pilot",
      description: "Edited",
    },
  });
  expect(replaced.status()).toBe(200);
  expect((await replaced.json()).description).toBe("Edited");

  // Someone who is not signed in cannot see a draft, or write to anything.
  const anonymous = await playwright.request.newContext({
    baseURL: new URL(page.url()).origin,
  });
  expect((await anonymous.get(`/api/studies/${study.id}`)).status()).toBe(404);
  expect(
    (await anonymous.post("/api/studies", { data: {} })).status(),
  ).toBe(401);
  await anonymous.dispose();
});

test("a fish described in the tank dialog gets its ZFIN ids, and the form offers it", async ({
  page,
}) => {
  await signIn(page);
  await page.getByRole("link", { name: GROUP }).click();
  await page.getByRole("button", { name: "+ Add fish" }).click();

  // The lines and alleles come from server/tests/zfin_fixture: fh111 is
  // registered heterozygous on AB as ZDB-GENO-160602-1 / ZDB-FISH-160602-1.
  const dialog = page.getByRole("dialog");
  await dialog.getByLabel("Wild-type background").selectOption({ label: "AB" });
  await dialog.getByPlaceholder(/Allele \(fh111\)/).fill("fh111");
  await dialog.getByRole("button", { name: /^fh111/ }).click();
  await expect(dialog.getByText(/1 allele still needs a zygosity/)).toBeVisible();
  await dialog.getByLabel("Zygosity in this fish").selectOption("heterozygous");
  await expect(dialog.getByText("Matches ZFIN fish ZFIN:ZDB-FISH-160602-1", { exact: false })).toBeVisible();
  await dialog.getByPlaceholder("What this group calls the line").fill("fh111 carriers");
  await dialog.getByRole("button", { name: "Add to tank" }).click();

  // Listed under its nickname, with the genotype ZFIN matched.
  const tank = page.locator("#fish-tank");
  await expect(tank.getByText("fh111 carriers")).toBeVisible();
  await expect(tank.getByText("ZFIN:ZDB-GENO-160602-1")).toBeVisible();

  // Stored as described, with the ids the server matched.
  const groups = await (await page.request.get("/api/research-groups")).json();
  const entries = await (
    await page.request.get(`/api/research-groups/${groups[0].id}/fish-tank`)
  ).json();
  const saved = entries.find((e: { nickname: string | null }) => e.nickname === "fh111 carriers");
  expect(saved.fish).toMatchObject({
    background_zfin_id: "ZFIN:ZDB-GENO-960809-7",
    background_name: "AB",
    genotype_zfin_id: "ZFIN:ZDB-GENO-160602-1",
    fish_zfin_id: "ZFIN:ZDB-FISH-160602-1",
    alleles: [
      {
        allele_zfin_id: "ZFIN:ZDB-ALT-160602-14",
        allele_symbol: "fh111",
        alteration_type: "point_mutation",
        affected_gene_symbol: "snapc1b",
        zygosity: "heterozygous",
        // Left alone in the dialog, so not recorded.
        mother_zygosity: null,
        father_zygosity: null,
      },
    ],
  });

  // A new experiment's form offers the tank's lines, and shows the chosen one.
  const study = await (
    await page.request.post("/api/studies", {
      data: { research_group: groups[0].id, status: "draft", nickname: "Tank test" },
    })
  ).json();
  await page.goto(
    `/research-groups/${groups[0].id}/studies/${study.id}/experiments/new`,
  );
  await page
    .getByLabel("Select a fish line from your tank")
    .selectOption({ label: "fh111 carriers — fh111/+ (AB)" });
  const fish = card(page, "Treatment group 1");
  await expect(fish.getByText("fh111 carriers", { exact: true })).toBeVisible();
  await expect(fish.getByText(/ZFIN:ZDB-GENO-160602-1/)).toBeVisible();
});
