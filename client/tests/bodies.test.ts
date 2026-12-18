import { describe, expect, test } from "vitest";

import { mergeBody, placeIn, sameBody, toBody, validateBody } from "@/schema/bodies";

/**
 * An experiment as the API returns it inside its study: an untreated control,
 * and two groups that are the same but for their ids.
 */
const SAVED = {
  id: 12,
  name: "Ethanol dose response",
  treatment_groups: [
    {
      id: 101,
      control_type: "negative_control",
      fish: null,
      standard_rearing_condition: null,
      rearing_condition_comment: null,
      exposures: [],
      observations: [],
    },
    ...[102, 103].map((id) => ({
      id,
      control_type: null,
      fish: {
        fish_zfin_id: "ZFIN:ZDB-FISH-160602-1",
        genotype_zfin_id: "ZFIN:ZDB-GENO-160602-1",
        background_zfin_id: "ZFIN:ZDB-GENO-960809-7",
        background_name: "AB",
        alleles: [{ allele_symbol: "fh111", zygosity: "heterozygous" }],
        transient_reagents: [],
        line_description: null,
      },
      standard_rearing_condition: false,
      rearing_condition_comment: "Kept in the dark",
      exposures: [
        {
          id: id + 200,
          route: "aquatic_environment",
          exposure_type: { term_uri: "ECTO:9000057", term_label: "exposure to bisphenol A" },
          stressors: [
            { chemical_id: "CHEBI:16236", synonyms: ["EtOH", "alcohol"], cas_id: "64-17-5" },
            { chemical_id: "CHEBI:15367", synonyms: [], comment: null },
          ],
          vehicles: [],
          regimen: { exposure_regimen_type: "repeated", number_of_individual_exposure: 3 },
        },
      ],
      observations: [
        {
          id: id + 300,
          time: { numeric_value: 120, unit: "hour" },
          stage: null,
          phenotypes: [
            { phenotype_term_id: { term_uri: "ZP:0001609", term_label: null }, prevalence: 0 },
          ],
          controls: [101],
          images: [{ id: id + 400, control_images: [], scale_bar: "100 µm" }],
        },
      ],
    })),
  ],
};

const group = (id: number) => ({
  id,
  fish: {
    background_zfin_id: "ZFIN:ZDB-GENO-960809-7",
    background_name: "AB",
    alleles: [{ allele_symbol: "fh111", zygosity: "heterozygous" }],
  },
  standard_rearing_condition: false,
  rearing_condition_comment: "Kept in the dark",
  exposures: [
    {
      id: id + 200,
      route: "aquatic_environment",
      exposure_type: { term_uri: "ECTO:9000057", term_label: "exposure to bisphenol A" },
      stressors: [
        { chemical_id: "CHEBI:16236", synonyms: ["EtOH", "alcohol"], cas_id: "64-17-5" },
        { chemical_id: "CHEBI:15367" },
      ],
      regimen: { exposure_regimen_type: "repeated", number_of_individual_exposure: 3 },
    },
  ],
  observations: [
    {
      id: id + 300,
      time: { numeric_value: 120, unit: "hour" },
      phenotypes: [{ phenotype_term_id: { term_uri: "ZP:0001609" }, prevalence: 0 }],
      controls: [101],
    },
  ],
});

describe("toBody, of an experiment as it was read", () => {
  test("keeps the ids of the rows that have them, and everything a person entered", () => {
    expect(toBody("Experiment", SAVED)).toEqual({
      name: "Ethanol dose response",
      treatment_groups: [
        { id: 101, control_type: "negative_control", exposures: [], observations: [] },
        group(102),
        group(103),
      ],
    });
  });

  test("makes a body the schema accepts", () => {
    const validate = validateBody("Experiment");
    expect(validate(toBody("Experiment", SAVED)), JSON.stringify(validate.errors)).toBe(true);
  });

  test("leaves a study's experiments out of the study's own body", () => {
    const study = { id: 4, research_group: 1, status: "draft", annotators: [], experiments: [SAVED] };
    expect(toBody("Study", study)).toEqual({ research_group: 1, status: "draft" });
  });

  test("keeps the control images of an image's own body", () => {
    expect(toBody("Image", { id: 9, magnification: "40X", control_images: [8, 7] })).toEqual({
      magnification: "40X",
      control_images: [7, 8],
    });
  });
});

describe("toBody, of a form", () => {
  test("keeps a group, exposure or observation with nothing filled in", () => {
    const form = {
      treatment_groups: [
        { id: -1, exposures: [{ route: "" }], observations: [{ phenotypes: [{}], time: undefined }] },
        { id: -2, exposures: [], observations: [] },
      ],
    };
    expect(toBody("Experiment", form)).toEqual({
      treatment_groups: [
        { id: -1, exposures: [{}], observations: [{}] },
        { id: -2, exposures: [], observations: [] },
      ],
    });
  });

  test("says so when the last group is gone", () => {
    expect(toBody("Experiment", { treatment_groups: [] })).toEqual({ treatment_groups: [] });
  });

  test.each([
    ["groups", {}],
    ["exposures", { treatment_groups: [{ observations: [] }] }],
    ["observations", { treatment_groups: [{ exposures: [], observations: null }] }],
  ])("does not take missing %s to mean there are none", (_what, form) => {
    expect(validateBody("Experiment")(toBody("Experiment", form))).toBe(false);
  });

  test("says nothing of a field left blank, or a part with nothing filled in", () => {
    const form = {
      name: "   ",
      treatment_groups: [
        {
          standard_rearing_condition: false,
          exposures: [
            {
              stressors: [{ comment: " " }, { chemical_id: "CHEBI:16236", concentration: { unit: "" } }],
              vehicles: [{ vehicle_type: "" }],
            },
          ],
          observations: [],
        },
      ],
    };
    expect(toBody("Experiment", form)).toEqual({
      treatment_groups: [
        {
          standard_rearing_condition: false,
          exposures: [{ stressors: [{ chemical_id: "CHEBI:16236" }] }],
          observations: [],
        },
      ],
    });
  });

  test("refuses a field the class does not have", () => {
    expect(() => toBody("Experiment", { colour: "red" })).toThrow("no slot named colour");
  });
});

describe("placeIn", () => {
  test("counts blank parts that a body leaves out, and blank rows that it keeps", () => {
    const form = {
      treatment_groups: [
        { exposures: [], observations: [] },
        { exposures: [{}, { stressors: [{}, { comment: "old stock" }] }], observations: [] },
      ],
    };
    const inBody = ["treatment_groups", 1, "exposures", 1, "stressors", 0, "chemical_id"];
    expect(placeIn("Experiment", form, inBody)).toEqual([
      "treatment_groups", 1, "exposures", 1, "stressors", 1, "chemical_id",
    ]);
  });
});

describe("sameBody", () => {
  const body = toBody("Experiment", SAVED);
  const groups = body.treatment_groups;

  test("is true of a record and a form that say the same thing", () => {
    expect(sameBody("Experiment", SAVED, body)).toBe(true);
  });

  test("does not mind the order controls were chosen in", () => {
    const comparedWith = (controls: number[]) => ({
      treatment_groups: [{ exposures: [], observations: [{ controls }] }],
    });
    expect(sameBody("Experiment", comparedWith([101, -1]), comparedWith([-1, 101]))).toBe(true);
  });

  test.each([
    ["a value changes", [{ ...groups[0], standard_rearing_condition: true }, ...groups.slice(1)]],
    ["two groups alike but for their ids change places", [groups[0], groups[2], groups[1]]],
    ["a group is removed", groups.slice(0, 2)],
    ["a blank group is added", [...groups, { id: -1, exposures: [], observations: [] }]],
  ])("is false once %s", (_change, treatment_groups) => {
    expect(sameBody("Experiment", SAVED, { ...body, treatment_groups })).toBe(false);
  });
});

describe("mergeBody", () => {
  const base = { id: 1, scale_bar: "100 µm", resolution: "300 dpi", control_images: [7] };

  test("sends what was entered, with the rest as it is now", () => {
    const latest = { ...base, scale_bar: "200 µm", control_images: [10] };
    const entered = { ...base, magnification: "40X" };

    expect(mergeBody("Image", { base, latest, entered })).toEqual({
      scale_bar: "200 µm",
      magnification: "40X",
      resolution: "300 dpi",
      control_images: [10],
    });
  });

  test("keeps what was entered where both changed, a cleared slot included", () => {
    const latest = { ...base, scale_bar: "200 µm", resolution: "600 dpi" };
    const entered = { ...base, scale_bar: "150 µm", resolution: null };

    expect(mergeBody("Image", { base, latest, entered })).toEqual({
      scale_bar: "150 µm",
      control_images: [7],
    });
  });
});
