import { useChemicalNames } from "@/api/hooks";
import type { Exposure } from "./draft";
import { VEHICLE_LABELS } from "./vehicles";

/**
 * What an exposure was, in a line: each substance with its concentration, or
 * the vehicles where there was no substance. Nothing, until something is filled in.
 */
export const useExposureSummary = (exposures: Exposure[]): string => {
  const stressors = exposures.flatMap((each) => each.stressors ?? []);
  const names = useChemicalNames([
    ...new Set(stressors.flatMap((each) => each.chemical_id || [])),
  ]);
  const substances = stressors.flatMap((each) => {
    const name = each.chemical_id
      ? names.get(each.chemical_id)
      : each.unrecognized_chemical_name;
    const { numeric_value, unit } = each.concentration ?? {};
    const amount = numeric_value == null ? "" : `${numeric_value} ${unit ?? ""}`.trim();
    return [name, amount].filter(Boolean).join(" ") || [];
  });
  if (substances.length > 0) return substances.join(" + ");
  return exposures
    .flatMap((each) => each.vehicles ?? [])
    .flatMap((each) => (each.vehicle_type ? VEHICLE_LABELS[each.vehicle_type] : []))
    .join(" + ");
};
