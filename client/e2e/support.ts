/** What the browser tests share: signing in, and the records they start from. */

import { expect, type Locator, type Page, type Response } from "@playwright/test";

/** The group the seed gives the development identity. */
export const GROUP = "Zebrafish Toxicology Lab";

export async function signIn(page: Page) {
  await page.goto("/login");
  await page.getByRole("button", { name: "Sign in as Josiah Carberry" }).click();
  await expect(page).toHaveURL(/\/my-submissions$/);
}

/**
 * A private study made for one test, with the calls that set up and read back
 * its experiments. Each test makes its own, so none depends on another's.
 */
export async function newStudy(page: Page, nickname: string) {
  const groups = await (await page.request.get("/api/research-groups")).json();
  const made = await page.request.post("/api/studies", {
    data: { research_group: groups[0].id, status: "draft", nickname },
  });
  expect(made.status()).toBe(201);
  const study = await made.json();
  const path = `/research-groups/${groups[0].id}/studies/${study.id}`;

  return {
    id: study.id as number,
    path,
    newExperiment: `${path}/experiments/new`,
    /** Its experiments, as its own page reads them. */
    experiments: async () =>
      (await (await page.request.get(`/api/studies/${study.id}`)).json()).experiments,
    addExperiment: async (data: object) => {
      const saved = await page.request.post(`/api/studies/${study.id}/experiments`, { data });
      expect(saved.status(), await saved.text()).toBe(201);
      const { id } = await saved.json();
      return {
        id: id as number,
        path: `${path}/experiments/${id}`,
        read: async () => (await page.request.get(`/api/experiments/${id}`)).json(),
        /** Replaces it as another editor would, from the version it has now. */
        replace: async (data: object) => {
          const { edit_version } = await (await page.request.get(`/api/experiments/${id}`)).json();
          const replaced = await page.request.put(`/api/experiments/${id}`, {
            data,
            headers: { "If-Experiment-Version": String(edit_version) },
          });
          expect(replaced.status(), await replaced.text()).toBe(200);
          return replaced.json();
        },
      };
    },
  };
}

/** A card of the experiment's page, by what it is called. */
export const card = (within: Page | Locator, name: string) =>
  within.getByRole("group", { name, exact: true });

/** The button that folds a card. It is the card's first; info buttons open too. */
export const toggle = (of: Locator) => of.locator("button[aria-expanded]").first();

const isSave = (response: Response) =>
  /\/api\/(studies\/\d+\/)?experiments(\/\d+)?$/.test(new URL(response.url()).pathname) &&
  ["POST", "PUT"].includes(response.request().method());

/** Presses Save and answers with what the server said, whatever it was. */
export async function pressSave(page: Page) {
  const answered = page.waitForResponse(isSave);
  await page.getByRole("button", { name: "Save experiment" }).click();
  return answered;
}

/** Saves the experiment, which has to be accepted, and answers with it as stored. */
export async function save(page: Page) {
  const response = await pressSave(page);
  expect(response.ok(), await response.text()).toBe(true);
  await expect(saveBar(page).getByRole("status")).toHaveText("Saved.");
  return response.json();
}

export const saveBar = (page: Page) => page.getByRole("form", { name: "Experiment" });

// A valid PNG, one red pixel: the server reads an upload's first bytes.
const PNG =
  "89504E470D0A1A0A0000000D4948445200000001000000010802000000907753DE" +
  "0000000C4944415408D76368F8FF1F0000040100017F3F8F180000000049454E44AE426082";

/** Uploads an image to an observation without using the form, as someone else might. */
export async function uploadImage(page: Page, observationId: number): Promise<number> {
  return page.evaluate(
    async ([id, hex]) => {
      const bytes = Uint8Array.from(hex.match(/../g)!, (byte) => parseInt(byte, 16));
      const form = new FormData();
      form.set("file", new File([bytes], "fish.png", { type: "image/png" }));
      const uploaded = await fetch(`/api/observations/${id}/images`, {
        method: "POST",
        body: form,
      });
      if (!uploaded.ok) throw new Error(await uploaded.text());
      return (await uploaded.json()).id;
    },
    [String(observationId), PNG] as const,
  );
}

/** Replaces what is said about an image without using the form. */
export async function describeImage(page: Page, imageId: number, data: object) {
  const replaced = await page.request.put(`/api/images/${imageId}`, { data });
  expect(replaced.status(), await replaced.text()).toBe(200);
}

/**
 * Holds back one request until it is let go, as a slow server would. `sent`
 * answers once the page has made it.
 */
export async function holdBack(page: Page, method: string, path: RegExp) {
  let release = () => {};
  let arrive = () => {};
  const released = new Promise<void>((resolve) => (release = resolve));
  const sent = new Promise<void>((resolve) => (arrive = resolve));
  await page.route(path, async (route) => {
    if (route.request().method() === method) {
      arrive();
      await released;
    }
    await route.continue();
  });
  return { sent, release };
}

/** Chooses a file in an image's card, as one dropped on it is chosen. */
export const chooseImage = (image: Locator) =>
  image.locator('input[type="file"]').evaluate((input: HTMLInputElement, hex) => {
    const bytes = Uint8Array.from(hex.match(/../g)!, (byte) => parseInt(byte, 16));
    const transfer = new DataTransfer();
    transfer.items.add(new File([bytes], "fish.png", { type: "image/png" }));
    input.files = transfer.files;
    input.dispatchEvent(new Event("change", { bubbles: true }));
  }, PNG);
