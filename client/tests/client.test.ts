import { afterEach, describe, expect, test, vi } from "vitest";

import { ApiError, send } from "@/api/client";
import { deleteExperiment, replaceExperiment } from "@/api/experiments";

const answer = (status: number, body: unknown) =>
  vi.stubGlobal(
    "fetch",
    vi.fn(async () => new Response(JSON.stringify(body), { status })),
  );

afterEach(() => vi.unstubAllGlobals());

const refusal = (sending: Promise<unknown>) =>
  sending.then(
    () => expect.unreachable("the request was not refused"),
    (error: unknown) => error as ApiError,
  );

describe("a refused request", () => {
  test("carries the server's sentence", async () => {
    answer(409, { detail: "That nickname is already used" });
    const error = await refusal(send("POST", "/studies", {}));

    expect(error).toBeInstanceOf(ApiError);
    expect(error).toMatchObject({ status: 409, message: "That nickname is already used", problems: [] });
  });

  test("carries each problem with a body, by where in the body it is", async () => {
    answer(422, {
      detail: [
        { loc: ["body", "treatment_groups", 1, "fish", "alleles", 0, "zygosity"], msg: "Field required" },
        { type: "schema_rule", msg: "Study: an unpublished study carries a nickname." },
      ],
    });
    const error = await refusal(send("PUT", "/experiments/1", {}));

    expect(error.problems).toEqual([
      { path: ["treatment_groups", 1, "fish", "alleles", 0, "zygosity"], message: "Field required" },
      { path: [], message: "Study: an unpublished study carries a nickname." },
    ]);
    // A rule about the body as a whole is the message.
    expect(error.message).toBe("Study: an unpublished study carries a nickname.");
  });

  test("carries a code with the ids it is about, and says what it means", async () => {
    answer(409, { detail: { code: "images_would_be_deleted", observation_ids: [301, 302] } });
    const error = await refusal(send("PUT", "/experiments/1", {}));

    expect(error.detail).toEqual({ code: "images_would_be_deleted", observation_ids: [301, 302] });
    expect(error.message).toBe("This would delete images. Remove the images first.");
  });

  test("falls back on the request for a code it does not know", async () => {
    answer(409, { detail: { code: "something_new" } });
    const error = await refusal(send("PUT", "/experiments/1", {}));

    expect(error.message).toBe("PUT /api/experiments/1 failed (409)");
  });
});

describe("an experiment", () => {
  const sent = () => vi.mocked(fetch).mock.calls[0]!;

  test("is replaced as of the version it was read at", async () => {
    answer(200, { id: 42, edit_version: 4, treatment_groups: [] });
    const stored = await replaceExperiment(42, 3, { treatment_groups: [] });

    const [url, init] = sent();
    expect(url).toBe("/api/experiments/42");
    expect(init).toMatchObject({ method: "PUT", body: '{"treatment_groups":[]}' });
    expect(init!.headers).toMatchObject({
      "Content-Type": "application/json",
      "If-Experiment-Version": "3",
    });
    expect(stored.edit_version).toBe(4);
  });

  test("is removed as of the version it was read at", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => new Response(null, { status: 204 })));
    await deleteExperiment(42, 3);

    expect(sent()[1]).toMatchObject({
      method: "DELETE",
      headers: { "If-Experiment-Version": "3" },
    });
  });
});
