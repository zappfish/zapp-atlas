import type { ResolverOptions } from "react-hook-form";
import { describe, expect, test } from "vitest";

import { bodyResolver, showProblems } from "@/problems";

const options = {} as ResolverOptions<Record<string, unknown>>;

describe("bodyResolver", () => {
  test("passes values that make a body the schema accepts", async () => {
    const values = { research_group: 1, status: "draft", nickname: "BPA pilot" };
    const result = await bodyResolver("Study")(values, undefined, options);

    expect(result).toEqual({ values, errors: {} });
  });

  test("puts a missing required field's problem on that field", async () => {
    // With no publication, a study must have a nickname.
    const values = { research_group: 1, status: "draft", nickname: "" };
    const { errors } = await bodyResolver("Study")(values, undefined, options);

    expect(errors.nickname).toMatchObject({ type: "schema", message: "This is required." });
  });

  test("puts a nested problem on the nested field, by the form's own name for it", async () => {
    const values = { stressors: [{ chemical_id: "CHEBI:16236", concentration: { numeric_value: -1 } }] };
    const { errors } = await bodyResolver("ExposureEvent")(values, undefined, options);

    expect(errors).toMatchObject({
      stressors: [{ concentration: { numeric_value: { type: "schema" } } }],
    });
  });

  test("counts rows as the form has them, blank ones included", async () => {
    // The first group is blank and is sent. The first vehicle is blank and is
    // not, so the body's first is the form's second.
    const values = {
      treatment_groups: [
        { exposures: [], observations: [] },
        {
          exposures: [{ vehicles: [{}, { vehicle_type: "other_not_listed" }] }],
          observations: [],
        },
      ],
    };
    const { errors } = await bodyResolver("Experiment")(values, undefined, options);

    expect(errors).toMatchObject({
      treatment_groups: [
        undefined,
        {
          exposures: [
            {
              vehicles: [
                undefined,
                { unrecognized_chemical_name: { message: "This is required." } },
              ],
            },
          ],
        },
      ],
    });
  });

  test("says what a number should be", async () => {
    const values = { phenotypes: [{ prevalence: 120 }, { prevalence: "most" }] };
    const { errors } = await bodyResolver("Observation")(values, undefined, options);

    expect(errors).toMatchObject({
      phenotypes: [
        { prevalence: { message: "Enter 100 or less." } },
        { prevalence: { message: "Enter a number." } },
      ],
    });
  });
});

describe("toProblems", () => {
  test("keeps one problem per field: the one about its value", async () => {
    // An optional enum: Ajv also says "must be null" and "must match anyOf".
    const values = { stressors: [{ chemical_id: "CHEBI:16236", manufacturer: "acme" }] };
    const { errors } = await bodyResolver("ExposureEvent")(values, undefined, options);

    expect(errors).toMatchObject({
      stressors: [{ manufacturer: { message: "must be equal to one of the allowed values" } }],
    });
  });

  test("puts a rule about several fields on each of them", async () => {
    // A stressor needs a chemical id or, failing that, a name.
    const values = { stressors: [{ comment: "from the old stock" }] };
    const { errors } = await bodyResolver("ExposureEvent")(values, undefined, options);

    expect(errors).toMatchObject({
      stressors: [
        {
          chemical_id: { message: "This is required." },
          unrecognized_chemical_name: { message: "This is required." },
        },
      ],
    });
  });

  test("shows what a pattern asks for, from the schema's example", async () => {
    const values = { research_group: 1, status: "draft", publication: "soon", lab: "our lab" };
    const { errors } = await bodyResolver("Study")(values, undefined, options);

    expect(errors).toMatchObject({
      publication: { message: "Enter this in the form PMID:22194820." },
      lab: { message: "Enter this in the form ZFIN:ZDB-LAB-970408-1." },
    });
  });
});

describe("showProblems", () => {
  const shown = (
    problems: Parameters<typeof showProblems>[1],
    sent?: Parameters<typeof showProblems>[2],
  ) => {
    const fields: string[] = [];
    showProblems((name) => void fields.push(name), problems, sent);
    return fields;
  };

  test("counts a refusal's rows as the form has them", () => {
    // Its blank first stressor was not sent, so the server's first is its second.
    const values = { stressors: [{}, { chemical_id: "CHEBI:9999999" }] };
    const problems = [{ path: ["stressors", 0, "chemical_id"], message: "Not known." }];

    expect(shown(problems, { name: "ExposureEvent", values })).toEqual([
      "stressors.1.chemical_id",
    ]);
    expect(shown(problems)).toEqual(["stressors.0.chemical_id"]);
  });

  test("keeps the path of a place the form has nothing at", () => {
    const problems = [
      { path: ["treatment_groups", 2, "fish", "alleles", 0, "allele_name"], message: "No." },
      { path: [], message: "No." },
    ];
    expect(shown(problems, { name: "Experiment", values: {} })).toEqual([
      "treatment_groups.2.fish.alleles.0.allele_name",
      "root",
    ]);
  });
});
