/**
 * The experiment's page: an experiment entered whole and saved in one request,
 * opened again and changed, and what happens when a save cannot be made.
 *
 * Terms and chemicals named here are in server/tests/labels_fixture.
 */

import { expect, test, type Page } from "@playwright/test";

import {
  card,
  chooseImage,
  describeImage,
  holdBack,
  newStudy,
  pressSave,
  save,
  saveBar,
  signIn,
  toggle,
  uploadImage,
} from "./support";

const BPA = "CHEBI:33216";

const status = (page: Page) => saveBar(page).getByRole("status");

/** A group as the API takes one, with what the test says of it. */
const group = (said: object = {}) => ({ exposures: [], observations: [], ...said });

const AB = { background_zfin_id: "ZFIN:ZDB-GENO-960809-7", background_name: "AB" };

const dosed = (amount: number) => ({
  route: "aquatic_environment",
  regimen: { exposure_regimen_type: "continuous" },
  stressors: [{ chemical_id: BPA, concentration: { numeric_value: amount, unit: "µM" } }],
});

/** Every save of an experiment, or of something in one, that the page sends. */
const writes = (page: Page) => {
  const sent: string[] = [];
  page.on("request", (request) => {
    const { pathname } = new URL(request.url());
    // Names of chemicals are looked up with a POST, which stores nothing.
    if (request.method() !== "GET" && !pathname.startsWith("/api/chemicals/")) {
      sent.push(`${request.method()} ${pathname}`);
    }
  });
  return sent;
};

test.beforeEach(({ page }) => signIn(page));

test("a dose series with a control is entered and saved in one request", async ({ page }) => {
  const study = await newStudy(page, "Dose series");
  await page.goto(study.path);
  await page.getByRole("link", { name: "+ New experiment" }).click();
  await expect(page.getByRole("heading", { name: "New experiment" })).toBeVisible();
  await expect(status(page)).toHaveText("Not saved yet.");

  // The control first: each dose is compared with it before either is saved.
  await page.getByRole("radio", { name: "Negative control / untreated" }).click();
  await expect(card(page, "Control 1")).toBeVisible();

  for (const [i, dose] of ["1", "10", "100"].entries()) {
    if (i > 0) await page.getByRole("button", { name: "+ Add a treatment group" }).click();
    const treated = card(page, `Treatment group ${i + 1}`);
    await treated.getByLabel("Select a fish line from your tank").selectOption({ index: 1 });
    await treated.getByRole("button", { name: "+ Add an exposure event" }).click();
    await treated.getByLabel("Select a chemical from your cabinet").selectOption(BPA);
    await treated.getByRole("textbox", { name: "Substance concentration" }).fill(dose);
    await treated.getByRole("button", { name: "+ Add an observation" }).click();
    await treated.getByRole("textbox", { name: "Age at observation" }).fill("72");
    await treated.getByRole("checkbox", { name: /^Control 1/ }).check();
  }

  const last = card(card(page, "Treatment group 3"), "Observation 1");
  await expect(last.getByText("Save the experiment to add images.")).toBeVisible();
  await last.scrollIntoViewIfNeeded();
  const sent = writes(page);
  const stored = await save(page);

  // One request, for everything.
  expect(sent).toEqual([`POST /api/studies/${study.id}/experiments`]);
  const [control, ...treated] = [
    stored.treatment_groups[1],
    stored.treatment_groups[0],
    ...stored.treatment_groups.slice(2),
  ];
  expect(control).toMatchObject({ control_type: "negative_control", exposures: [] });
  expect(treated).toMatchObject(
    [1, 10, 100].map((dose) => ({
      control_type: null,
      fish: { background_name: "AB" },
      standard_rearing_condition: true,
      exposures: [
        {
          route: "aquatic_environment",
          stressors: [{ chemical_id: BPA, concentration: { numeric_value: dose, unit: "µM" } }],
        },
      ],
      observations: [
        {
          time: { numeric_value: 72, unit: "hour" },
          // The stage 72 hpf falls in.
          stage: "ZFS:0000035",
          controls: [control.id],
        },
      ],
    })),
  );

  // The page is now at the experiment's own address, and was not started again:
  // the card being worked on is open and in view, ready for its first image.
  await expect(page).toHaveURL(`${study.path}/experiments/${stored.id}`);
  await expect(toggle(last)).toHaveAttribute("aria-expanded", "true");
  await expect(last.getByRole("button", { name: "+ Add an image" })).toBeInViewport();

  // Opened again it says the same, with nothing to save.
  await page.reload();
  await expect(status(page)).toHaveText("Saved.");
  await expect(card(page, "Treatment group 3").getByText(/Bisphenol A 100 µM/i).first()).toBeVisible();

  // The study's page lists it, and changing who can see the study leaves it be.
  await page.getByRole("link", { name: "Dose series" }).click();
  const listed = page.locator("#experiments");
  await expect(listed.getByText("Experiment 1")).toBeVisible();
  await expect(listed.getByText("4 treatment groups")).toBeVisible();
  await page.getByLabel("Actions for Dose series").click();
  await page.getByRole("menuitem", { name: "Make public" }).click();
  await page.getByRole("dialog").getByRole("button", { name: "Make public" }).click();
  await expect(page.getByText("Public, visible to everyone")).toBeVisible();
  expect((await study.experiments())[0].treatment_groups).toHaveLength(4);
});

test("treatment groups are edited, added and removed in a saved experiment", async ({ page }) => {
  const study = await newStudy(page, "Changing groups");
  const experiment = await study.addExperiment({
    name: "Three doses",
    treatment_groups: [
      group({ id: -1, control_type: "negative_control", fish: AB }),
      ...[1, 10, 100].map((dose) =>
        group({
          fish: AB,
          standard_rearing_condition: true,
          exposures: [dosed(dose)],
          observations: [{ time: { numeric_value: 5, unit: "day" }, controls: [-1] }],
        }),
      ),
    ],
  });
  const before = (await experiment.read()).treatment_groups;
  const image = await uploadImage(page, before[3].observations[0].id);
  const sent = writes(page);

  await page.goto(experiment.path);
  await expect(status(page)).toHaveText("Saved.");

  // -- Edit one, remove one, and add one, all in one save.
  const first = card(page, "Treatment group 1");
  await first.getByRole("radio", { name: "Non-standard" }).check();
  await first.getByRole("textbox", { name: "Describe the conditions" }).fill("Kept in the dark");

  await card(page, "Treatment group 2")
    .getByRole("button", { name: "Remove treatment group 2", exact: true })
    .click();
  const dialog = page.getByRole("dialog");
  await expect(dialog.getByText("It is deleted when you save the experiment.", { exact: false })).toBeVisible();
  await dialog.getByRole("button", { name: "Remove" }).click();
  // The third is now the second, with what it held, and nothing is sent yet.
  await expect(card(page, "Treatment group 3")).toHaveCount(0);
  await expect(card(page, "Treatment group 2").getByText("AB • Bisphenol A 100 µM", { exact: false })).toBeVisible();
  expect(sent).toEqual([]);
  await expect(status(page)).toHaveText("Changes not saved.");

  await page.getByRole("button", { name: "+ Add a treatment group" }).click();
  const added = card(page, "Treatment group 3");
  await added.getByLabel("Select a fish line from your tank").selectOption({ index: 1 });
  await added.getByRole("button", { name: "+ Add an exposure event" }).click();
  await added.getByLabel("Select a chemical from your cabinet").selectOption(BPA);
  await added.getByRole("textbox", { name: "Substance concentration" }).fill("1000");

  const second = await save(page);
  expect(sent).toEqual([`PUT /api/experiments/${experiment.id}`]);
  expect(second).toMatchObject({ name: "Three doses", edit_version: 2 });
  const [control, edited, kept, made] = second.treatment_groups;
  expect(second.treatment_groups).toHaveLength(4);
  // What was not touched is as it was, ids, image and all.
  expect(control).toEqual(before[0]);
  expect(kept).toEqual({
    ...before[3],
    observations: [{ ...before[3].observations[0], images: [expect.objectContaining({ id: image })] }],
  });
  // What was edited is the same row, changed only where it was edited.
  expect(edited).toEqual({
    ...before[1],
    standard_rearing_condition: false,
    rearing_condition_comment: "Kept in the dark",
  });
  expect(before.map((each: { id: number }) => each.id)).not.toContain(made.id);

  // -- Straight on, without reading it again: the new group is edited by the
  // id it was given, compared with a control that is itself new, and the first
  // group is removed from above both.
  await added.getByRole("textbox", { name: "Substance concentration" }).fill("2000");
  await added.getByRole("button", { name: "+ Add an observation" }).click();
  await page.getByRole("button", { name: "+ Add another control" }).click();
  await page
    .getByRole("radiogroup", { name: "Which kind of control?" })
    .getByRole("radio", { name: "Vehicle control" })
    .click();
  await card(page, "Control 2").getByLabel("Vehicle of dilution").selectOption("dmso");
  await added.getByRole("checkbox", { name: /^Control 2/ }).check();
  await first.getByRole("button", { name: "Remove treatment group 1", exact: true }).click();
  await dialog.getByRole("button", { name: "Remove" }).click();

  const third = await save(page);
  expect(third.edit_version).toBe(3);
  expect(third.treatment_groups.map((each: { id: number }) => each.id)).toEqual([
    control.id,
    kept.id,
    made.id,
    expect.any(Number),
  ]);
  expect(third.treatment_groups[1]).toEqual(kept);
  expect(third.treatment_groups[2]).toMatchObject({
    exposures: [{ id: made.exposures[0].id, stressors: [{ concentration: { numeric_value: 2000 } }] }],
    observations: [{ controls: [third.treatment_groups[3].id] }],
  });
  expect(third.treatment_groups[3]).toMatchObject({
    control_type: "vehicle_control",
    exposures: [{ stressors: [], vehicles: [{ vehicle_type: "dmso" }] }],
  });

  // Read afresh, it is what the last save answered with, and the page agrees.
  expect(await experiment.read()).toEqual(third);
  await page.reload();
  await expect(status(page)).toHaveText("Saved.");
  await expect(card(page, "Treatment group 2").getByText(/Bisphenol A 2000 µM/i).first()).toBeVisible();
  await expect(card(page, "Control 2")).toBeVisible();
});

test("every treatment group can be removed, and one added again", async ({ page }) => {
  const study = await newStudy(page, "Emptied");
  const experiment = await study.addExperiment({ treatment_groups: [group({ fish: AB })] });
  await page.goto(experiment.path);

  await page.getByRole("button", { name: "Remove treatment group 1", exact: true }).click();
  await page.getByRole("dialog").getByRole("button", { name: "Remove" }).click();
  expect((await save(page)).treatment_groups).toEqual([]);

  // Opened with none, it is not given one.
  await page.reload();
  await expect(status(page)).toHaveText("Saved.");
  await expect(card(page, "Treatment group 1")).toHaveCount(0);
  await page.getByRole("button", { name: "+ Add a treatment group" }).click();
  expect((await save(page)).treatment_groups).toHaveLength(1);
});

test("a row takes nothing from one that was removed from its place", async ({ page }) => {
  const study = await newStudy(page, "In its place");
  const full = {
    standard_rearing_condition: false,
    rearing_condition_comment: "Kept in the dark",
    exposures: [
      {
        ...dosed(10),
        stressors: [{ chemical_id: BPA, manufacturer: "sigma_aldrich", comment: "Lot 4" }],
        vehicles: [{ vehicle_type: "dmso", manufacturer: "sigma_aldrich" }],
        additional_exposure_condition: "In glass",
        comment: "Two lost",
      },
    ],
    observations: [
      {
        time: { numeric_value: 5, unit: "day" },
        phenotypes: [{ phenotype_term_id: { term_uri: "ZP:0001609" }, severity: "mild" }],
        controls: [-1],
      },
    ],
  };
  const experiment = await study.addExperiment({
    treatment_groups: [
      group({ id: -1, control_type: "negative_control" }),
      full,
      group({ exposures: [{}], observations: [{}] }),
    ],
  });
  const [control, , bare] = (await experiment.read()).treatment_groups;
  await page.goto(experiment.path);
  const removeFirst = async () => {
    await page.getByRole("button", { name: "Remove treatment group 1", exact: true }).click();
    await page.getByRole("dialog").getByRole("button", { name: "Remove" }).click();
  };

  // One that moves up into it.
  await removeFirst();
  expect((await save(page)).treatment_groups).toEqual([control, bare]);

  // And one that is added there.
  await removeFirst();
  await page.getByRole("button", { name: "+ Add a treatment group" }).click();
  const added = card(page, "Treatment group 1");
  await added.getByRole("button", { name: "+ Add an exposure event" }).click();
  await added.getByRole("button", { name: "+ Add an observation" }).click();
  const [, made] = (await save(page)).treatment_groups;
  expect(made).toMatchObject({
    fish: null,
    standard_rearing_condition: true,
    rearing_condition_comment: null,
    exposures: [
      { stressors: [], vehicles: [], additional_exposure_condition: null, comment: null },
    ],
    observations: [{ time: null, stage: null, phenotypes: [], controls: [] }],
  });
});

test("observations stand beside exposures, and stay when one is removed", async ({ page }) => {
  const study = await newStudy(page, "Before and after");
  await page.goto(study.newExperiment);
  const treated = card(page, "Treatment group 1");
  const observe = async (n: number, age: string, unit: string) => {
    await treated.getByRole("button", { name: "+ Add an observation" }).click();
    const observation = card(treated, `Observation ${n}`);
    await observation.getByRole("combobox", { name: "Age at observation unit" }).selectOption(unit);
    await observation.getByRole("textbox", { name: "Age at observation" }).fill(age);
  };

  await observe(1, "12", "hour");
  for (const [n, from] of [[1, "24"], [2, "48"]] as const) {
    await treated.getByRole("button", { name: "+ Add an exposure event" }).click();
    const exposure = card(treated, `Exposure event ${n}`);
    await exposure.getByLabel("Select a chemical from your cabinet").selectOption(BPA);
    await exposure.getByRole("textbox", { name: "Start of exposure" }).fill(from);
  }
  await observe(2, "5", "day");
  // Beyond the last of ZFIN's stages there is none to give.
  await observe(3, "30", "year");

  // Not saved yet, so it goes without asking.
  await treated.getByRole("button", { name: "Remove exposure event 1" }).click();
  await expect(card(treated, "Exposure event 2")).toHaveCount(0);

  const [stored] = (await save(page)).treatment_groups;
  expect(stored.exposures).toMatchObject([
    { exposure_start_time: { numeric_value: 48, unit: "hour" }, exposure_start_stage: "ZFS:0000033" },
  ]);
  expect(stored.observations).toMatchObject([
    { time: { numeric_value: 12, unit: "hour" }, phenotypes: [] },
    { time: { numeric_value: 5, unit: "day" }, stage: "ZFS:0000037" },
    { time: { numeric_value: 30, unit: "year" }, stage: null },
  ]);

  // An age comes back as it was typed, in its own unit.
  await page.reload();
  const last = card(treated, "Observation 2");
  await toggle(last).click();
  await expect(last.getByRole("textbox", { name: "Age at observation" })).toHaveValue("5");
  await expect(last.getByRole("combobox", { name: "Age at observation unit" })).toHaveValue("day");
});

test("the stage shown beside an age is the one that is saved", async ({ page }) => {
  const study = await newStudy(page, "Stages");
  const experiment = await study.addExperiment({
    treatment_groups: [
      group({
        observations: [
          // Protruding-mouth, 72 to 96 hpf: without an age, and with one.
          { stage: "ZFS:0000035" },
          { stage: "ZFS:0000035", time: { numeric_value: 72, unit: "hour" } },
        ],
      }),
    ],
  });
  await page.goto(experiment.path);
  const alone = card(page, "Observation 1");
  const dated = card(page, "Observation 2");
  await toggle(alone).click();
  await toggle(dated).click();
  const ageOf = (of: typeof alone) => of.getByRole("textbox", { name: "Age at observation" });
  const unitOf = (of: typeof alone) =>
    of.getByRole("combobox", { name: "Age at observation unit" });
  const observations = async () => (await save(page)).treatment_groups[0].observations;

  // An age typed by mistake and deleted leaves a stage given without one.
  await ageOf(alone).fill("5");
  await expect(alone.getByText(/ZFS:0000035/)).toHaveCount(0);
  await ageOf(alone).fill("");
  await expect(alone.getByText(/ZFS:0000035.*72 to 96 hpf/)).toBeVisible();
  // One past the last stage has none, and none is shown.
  await ageOf(dated).fill("3");
  await unitOf(dated).selectOption("year");
  await expect(dated.getByText(/ZFS:/)).toHaveCount(0);
  expect(await observations()).toMatchObject([
    { time: null, stage: "ZFS:0000035" },
    { time: { numeric_value: 3, unit: "year" }, stage: null },
  ]);

  // Clearing an age clears the stage it gave.
  await unitOf(dated).selectOption("hour");
  await ageOf(dated).fill("72");
  await expect(dated.getByText(/ZFS:0000035/)).toBeVisible();
  await ageOf(dated).fill("");
  await expect(dated.getByText(/ZFS:/)).toHaveCount(0);
  expect((await observations())[1]).toMatchObject({ time: null, stage: null });
});

test("an age typed before the stages arrive is given its stage when they do", async ({ page }) => {
  const study = await newStudy(page, "Slow stages");
  const experiment = await study.addExperiment({
    treatment_groups: [group({ observations: [{}] })],
  });
  const read = await holdBack(page, "GET", /\/api\/zfin\/stages$/);
  await page.goto(experiment.path);
  const observation = card(page, "Observation 1");
  await toggle(observation).click();
  await observation.getByRole("textbox", { name: "Age at observation" }).fill("72");
  await read.sent;
  await expect(observation.getByText(/ZFS:/)).toHaveCount(0);
  read.release();
  await expect(observation.getByText(/ZFS:0000035/)).toBeVisible();
  expect((await save(page)).treatment_groups[0].observations[0].stage).toBe("ZFS:0000035");
});

test("a double click saves once", async ({ page }) => {
  const study = await newStudy(page, "Twice");
  await page.goto(study.newExperiment);
  await card(page, "Treatment group 1")
    .getByRole("button", { name: "+ Add an observation" })
    .click();
  const sent = writes(page);
  await page.getByRole("button", { name: "Save experiment" }).dblclick();
  await expect(status(page)).toHaveText("Saved.");
  const experiments = `/api/studies/${study.id}/experiments`;
  expect(sent.filter((each) => each === `POST ${experiments}`)).toHaveLength(1);
  expect(await study.experiments()).toHaveLength(1);

  // An image too.
  const observation = card(page, "Observation 1");
  await observation.getByRole("button", { name: "+ Add an image" }).click();
  const image = observation.getByRole("form", { name: "Image 1" });
  await chooseImage(image);
  await image.locator('button[type="submit"]').dblclick();
  await expect(image.getByRole("button", { name: "Save image" })).toBeVisible();
  await expect(observation.getByText("1 image", { exact: true })).toBeVisible();
  expect(sent.filter((each) => each.endsWith("/images"))).toHaveLength(1);
});

test("a save keeps what is folded away, and what the page has no field for", async ({ page }) => {
  const study = await newStudy(page, "Folding");
  const experiment = await study.addExperiment({
    treatment_groups: [
      group({
        fish: { ...AB, line_description: "From the 2019 stock" },
        standard_rearing_condition: false,
        rearing_condition_comment: "Kept in the dark",
        exposures: [
          {
            ...dosed(10),
            stressors: [
              { chemical_id: BPA, synonyms: ["BPA"], cas_id: "80-05-7", comment: "Lot 4" },
              { chemical_id: "CHEBI:15367", concentration: { numeric_value: 3, unit: "nM" } },
            ],
            vehicles: [{ vehicle_type: "other_not_listed", unrecognized_chemical_name: "Fish water" }],
            exposure_type: { term_uri: "ECTO:9000057" },
            // A stage alone, with no age.
            exposure_start_stage: "ZFS:0000019",
          },
        ],
        observations: [
          { stage: "ZFS:0000035", phenotypes: [{ phenotype_term_id: { term_uri: "ZP:0001609" } }] },
          {},
        ],
      }),
    ],
  });
  const before = await experiment.read();

  await page.goto(experiment.path);
  const treated = card(page, "Treatment group 1");
  // No age is made up for a stage: the card shows the hours it covers.
  await expect(toggle(card(treated, "Observation 1"))).toHaveText(
    /72 to 96 hpf • abnormal head morphology/,
  );
  // Both substances are there to be changed.
  const exposure = card(treated, "Exposure event 1");
  await toggle(exposure).click();
  await expect(card(exposure, "Substance 2").getByRole("radio", { name: "nM" })).toBeChecked();
  await toggle(exposure).click();
  await toggle(treated).click();
  await page.getByRole("button", { name: "Collapse Treatment Groups" }).click();

  await page.getByRole("textbox", { name: "Experiment name" }).fill("Renamed");
  const stored = await save(page);
  expect(stored).toEqual({ ...before, name: "Renamed", edit_version: 2 });
});

test("what is removed from a card is not saved", async ({ page }) => {
  const study = await newStudy(page, "Removed fields");
  const experiment = await study.addExperiment({
    treatment_groups: [group({ exposures: [dosed(10)] })],
  });
  await page.goto(experiment.path);
  const event = card(page, "Exposure event 1");
  await toggle(event).click();

  // Notes that are removed are not kept behind the closed box.
  await event.getByRole("button", { name: "Add notes" }).click();
  await event.getByRole("textbox", { name: "Notes" }).fill("Not for the record");
  await event.getByRole("button", { name: "Remove notes" }).click();

  // Nor the name of a supplier that is then chosen from the list.
  const supplier = event.getByLabel("Chemical supplier of the test substance");
  await supplier.selectOption("other_not_listed");
  await event.getByRole("textbox", { name: "Supplier name" }).fill("A friend");
  await supplier.selectOption("sigma_aldrich");

  // What is asked of a repeated exposure goes when the regimen changes.
  await event.getByRole("radio", { name: "Repeated exposures" }).check();
  await event.getByRole("textbox", { name: "Number of exposures" }).fill("3");
  await event.getByRole("textbox", { name: "Duration per exposure" }).fill("2");
  await event.getByRole("textbox", { name: "Total duration of exposure" }).fill("24");
  await event.getByRole("radio", { name: "Continuous exposure" }).check();
  // The total duration is asked of both, and is kept.
  await expect(event.getByRole("textbox", { name: "Exposure duration" })).toHaveValue("24");

  const exposureOf = (stored: { treatment_groups: { exposures: object[] }[] }) =>
    stored.treatment_groups[0]!.exposures[0];
  expect(exposureOf(await save(page))).toMatchObject({
    comment: null,
    stressors: [{ manufacturer: "sigma_aldrich", unrecognized_manufacturer_name: null }],
    regimen: {
      exposure_regimen_type: "continuous",
      total_exposure_duration: { numeric_value: 24, unit: "minute" },
      number_of_individual_exposure: null,
      individual_exposure_duration: null,
    },
  });

  // A single dose has no duration, so a change of route takes that too.
  await event.getByRole("radio", { name: "via injection" }).check();
  expect(exposureOf(await save(page))).toMatchObject({
    regimen: { exposure_regimen_type: "single", total_exposure_duration: null },
  });
});

test("a problem anywhere stops the whole save, and is opened and shown", async ({ page }) => {
  const study = await newStudy(page, "Stopped");
  const experiment = await study.addExperiment({
    treatment_groups: [
      group({ fish: AB }),
      group({ exposures: [{ ...dosed(10), exposure_start_time: { numeric_value: 6, unit: "hour" } }] }),
    ],
  });
  const before = await experiment.read();
  await page.goto(experiment.path);
  await page.getByRole("textbox", { name: "Experiment name" }).fill("Kept until it can be saved");

  // A vehicle that is never named, folded away with everything above it.
  const last = card(page, "Treatment group 2");
  await toggle(last).click();
  const event = card(last, "Exposure event 1");
  await toggle(event).click();
  const concentration = event.getByRole("textbox", { name: "Substance concentration" });
  const end = event.getByRole("textbox", { name: "End of exposure" });
  const vehicle = event.getByLabel("Vehicle of dilution");
  await event.getByRole("button", { name: "+ Add a vehicle" }).click();
  await event.getByRole("textbox", { name: "Vehicle concentration" }).fill("0.1");
  await toggle(event).click();
  await toggle(last).click();
  await page.getByRole("button", { name: "Collapse Treatment Groups" }).click();
  await expect(vehicle).toBeHidden();

  const sent = writes(page);
  await page.getByRole("button", { name: "Save experiment" }).click();
  await expect(status(page)).toHaveText("Not saved. Some of what is entered needs fixing.");
  await expect(event.getByText("This is required.")).toBeVisible();
  await expect(vehicle).toBeFocused();

  // Nor is it saved with a number that cannot be read, or an end before the start.
  await concentration.fill("10x");
  await end.fill("2");
  await page.getByRole("button", { name: "Save experiment" }).click();
  await expect(event.getByText("Enter a number, e.g. 10 or 2.5.")).toBeVisible();
  await expect(event.getByText("Must not be before the start.")).toBeVisible();
  await expect(concentration).toBeFocused();
  expect(sent).toEqual([]);
  expect(await experiment.read()).toEqual(before);

  // Fixed one at a time: the cards stay open, and one save takes everything.
  await concentration.fill("12");
  await vehicle.selectOption("dmso");
  await end.fill("1");
  await event.getByRole("combobox", { name: "End of exposure unit" }).selectOption("day");
  await expect(end).toBeVisible();
  const stored = await save(page);
  expect(stored).toMatchObject({
    name: "Kept until it can be saved",
    treatment_groups: [
      { id: before.treatment_groups[0].id },
      {
        exposures: [
          {
            stressors: [{ concentration: { numeric_value: 12, unit: "µM" } }],
            vehicles: [{ vehicle_type: "dmso", concentration: { numeric_value: 0.1, unit: "%" } }],
            exposure_end_time: { numeric_value: 1, unit: "day" },
          },
        ],
      },
    ],
  });
});

test("a problem only the server can find is shown in its card", async ({ page }) => {
  const study = await newStudy(page, "Refused");
  const experiment = await study.addExperiment({ treatment_groups: [group({ exposures: [dosed(10)] })] });
  await page.goto(experiment.path);
  const event = card(page, "Exposure event 1");
  // Folded, and refused for a chemical the server does not know.
  await page.route("**/api/experiments/*", (route) =>
    route.request().method() === "PUT"
      ? route.continue({
          postData: route.request().postData()!.replace(BPA, "CHEBI:9999999"),
        })
      : route.continue(),
  );
  // Its first substance is blank and not sent, so the one refused is the
  // server's first and the card's second.
  await toggle(event).click();
  await event.getByRole("button", { name: "+ Add a substance" }).click();
  const [first, second] = [card(event, "Substance 1"), card(event, "Substance 2")];
  await first.getByRole("button", { name: "Change" }).click();
  await first.getByRole("textbox", { name: "Substance concentration" }).fill("");
  await second.getByLabel("Select a chemical from your cabinet").selectOption(BPA);
  await toggle(event).click();
  expect((await pressSave(page)).status()).toBe(422);
  await expect(toggle(event)).toHaveAttribute("aria-expanded", "true");
  await expect(second.getByText(/CHEBI:9999999/)).toBeVisible();
  await expect(first.getByText(/CHEBI:9999999/)).toHaveCount(0);
  await expect(status(page)).toHaveText("Some fields need attention.");

  await page.unroute("**/api/experiments/*");
  expect((await save(page)).treatment_groups[0].exposures[0].stressors).toHaveLength(1);
});

test("a save over someone else's is refused, and nothing entered is lost", async ({ page }) => {
  const study = await newStudy(page, "Two editors");
  const experiment = await study.addExperiment({ treatment_groups: [group({ fish: AB })] });
  await page.goto(experiment.path);
  const name = page.getByRole("textbox", { name: "Experiment name" });
  await name.fill("Mine");

  const { treatment_groups } = await experiment.read();
  const [{ id }] = treatment_groups;
  await experiment.replace({ name: "Theirs", treatment_groups: [group({ id })] });
  // The page reads the experiment again after an image is saved. What it
  // reads does not become what its next save is made from.
  const refused = await pressSave(page);
  expect(refused.status()).toBe(412);
  await expect(status(page)).toContainText("Someone else has saved this experiment");
  await expect(name).toHaveValue("Mine");
  expect((await pressSave(page)).status()).toBe(412);
  expect((await experiment.read()).name).toBe("Theirs");

  // Reloading is asked about, since it drops what was entered.
  await page.getByRole("button", { name: "Reload" }).click();
  const dialog = page.getByRole("dialog");
  await dialog.getByRole("button", { name: "Cancel" }).click();
  await expect(name).toHaveValue("Mine");
  await page.getByRole("button", { name: "Reload" }).click();
  await dialog.getByRole("button", { name: "Discard changes" }).click();
  await expect(name).toHaveValue("Theirs");
  await name.fill("Both");
  expect(await save(page)).toMatchObject({ name: "Both", edit_version: 3 });
});

test("an experiment saved since its removal was asked about is asked about again", async ({
  page,
}) => {
  const study = await newStudy(page, "Removing");
  const experiment = await study.addExperiment({ name: "Doomed", treatment_groups: [group()] });
  await page.goto(study.path);
  await page.getByLabel("Actions for Doomed").click();
  await page.getByRole("menuitem", { name: "Remove" }).click();
  const dialog = page.getByRole("dialog");
  await expect(dialog.getByText(/1 treatment group, 0 observations and 0 images/)).toBeVisible();

  await experiment.replace({ treatment_groups: [group(), group({ observations: [{}] })] });
  await dialog.getByRole("button", { name: "Remove" }).click();
  await expect(dialog.getByRole("alert")).toContainText("It has been saved since");
  await expect(dialog.getByText(/2 treatment groups, 1 observation and 0 images/)).toBeVisible();
  expect(await study.experiments()).toHaveLength(1);

  await dialog.getByRole("button", { name: "Remove" }).click();
  await expect(dialog).toBeHidden();
  expect(await study.experiments()).toHaveLength(0);
});

test("a control that something is compared with is not removed from under it", async ({ page }) => {
  const study = await newStudy(page, "Compared");
  const experiment = await study.addExperiment({
    treatment_groups: [
      group({ id: -1, control_type: "negative_control" }),
      group({ observations: [{ controls: [-1] }] }),
    ],
  });
  await page.goto(experiment.path);
  const remove = page.getByRole("button", { name: "Remove control 1", exact: true });
  await remove.click();
  const dialog = page.getByRole("dialog");
  await expect(dialog.getByText(/Observation 1 of Treatment group 1 is compared with/)).toBeVisible();
  await dialog.getByRole("button", { name: "Close" }).click();

  const observation = card(card(page, "Treatment group 1"), "Observation 1");
  await toggle(observation).click();
  await observation.getByRole("checkbox", { name: /^Control 1/ }).uncheck();
  await remove.click();
  await dialog.getByRole("button", { name: "Remove" }).click();
  expect((await save(page)).treatment_groups).toMatchObject([{ observations: [{ controls: [] }] }]);
});

test("an image is uploaded, changed and removed apart from the experiment", async ({ page }) => {
  const study = await newStudy(page, "Images");
  const experiment = await study.addExperiment({
    treatment_groups: [group({ fish: AB }), group({ observations: [{}] })],
  });
  const imagesOf = async () =>
    (await experiment.read()).treatment_groups.at(-1).observations[0].images;
  await page.goto(experiment.path);

  await toggle(card(page, "Treatment group 2")).click();
  const observation = page.getByRole("group", { name: "Observation 1", exact: true });
  await toggle(observation).click();
  await observation.getByRole("button", { name: "+ Add an image" }).click();
  const image = page.getByRole("form", { name: "Image 1" });
  // By its type: the upload box's info button is named "Upload image" too.
  const upload = image.locator('button[type="submit"]');
  await upload.click();
  await expect(image.getByText("Choose an image.")).toBeVisible();
  await chooseImage(image);
  await image.getByRole("textbox", { name: "Scale bar" }).fill("100");
  await image
    .getByRole("radiogroup", { name: "Scale bar unit" })
    .getByRole("radio", { name: "µm" })
    .check();

  // Neither a save of the experiment nor the removal of a group above it
  // takes the file that was chosen.
  await observation.getByRole("textbox", { name: "Age at observation" }).fill("72");
  await page.getByRole("button", { name: "Remove treatment group 1", exact: true }).click();
  await page.getByRole("dialog").getByRole("button", { name: "Remove" }).click();
  await save(page);
  expect(await imagesOf()).toEqual([]);
  await expect(image.getByRole("button", { name: "Replace image" })).toBeVisible();

  // Nor does an upload take what is entered in the experiment, or move the
  // version its next save is made from.
  const name = page.getByRole("textbox", { name: "Experiment name" });
  await name.fill("Entered meanwhile");
  await upload.click();
  await expect(image.getByRole("button", { name: "Save image" })).toBeVisible();
  await expect(toggle(observation)).toContainText("72 hpf");
  await expect(observation.getByText("Observation 1 • 1 image")).toBeVisible();
  await expect(name).toHaveValue("Entered meanwhile");
  const [uploaded] = await imagesOf();
  expect(uploaded).toMatchObject({ scale_bar: "100 µm" });
  const file = await page.request.get(`/api/images/${uploaded.id}`);
  expect(file.headers()["content-type"]).toBe("image/png");

  await image.getByRole("textbox", { name: "Scale bar" }).fill("250");
  await image.getByRole("button", { name: "Save image" }).click();
  await expect(image.getByRole("status")).toHaveText("Saved.");
  expect(await save(page)).toMatchObject({ name: "Entered meanwhile", edit_version: 3 });
  expect(await imagesOf()).toMatchObject([{ id: uploaded.id, scale_bar: "250 µm" }]);

  // Its observation and group stay while it is there.
  const dialog = page.getByRole("dialog");
  await page.getByRole("button", { name: "Remove treatment group 1", exact: true }).click();
  await expect(dialog.getByText(/Remove the images first/)).toBeVisible();
  await dialog.getByRole("button", { name: "Close" }).click();
  await observation.getByRole("button", { name: "Remove observation 1" }).click();
  await expect(dialog.getByText("It has 1 image. Remove it first.")).toBeVisible();
  await dialog.getByRole("button", { name: "Close" }).click();

  await image.getByRole("button", { name: "Remove" }).click();
  await dialog.getByRole("button", { name: "Remove" }).click();
  await expect(image).toHaveCount(0);
  await observation.getByRole("button", { name: "Remove observation 1" }).click();
  await dialog.getByRole("button", { name: "Remove" }).click();
  expect((await save(page)).treatment_groups).toMatchObject([{ observations: [] }]);
});

test("an image's card keeps what someone else has since said of it", async ({ page }) => {
  const study = await newStudy(page, "Described twice");
  const experiment = await study.addExperiment({
    treatment_groups: [
      group({ id: -1, control_type: "negative_control", observations: [{}, {}] }),
      group({ observations: [{ controls: [-1] }] }),
    ],
  });
  const [control, treated] = (await experiment.read()).treatment_groups;
  const one = await uploadImage(page, control.observations[0].id);
  const other = await uploadImage(page, control.observations[1].id);
  const id = await uploadImage(page, treated.observations[0].id);
  const stored = async () =>
    (await experiment.read()).treatment_groups[1].observations[0].images[0];
  await describeImage(page, id, { scale_bar: "100 µm", control_images: [one] });

  await page.goto(experiment.path);
  const observation = card(card(page, "Treatment group 1"), "Observation 1");
  await toggle(observation).click();
  const image = observation.getByRole("form", { name: "Image 1" });
  const scaleBar = image.getByRole("textbox", { name: "Scale bar", exact: true });
  const magnification = image.getByRole("textbox", { name: "Magnification" });
  await expect(scaleBar).toHaveValue("100");
  await magnification.fill("40");

  // The experiment's save reads the change, and the card shows it beside
  // what is typed there.
  await describeImage(page, id, { scale_bar: "200 mm", control_images: [other] });
  await page.getByRole("textbox", { name: "Experiment name" }).fill("Saved between");
  await save(page);
  await expect(scaleBar).toHaveValue("200");
  await expect(image.getByRole("radio", { name: "mm", exact: true })).toBeChecked();
  await expect(magnification).toHaveValue("40");
  await expect(image.getByRole("status")).toHaveText("Changes not saved.");

  // And a change the page has not read is kept as well.
  await describeImage(page, id, { scale_bar: "200 mm", resolution: "300 dpi", control_images: [one] });
  await image.getByRole("button", { name: "Save image" }).click();
  await expect(image.getByRole("status")).toHaveText("Saved.");
  expect(await stored()).toMatchObject({
    scale_bar: "200 mm",
    magnification: "40X",
    resolution: "300 dpi",
    control_images: [one],
  });
  await expect(image.getByRole("textbox", { name: "Resolution", exact: true })).toHaveValue("300");
});

test("an image not uploaded yet is asked about, and held still as it is sent", async ({ page }) => {
  const study = await newStudy(page, "Not uploaded");
  const experiment = await study.addExperiment({ treatment_groups: [group({ observations: [{}] })] });
  await page.goto(experiment.path);
  const observation = page.getByRole("group", { name: "Observation 1", exact: true });
  await toggle(observation).click();
  const image = observation.getByRole("form", { name: "Image 1" });
  const remove = image.getByRole("button", { name: "Remove", exact: true }).first();
  const dialog = page.getByRole("dialog");
  const add = observation.getByRole("button", { name: "+ Add an image" });

  // One with nothing in it goes at once.
  await add.click();
  await remove.click();
  await expect(image).toHaveCount(0);

  // A description alone is enough to ask about.
  await add.click();
  const magnification = image.getByRole("textbox", { name: "Magnification" });
  await magnification.fill("40");
  await page.getByRole("link", { name: "Not uploaded" }).click();
  await dialog.getByRole("button", { name: "Cancel" }).click();
  await remove.click();
  await dialog.getByRole("button", { name: "Cancel" }).click();
  await expect(magnification).toHaveValue("40");

  await chooseImage(image);
  const upload = await holdBack(page, "POST", /\/api\/observations\/\d+\/images$/);
  await image.locator('button[type="submit"]').click();
  await upload.sent;
  await expect(image.locator(".image-entry")).toHaveAttribute("inert");
  upload.release();
  await expect(image.getByRole("button", { name: "Save image" })).toBeVisible();
  await expect(magnification).toHaveValue("40");
});

test("a reload that is cancelled leaves the form alone", async ({ page }) => {
  const study = await newStudy(page, "Cancelled");
  const experiment = await study.addExperiment({ treatment_groups: [group({ fish: AB })] });
  await page.goto(experiment.path);
  const name = page.getByRole("textbox", { name: "Experiment name" });
  await name.fill("Mine");
  await experiment.replace({ name: "Theirs", treatment_groups: [] });
  expect((await pressSave(page)).status()).toBe(412);

  const read = await holdBack(page, "GET", /\/api\/experiments\/\d+$/);
  const dialog = page.getByRole("dialog");
  await page.getByRole("button", { name: "Reload" }).click();
  await dialog.getByRole("button", { name: "Discard changes" }).click();
  await read.sent;
  await dialog.getByRole("button", { name: "Cancel" }).click();
  await name.fill("Mine, and more");
  const answered = page.waitForResponse(/\/api\/experiments\/\d+$/);
  read.release();
  await (await answered).finished();
  // Long enough for the page to have taken the answer, if it were going to.
  await page.waitForTimeout(300);
  await expect(name).toHaveValue("Mine, and more");
  await expect(card(page, "Treatment group 1")).toBeVisible();

  await page.getByRole("button", { name: "Reload" }).click();
  await dialog.getByRole("button", { name: "Discard changes" }).click();
  await expect(name).toHaveValue("Theirs");
});

test("a save that would delete an image uploaded meanwhile is refused", async ({ page }) => {
  const study = await newStudy(page, "Raced");
  const experiment = await study.addExperiment({
    treatment_groups: [group({ observations: [{}, {}] })],
  });
  await page.goto(experiment.path);
  await page.getByRole("button", { name: "Remove observation 2" }).click();
  await page.getByRole("dialog").getByRole("button", { name: "Remove" }).click();

  const { observations } = (await experiment.read()).treatment_groups[0];
  await uploadImage(page, observations[1].id);
  expect((await pressSave(page)).status()).toBe(409);
  await expect(status(page)).toContainText(
    "An image was added to Observation 2 of Treatment group 1",
  );
  expect((await experiment.read()).treatment_groups[0].observations).toHaveLength(2);

  await page.getByRole("button", { name: "Reload" }).click();
  await page.getByRole("dialog").getByRole("button", { name: "Discard changes" }).click();
  await expect(page.getByText("Observation 2 • 1 image").or(page.getByText("1 image"))).toBeVisible();
});

test("leaving with changes not saved is asked about", async ({ page }) => {
  const study = await newStudy(page, "Leaving");
  await page.goto(study.newExperiment);
  // Nothing entered, nothing to ask.
  await page.getByRole("link", { name: "Leaving" }).click();
  await expect(page).toHaveURL(study.path);

  await page.getByRole("link", { name: "+ New experiment" }).click();
  await page.getByRole("textbox", { name: "Experiment name" }).fill("Half done");
  await page.getByRole("link", { name: "Leaving" }).click();
  const dialog = page.getByRole("dialog");
  await dialog.getByRole("button", { name: "Cancel" }).click();
  await expect(page).toHaveURL(study.newExperiment);
  // From the sidebar too.
  await page.locator('#root a[href="/my-submissions"]').click();
  await dialog.getByRole("button", { name: "Cancel" }).click();
  await expect(page.getByRole("textbox", { name: "Experiment name" })).toHaveValue("Half done");
  await page.getByRole("link", { name: "Leaving" }).click();
  await dialog.getByRole("button", { name: "Discard changes" }).click();
  await expect(page).toHaveURL(study.path);
});
