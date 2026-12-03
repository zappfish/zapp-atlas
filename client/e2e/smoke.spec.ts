/**
 * A smoke test of the whole stack: the server-rendered pages, development
 * sign-in, the React client, and the API behind it.
 *
 * It checks that the pieces are connected, not how each screen behaves.
 *
 * See playwright.config.ts for how the server is started.
 */

import { expect, test, type Locator, type Page } from "@playwright/test";

/** The group the seed gives the development identity. */
const GROUP = "Zebrafish Toxicology Lab";

/**
 * Waits for an exposure event's card to be saved, which folds it. Its Save
 * button going is no sign of that: the button is renamed while the request
 * is on its way. The card's own toggle is its first; the info buttons inside
 * open too.
 */
const folded = (card: Locator) =>
  expect(card.locator("button[aria-expanded]").first()).toHaveAttribute(
    "aria-expanded",
    "false",
  );

async function signIn(page: Page) {
  await page.goto("/login");
  await page.getByRole("button", { name: "Sign in as Josiah Carberry" }).click();
  await expect(page).toHaveURL(/\/my-submissions$/);
}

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
  if (await more.isVisible()) await more.click();
  await expect(studies.getByText("Smoke test study")).toBeVisible();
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
    allele: [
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
  const fish = page.locator("#fish");
  await expect(fish.getByText("fh111 carriers")).toBeVisible();
  await expect(fish.getByText(/ZFIN:ZDB-GENO-160602-1/)).toBeVisible();
});

test("an experiment is set up on its page, saved, reopened and changed", async ({
  page,
}) => {
  await signIn(page);
  const groups = await (await page.request.get("/api/research-groups")).json();
  const study = await (
    await page.request.post("/api/studies", {
      data: { research_group: groups[0].id, status: "draft", nickname: "Experiment test" },
    })
  ).json();
  const stored = async () =>
    (await (await page.request.get(`/api/studies/${study.id}`)).json()).experiment;

  await page.goto(`/research-groups/${groups[0].id}/studies/${study.id}`);
  await page.getByRole("link", { name: "+ New experiment" }).click();
  await expect(page.getByRole("heading", { name: "New experiment" })).toBeVisible();
  // Nothing hangs off an experiment that has not been saved.
  await expect(page.getByText("Save the experiment to add its exposure events.")).toBeVisible();

  // The setup: a fish from the tank, how it was kept, and a control.
  await page.getByLabel("Select a fish line from your tank").selectOption({ index: 1 });
  await page.getByRole("radio", { name: "Non-standard" }).check();
  await page.getByRole("textbox", { name: "Describe the conditions" }).fill("Kept in the dark");
  await page.getByRole("radio", { name: "Vehicle control" }).check();
  await page.getByLabel("Vehicle used").selectOption("dmso");
  await page.getByRole("textbox", { name: "Vehicle concentration" }).fill("0.1");
  await page.getByRole("button", { name: "Save experiment" }).click();

  // Saved, and now at the address named for it.
  await expect(page).toHaveURL(/\/experiments\/\d+$/);
  await expect(page.getByRole("heading", { name: "Experiment", exact: true })).toBeVisible();

  // An exposure event is saved on its own, and checked before it is sent.
  await page.getByRole("button", { name: "+ Add an exposure event" }).click();
  const group = page.getByRole("form", { name: "Exposure event 1" });
  await group.getByLabel("Select a chemical from your cabinet").selectOption({ index: 1 });
  await group.getByRole("textbox", { name: "Substance concentration" }).fill("10");
  // A vehicle's concentration is refused without the vehicle it is of.
  await group.getByRole("textbox", { name: "Vehicle concentration" }).fill("0.1");
  await group.getByRole("textbox", { name: "Start stage" }).fill("6");
  await group.getByRole("textbox", { name: "End stage" }).fill("2");
  await group.getByRole("button", { name: "Save exposure event" }).click();
  await expect(group.getByText("Must not be before the start stage.")).toBeVisible();
  await expect(group.getByText("This is required.")).toBeVisible();
  await group.getByLabel("Vehicle of dilution").selectOption("dmso");
  await group.getByRole("textbox", { name: "End stage" }).fill("120");
  await group.getByLabel("Additional exposure condition").fill("Plates sealed");
  await group.getByRole("button", { name: "Save exposure event" }).click();
  // Folded to a line once saved.
  await folded(group);
  await expect(group.getByText(/10 µM/)).toBeVisible();

  expect(await stored()).toMatchObject([
    {
      standard_rearing_condition: false,
      rearing_condition_comment: "Kept in the dark",
      fish: { background_name: "AB" },
      control: [
        {
          control_type: "Vehicle control",
          vehicle_if_treated: {
            vehicle_type: "dmso",
            concentration: { numeric_value: 0.1, unit: "%" },
          },
        },
      ],
      exposure_event: [
        {
          route: "aquatic_environment",
          regimen: { exposure_regimen_type: "continuous" },
          stressor: [{ concentration: { numeric_value: 10, unit: "µM" } }],
          vehicle: [{ vehicle_type: "dmso", concentration: { numeric_value: 0.1, unit: "%" } }],
          // 6 hpf and 120 hpf, as the stages they fall in.
          exposure_start_stage: "ZFS:0000019",
          exposure_end_stage: "ZFS:0000037",
          additional_exposure_condition: "Plates sealed",
        },
      ],
    },
  ]);

  // Opened again, it holds what was saved, and a change to it is a replacement.
  await page.reload();
  const conditions = page.getByRole("textbox", { name: "Describe the conditions" });
  await expect(conditions).toHaveValue("Kept in the dark");
  await conditions.fill("Kept at 30 degrees");
  await page.getByRole("button", { name: "Save experiment" }).click();
  await expect(page.getByText("Changes not saved.")).toBeHidden();

  const [experiment] = await stored();
  expect(experiment.rearing_condition_comment).toBe("Kept at 30 degrees");
  // What the form did not change is as it was, the fish and control included.
  expect(experiment.fish).toMatchObject({ background_name: "AB" });
  expect(experiment.control).toHaveLength(1);
  // Saving the experiment leaves its exposure events alone.
  expect(experiment.exposure_event).toHaveLength(1);

  // The study's page lists it.
  await page.goto(`/research-groups/${groups[0].id}/studies/${study.id}`);
  await expect(page.locator("#experiments").getByText("1 exposure event")).toBeVisible();
});

test("what a folded section or card holds is still saved", async ({ page }) => {
  await signIn(page);
  const groups = await (await page.request.get("/api/research-groups")).json();
  const post = async (path: string, data: object) =>
    (await page.request.post(path, { data })).json();
  const study = await post("/api/studies", {
    research_group: groups[0].id,
    status: "draft",
    nickname: "Folding test",
  });
  const experiment = await post(`/api/studies/${study.id}/experiments`, {
    standard_rearing_condition: false,
    rearing_condition_comment: "Kept in the dark",
    control: [
      {
        control_type: "Vehicle control",
        vehicle_if_treated: {
          vehicle_type: "other_not_listed",
          unrecognized_chemical_name: "Fish water",
        },
      },
    ],
  });

  await page.goto(
    `/research-groups/${groups[0].id}/studies/${study.id}/experiments/${experiment.id}`,
  );
  await page.getByRole("button", { name: "Collapse Experiment Information" }).click();
  await expect(page.getByRole("textbox", { name: "Describe the conditions" })).toBeHidden();
  await page.getByRole("button", { name: "Control 1" }).click();
  await expect(page.getByRole("textbox", { name: "Vehicle name" })).toBeHidden();

  // A change elsewhere, and a save with both still folded.
  await page.getByLabel("Select a fish line from your tank").selectOption({ index: 1 });
  await expect(page.getByText("Changes not saved.")).toBeVisible();
  await page.getByRole("button", { name: "Save experiment" }).click();
  await expect(page.getByText("Changes not saved.")).toBeHidden();

  const [stored] = (await (await page.request.get(`/api/studies/${study.id}`)).json())
    .experiment;
  expect(stored).toMatchObject({
    fish: { background_name: "AB" },
    rearing_condition_comment: "Kept in the dark",
    control: [{ vehicle_if_treated: { unrecognized_chemical_name: "Fish water" } }],
  });

  // Opened again, each holds what it did.
  await page.getByRole("button", { name: "Expand Experiment Information" }).click();
  await expect(page.getByRole("textbox", { name: "Describe the conditions" })).toHaveValue(
    "Kept in the dark",
  );
});

/** A study with one experiment, and the exposure events stored for it. */
async function experimentOf(page: Page, nickname: string) {
  const groups = await (await page.request.get("/api/research-groups")).json();
  const post = async (path: string, data: object) =>
    (await page.request.post(path, { data })).json();
  const study = await post("/api/studies", {
    research_group: groups[0].id,
    status: "draft",
    nickname,
  });
  const experiment = await post(`/api/studies/${study.id}/experiments`, {
    standard_rearing_condition: true,
  });
  return {
    path: `/research-groups/${groups[0].id}/studies/${study.id}/experiments/${experiment.id}`,
    addExposure: (data: object) => post(`/api/experiments/${experiment.id}/exposures`, data),
    exposures: async () =>
      (await (await page.request.get(`/api/studies/${study.id}`)).json()).experiment[0]
        .exposure_event,
  };
}

test("an exposure event is saved without what was removed from its card", async ({
  page,
}) => {
  await signIn(page);
  const experiment = await experimentOf(page, "Removed fields test");
  await page.goto(experiment.path);

  await page.getByRole("button", { name: "+ Add an exposure event" }).click();
  const event = page.getByRole("form", { name: "Exposure event 1" });
  await event.getByLabel("Select a chemical from your cabinet").selectOption({ index: 1 });

  // Notes that are removed are not kept behind the closed box.
  await event.getByRole("button", { name: "Add notes" }).click();
  await event.getByRole("textbox", { name: "Notes" }).fill("Not for the record");
  await event.getByRole("button", { name: "Remove notes" }).click();

  // What is asked of a repeated exposure goes when the regimen changes.
  await event.getByRole("radio", { name: "Repeated exposures" }).check();
  await event.getByRole("textbox", { name: "Number of exposures" }).fill("3");
  await event.getByRole("textbox", { name: "Duration per exposure" }).fill("2");
  await event.getByRole("textbox", { name: "Total duration of exposure" }).fill("24");
  await event.getByRole("radio", { name: "Continuous exposure" }).check();
  // The total duration is asked of both, and is kept.
  await expect(event.getByRole("textbox", { name: "Exposure duration" })).toHaveValue("24");
  await event.getByRole("button", { name: "Save exposure event" }).click();
  await folded(event);

  const [continuous] = await experiment.exposures();
  expect(continuous.comment ?? null).toBeNull();
  expect(continuous.regimen).toMatchObject({
    exposure_regimen_type: "continuous",
    total_exposure_duration: { numeric_value: 24, unit: "minute" },
  });
  expect(continuous.regimen.number_of_individual_exposure ?? null).toBeNull();
  expect(continuous.regimen.individual_exposure_duration ?? null).toBeNull();

  // A single dose has no duration, so a change of route takes that too.
  await page.reload();
  // The card's own toggle is its first; the info buttons inside open too.
  await event.locator("button[aria-expanded]").first().click();
  await event.getByRole("radio", { name: "via injection" }).check();
  await event.getByRole("button", { name: "Save exposure event" }).click();
  await folded(event);

  const [single] = await experiment.exposures();
  expect(single.regimen.exposure_regimen_type).toBe("single");
  expect(single.regimen.total_exposure_duration ?? null).toBeNull();
});

test("a number or a stage that cannot be read stops the save", async ({ page }) => {
  await signIn(page);
  const experiment = await experimentOf(page, "Unreadable values test");
  await experiment.addExposure({
    route: "aquatic_environment",
    regimen: { exposure_regimen_type: "continuous" },
    stressor: [
      { chemical_id: "CHEBI:41774", concentration: { numeric_value: 10, unit: "µM" } },
    ],
    exposure_start_stage: "ZFS:0000019",
  });
  await page.goto(experiment.path);

  const event = page.getByRole("form", { name: "Exposure event 1" });
  const save = event.getByRole("button", { name: "Save exposure event" });
  // The card's own toggle is its first; the info buttons inside open too.
  await event.locator("button[aria-expanded]").first().click();

  const concentration = event.getByRole("textbox", { name: "Substance concentration" });
  await concentration.fill("10x");
  await save.click();
  await expect(event.getByText("Enter a number, e.g. 10 or 2.5.")).toBeVisible();
  await expect(save).toBeVisible();
  await concentration.fill("12");

  const start = event.getByRole("textbox", { name: "Start stage" });
  await start.fill("soon");
  await save.click();
  await expect(event.getByText("Enter a number, e.g. 72.")).toBeVisible();
  await expect(save).toBeVisible();

  // Neither refusal replaced what was stored with nothing.
  expect(await experiment.exposures()).toMatchObject([
    {
      stressor: [{ concentration: { numeric_value: 10, unit: "µM" } }],
      exposure_start_stage: "ZFS:0000019",
    },
  ]);

  await start.fill("30");
  await save.click();
  await folded(event);
  expect(await experiment.exposures()).toMatchObject([
    {
      stressor: [{ concentration: { numeric_value: 12, unit: "µM" } }],
      // 30 hpf, as the stage it falls in.
      exposure_start_stage: "ZFS:0000030",
    },
  ]);
});

test("a save the form stops says so, and why", async ({ page }) => {
  await signIn(page);
  const experiment = await experimentOf(page, "Refused save test");
  await page.goto(experiment.path);

  await page.getByRole("button", { name: "+ Add an exposure event" }).click();
  const event = page.getByRole("form", { name: "Exposure event 1" });
  const save = event.getByRole("button", { name: "Save exposure event" });

  // A concentration with no chemical it is of: the chemical's panel says so.
  await event.getByRole("textbox", { name: "Substance concentration" }).fill("10");
  await save.click();
  await expect(event.getByText("Not saved. Some of what is entered needs fixing.")).toBeVisible();
  await expect(event.getByText("This is required.")).toBeVisible();
  expect(await experiment.exposures()).toHaveLength(0);

  await event.getByLabel("Select a chemical from your cabinet").selectOption({ index: 1 });
  await expect(event.getByText("Not saved. Some of what is entered needs fixing.")).toBeHidden();
  await save.click();
  await folded(event);
  expect(await experiment.exposures()).toHaveLength(1);
});

test("a folded section or card opens on a problem a save finds in it", async ({ page }) => {
  await signIn(page);
  const experiment = await experimentOf(page, "Folded problem test");
  await page.goto(experiment.path);

  // "Other" asks for a name, which is not given, and the card is folded away.
  await page.getByLabel("Vehicle used").selectOption("other_not_listed");
  const name = page.getByRole("textbox", { name: "Vehicle name" });
  await page.getByRole("button", { name: "Control 1" }).click();
  await page.getByRole("button", { name: "Collapse Control" }).click();
  await expect(name).toBeHidden();

  await page.getByRole("button", { name: "Save experiment" }).click();
  await expect(page.getByText("Not saved. Some of what is entered needs fixing.")).toBeVisible();
  await expect(name).toBeVisible();
  await expect(page.locator("#control").getByText("This is required.")).toBeVisible();

  await name.fill("Fish water");
  await page.getByRole("button", { name: "Save experiment" }).click();
  await expect(page.getByText("Saved.", { exact: true })).toBeVisible();
});

// A valid PNG, one red pixel: the server reads an upload's first bytes.
const PNG =
  "89504E470D0A1A0A0000000D4948445200000001000000010802000000907753DE" +
  "0000000C4944415408D76368F8FF1F0000040100017F3F8F180000000049454E44AE426082";

test("an observation and its image are saved beneath an exposure event, and reopened", async ({
  page,
}) => {
  await signIn(page);
  const groups = await (await page.request.get("/api/research-groups")).json();
  const post = async (path: string, data: object) =>
    (await page.request.post(path, { data })).json();
  const study = await post("/api/studies", {
    research_group: groups[0].id,
    status: "draft",
    nickname: "Observation test",
  });
  const experiment = await post(`/api/studies/${study.id}/experiments`, {
    standard_rearing_condition: true,
  });
  await post(`/api/experiments/${experiment.id}/exposures`, {
    route: "aquatic_environment",
    stressor: [{ chemical_id: "CHEBI:41774" }],
  });
  const stored = async () =>
    (await (await page.request.get(`/api/studies/${study.id}`)).json()).experiment[0]
      .exposure_event[0].phenotype_observation;

  await page.goto(
    `/research-groups/${groups[0].id}/studies/${study.id}/experiments/${experiment.id}`,
  );
  await expect(page.getByText("No observations of this exposure event yet.")).toBeVisible();

  // An observation is checked as the schema says, and as the guidelines ask.
  await page.getByRole("button", { name: "+ Add an observation" }).click();
  const observation = page.getByRole("group", { name: "Observation 1" });
  await observation.getByRole("textbox", { name: "Prevalence" }).fill("120");
  await observation.getByRole("radio", { name: "Moderate" }).check();
  await observation.getByRole("button", { name: "Save observation" }).click();
  await expect(observation.getByText("Enter 100 or less.")).toBeVisible();
  await expect(
    observation.getByText("Enter the stage the phenotype was seen at."),
  ).toBeVisible();

  await observation.getByRole("textbox", { name: "Prevalence" }).fill("80");
  await observation
    .getByRole("textbox", { name: "Fish stage at observation" })
    .fill("72");
  await observation.getByRole("button", { name: "Save observation" }).click();
  // Folded to a line once saved, named for when it was made.
  // The card's own toggle is its first; the info buttons inside open too.
  const toggle = observation.locator("button[aria-expanded]").first();
  await expect(toggle).toHaveText(/72 to 96 hpf/);
  await expect(observation.getByText("Observation 1 • 0 images")).toBeVisible();

  // An image is uploaded on its own, with what is said about it.
  await toggle.click();
  await page.getByRole("button", { name: "+ Add an image" }).click();
  const image = page.getByRole("form", { name: "Image 1" });
  // By its type: the upload box's info button is named "Upload image" too.
  const upload = image.locator('button[type="submit"]');
  await expect(upload).toHaveText("Upload image");
  await upload.click();
  await expect(image.getByText("Choose an image.")).toBeVisible();

  // Chosen as a dropped file is: made in the page and handed to the input.
  await image.locator('input[type="file"]').evaluate((input: HTMLInputElement, hex) => {
    const bytes = Uint8Array.from(hex.match(/../g)!, (byte) => parseInt(byte, 16));
    const transfer = new DataTransfer();
    transfer.items.add(new File([bytes], "fish.png", { type: "image/png" }));
    input.files = transfer.files;
    input.dispatchEvent(new Event("change", { bubbles: true }));
  }, PNG);
  await image.getByRole("textbox", { name: "Scale bar" }).fill("100");
  await image
    .getByRole("radiogroup", { name: "Scale bar unit" })
    .getByRole("radio", { name: "µm" })
    .check();
  await image.getByRole("textbox", { name: "Magnification" }).fill("40");
  await image.getByRole("radio", { name: "The whole fish" }).check();
  await upload.click();
  await expect(image.getByRole("button", { name: "Save image" })).toBeVisible();

  const [saved] = await stored();
  expect(saved).toMatchObject({
    // 72 hpf, as the stage it falls in.
    phenotype: [{ stage: "ZFS:0000035", prevalence: 80, severity: "moderate" }],
    image: [
      { scale_bar: "100 µm", magnification: "40X", image_scope: "whole_organism" },
    ],
  });
  const file = await page.request.get(`/api/images/${saved.image[0].id}`);
  expect(file.headers()["content-type"]).toBe("image/png");

  // Opened again, both hold what was saved, and each is changed on its own.
  await page.reload();
  await toggle.click();
  await expect(observation.getByRole("radio", { name: "Moderate" })).toBeChecked();
  await observation.getByRole("radio", { name: "Severe" }).check();
  await observation.getByRole("button", { name: "Save observation" }).click();
  await expect(observation.getByText("Changes not saved.")).toBeHidden();

  await expect(image.getByRole("textbox", { name: "Scale bar" })).toHaveValue("100");
  await image.getByRole("textbox", { name: "Scale bar" }).fill("250");
  await image.getByRole("button", { name: "Save image" }).click();
  await expect(image.getByText("Changes not saved.")).toBeHidden();

  const [changed] = await stored();
  expect(changed.phenotype[0]).toMatchObject({ severity: "severe", stage: "ZFS:0000035" });
  // Saving the observation left its image alone, and the image kept its file.
  expect(changed.image).toMatchObject([{ id: saved.image[0].id, scale_bar: "250 µm" }]);
});
