import { useState } from "react";
import {
  AddButton,
  AddRowInline,
  EntryHead,
  EntryRemove,
  EntryTitle,
  FieldGrid,
  MeasureGrid,
  RadioGroup,
  RadioItem,
  RadioLabel,
  MeasureRow,
  SelectInput,
  TextInput,
} from "@/styles/elements";
import { useFormContext, useFormState, useWatch } from "react-hook-form";
import Field from "../Field";
import OptionalNotes from "../OptionalNotes";
import InfoTip from "../InfoTip";
import { VEHICLE_LABELS, VEHICLE_UNITS } from "../vehicles";
import { supplierLabel } from "../suppliers";
import QuantityField from "../QuantityField";
import AgeField from "../AgeField";
import CardProblems from "../CardProblems";
import {
  BLANK_VEHICLE,
  type ExposurePath,
  type Stressor as StressorRow,
  type Values,
  type Vehicle as VehicleRow,
} from "../draft";
import { useEditor } from "../editor";
import { messageUnder } from "../fold";
import { asNumber, useQuantity, withSaved } from "../quantity";
import { useRows } from "../rows";
import {
  CONCENTRATION_INFO,
  REGIMEN_INFO,
} from "../explanations";
import {
  ExposureRegimenTypeEnum,
  ExposureRouteEnum,
  ManufacturerEnum,
  VehicleEnum,
} from "@/schema";
import ChemicalPicker, { type Staged } from "@/features/groups/ChemicalPicker";
import AddChemicalForm from "@/features/groups/AddChemicalForm";
import {
  useAddChemical,
  useCabinet,
  useChemicalNames,
  useRefreshCabinet,
} from "@/api/hooks";
import { FlaskIcon, SearchIcon } from "@/components/icons";
import {
  StockAdd,
  StockChoices,
  StockChosen,
  StockSaved,
  StockSearch,
  StockSearchButton,
} from "@/components/StockPanel";

const CONCENTRATION_UNITS = ["µM", "mg/L", "Other"];

type StressorPath = `${ExposurePath}.stressors.${number}`;
type VehiclePath = `${ExposurePath}.vehicles.${number}`;

/**
 * Who supplied something: one of the schema's list, or a name when it is not
 * listed. The schema requires that name; without it the entry records no
 * recoverable supplier. It goes when a listed supplier is chosen instead.
 */
const Supplier = ({
  at,
  label,
  nameLabel,
}: {
  at: StressorPath | VehiclePath;
  label: string;
  nameLabel: string;
}) => {
  const { register, setValue } = useFormContext<Values>();
  const supplier = useWatch<Values, `${typeof at}.manufacturer`>({
    name: `${at}.manufacturer`,
  });

  return (
    <>
      <Field label={label} name={`${at}.manufacturer`}>
        {(id, _labelId, errorProps) => (
          <SelectInput
            id={id}
            {...errorProps}
            {...register(`${at}.manufacturer`, {
              onChange: (event) => {
                if (event.target.value !== ManufacturerEnum.other_not_listed) {
                  setValue(`${at}.unrecognized_manufacturer_name`, null);
                }
              },
            })}
          >
            <option value="">Select a supplier</option>
            {Object.values(ManufacturerEnum).map((each) => (
              <option key={each} value={each}>
                {supplierLabel(each)}
              </option>
            ))}
          </SelectInput>
        )}
      </Field>

      {supplier === ManufacturerEnum.other_not_listed && (
        <Field label={nameLabel} name={`${at}.unrecognized_manufacturer_name`}>
          {(id, _labelId, errorProps) => (
            <TextInput
              id={id}
              placeholder="Enter the supplier's name"
              {...errorProps}
              {...register(`${at}.unrecognized_manufacturer_name`)}
            />
          )}
        </Field>
      )}
    </>
  );
};

/**
 * The exposure's chemical: from the group's cabinet, or found in the database.
 * Choosing the database swaps the panel for the search, which is the same
 * picker the cabinet dialog uses.
 */
const Substance = ({ at }: { at: StressorPath }) => {
  const { groupId } = useEditor();
  const [isSearching, setIsSearching] = useState(false);
  const [isAdding, setIsAdding] = useState(false);
  const { setValue } = useFormContext<Values>();
  const { data: cabinet = [] } = useCabinet(groupId);
  const chemicalId = useWatch<Values, `${StressorPath}.chemical_id`>({ name: `${at}.chemical_id` }) ?? "";
  // Asked for once anything else is said of the stressor. Shown here, as the
  // panel has no field of its own for the message to land on.
  const { errors } = useFormState({ name: `${at}.chemical_id` });
  const problem = messageUnder(errors, `${at}.chemical_id`);
  // An entry, like a stressor, stores only the identifier, so names are looked up.
  const names = useChemicalNames([
    ...cabinet.map((row) => row.chemical_id),
    ...(chemicalId ? [chemicalId] : []),
  ]);

  const addChemical = useAddChemical(groupId);
  const refreshCabinet = useRefreshCabinet(groupId);
  const isInCabinet = cabinet.some((row) => row.chemical_id === chemicalId);

  const take = (chebiId: string) => {
    setValue(`${at}.chemical_id`, chebiId, {
      shouldDirty: true,
      shouldValidate: true,
    });
    setIsSearching(false);
  };

  const clear = () =>
    setValue(`${at}.chemical_id`, null, { shouldDirty: true });

  // What was chosen, in place of the two ways of choosing it.
  if (chemicalId) {
    const name = names.get(chemicalId) ?? chemicalId;
    return (
      <StockChosen
        icon={<FlaskIcon />}
        error={problem}
        name={name}
        // A chemical with no name stands under its own identifier.
        detail={name !== chemicalId ? chemicalId : undefined}
        actions={
          // Found in the database but not on the group's shelf: offered here
          // so the next exposure event can pick it from the cabinet.
          isInCabinet ? (
            addChemical.isSuccess && <StockSaved>Saved for reuse</StockSaved>
          ) : (
            <StockAdd
              type="button"
              onClick={() =>
                addChemical.mutate(
                  { chemicalId },
                  { onSuccess: refreshCabinet },
                )
              }
              disabled={addChemical.isPending}
            >
              {addChemical.isPending ? "Adding…" : "Add to cabinet"}
            </StockAdd>
          )
        }
        onChange={clear}
        isDisabled={addChemical.isPending}
      />
    );
  }

  if (isSearching) {
    return (
      <StockSearch
        title="Search ChEBI"
        lead="Search the database when the chemical is not in your cabinet."
        backLabel="Use cabinet"
        onBack={() => setIsSearching(false)}
        error={problem}
      >
        <ChemicalPicker onPick={(chemical: Staged) => take(chemical.chebiId)} />
      </StockSearch>
    );
  }

  return (
    <StockChoices
      title={`From your cabinet (${cabinet.length} chemical${cabinet.length === 1 ? "" : "s"})`}
      selectLabel="Select a chemical from your cabinet"
      placeholder="Select a chemical"
      options={cabinet.map((row) => {
        const name = names.get(row.chemical_id) ?? row.chemical_id;
        return {
          value: row.chemical_id,
          label: row.nickname ? `${row.nickname} — ${name}` : name,
        };
      })}
      onPick={take}
      emptyText="Your cabinet is empty."
      whenEmpty={
        <StockAdd type="button" onClick={() => setIsAdding(true)}>
          + Add chemical
        </StockAdd>
      }
      alternatives={
        <StockSearchButton type="button" onClick={() => setIsSearching(true)}>
          <SearchIcon />
          Search ChEBI
        </StockSearchButton>
      }
      error={problem}
    >
      <AddChemicalForm
        groupId={groupId}
        open={isAdding}
        onClose={() => setIsAdding(false)}
      />
    </StockChoices>
  );
};

type Route = `${ExposureRouteEnum}`;
type Regimen = `${ExposureRegimenTypeEnum}`;

const ROUTES: { value: Route; label: string }[] = [
  {
    value: "aquatic_environment",
    label: "via environment (chemical added to fish water)",
  },
  { value: "ingestion", label: "via diet (ingestion)" },
  { value: "gavage", label: "via gavage" },
  { value: "injection", label: "via injection" },
];

const REGIMEN_LABELS: Record<Regimen, string> = {
  continuous: "Continuous exposure",
  single: "Single exposure",
  repeated: "Repeated exposures",
};

/** Sustained exposure is "continuous"; the other routes call it a single dose. */
const regimens = (route: Route): [Regimen, Regimen] =>
  route === "aquatic_environment"
    ? ["continuous", "repeated"]
    : ["single", "repeated"];

/**
 * The slots a regimen is not asked for. They are cleared when it is chosen,
 * or a continuous exposure would be saved with the counts of a repeated one.
 */
const NOT_ASKED = {
  continuous: [
    "individual_exposure_duration",
    "number_of_individual_exposure",
    "interval_between_individual_exposures",
  ],
  single: [
    "individual_exposure_duration",
    "number_of_individual_exposure",
    "interval_between_individual_exposures",
    "total_exposure_duration",
  ],
  repeated: [],
} as const satisfies Record<Regimen, string[]>;

const DURATION_UNITS = ["minute", "hour", "day"];

/** The stressor's concentration: a number, with its unit chosen beside it. */
const Concentration = ({ at }: { at: StressorPath }) => {
  const quantity = useQuantity(`${at}.concentration`, CONCENTRATION_UNITS[0]!);

  return (
    <MeasureGrid>
      <Field
        label="Substance concentration"
        name={`${at}.concentration`}
        error={quantity.error}
        info={<p>{CONCENTRATION_INFO}</p>}
      >
        {(id, _labelId, errorProps) => (
          <TextInput
            id={id}
            inputMode="decimal"
            placeholder="e.g. 10"
            value={quantity.text}
            onChange={(event) => quantity.type(event.target.value)}
            onBlur={quantity.onBlur}
            {...errorProps}
          />
        )}
      </Field>

      <Field label="Unit" labels="value">
        {(_id, labelId) => (
          <RadioGroup role="radiogroup" aria-labelledby={labelId}>
            {withSaved(CONCENTRATION_UNITS, quantity.unit).map((unit) => (
              <RadioLabel key={unit}>
                <input
                  type="radio"
                  checked={quantity.unit === unit}
                  onChange={() => quantity.choose(unit)}
                />
                {unit}
              </RadioLabel>
            ))}
          </RadioGroup>
        )}
      </Field>
    </MeasureGrid>
  );
};

/** One thing the fish were exposed to, and how much of it. */
const Stressor = ({
  n,
  at,
  onRemove,
}: {
  n: number;
  at: StressorPath;
  onRemove: () => void;
}) => (
  <div role="group" aria-label={`Substance ${n}`}>
    <EntryHead>
      <EntryTitle>Substance {n}</EntryTitle>
      <EntryRemove
        type="button"
        aria-label={`Remove substance ${n}`}
        onClick={onRemove}
      >
        Remove
      </EntryRemove>
    </EntryHead>
    <CardProblems
      at={at}
      shown={[
        "chemical_id",
        "concentration",
        "manufacturer",
        "unrecognized_manufacturer_name",
        // Asked for along with the chemical, which shows it.
        "unrecognized_chemical_name",
      ]}
    />
    <Substance at={at} />
    <FieldGrid>
      <Concentration at={at} />
      <Supplier
        at={at}
        label="Chemical supplier of the test substance"
        nameLabel="Supplier name"
      />
    </FieldGrid>
  </div>
);

/** What a substance was dissolved in, or what a vehicle control was given. */
const Vehicle = ({
  n,
  at,
  onRemove,
}: {
  n: number;
  at: VehiclePath;
  onRemove: () => void;
}) => {
  const { register, setValue } = useFormContext<Values>();
  const vehicle = useWatch<Values, `${VehiclePath}.vehicle_type`>({
    name: `${at}.vehicle_type`,
  });

  return (
    <div role="group" aria-label={`Vehicle ${n}`}>
      <EntryHead>
        <EntryTitle>Vehicle {n}</EntryTitle>
        <EntryRemove
          type="button"
          aria-label={`Remove vehicle ${n}`}
          onClick={onRemove}
        >
          Remove
        </EntryRemove>
      </EntryHead>
      <CardProblems
        at={at}
        shown={[
          "vehicle_type",
          "unrecognized_chemical_name",
          "concentration",
          "manufacturer",
          "unrecognized_manufacturer_name",
        ]}
      />
      <FieldGrid>
        <Field label="Vehicle of dilution" name={`${at}.vehicle_type`}>
          {(id, _labelId, errorProps) => (
            <SelectInput
              id={id}
              {...errorProps}
              {...register(`${at}.vehicle_type`, {
                onChange: (event) => {
                  if (event.target.value !== VehicleEnum.other_not_listed) {
                    setValue(`${at}.unrecognized_chemical_name`, null);
                  }
                },
              })}
            >
              <option value="">Select a vehicle</option>
              {Object.values(VehicleEnum).map((each) => (
                <option key={each} value={each}>
                  {VEHICLE_LABELS[each]}
                </option>
              ))}
            </SelectInput>
          )}
        </Field>

        {/* As with a supplier: the schema requires a name for "other". */}
        {vehicle === VehicleEnum.other_not_listed && (
          <Field label="Vehicle name" name={`${at}.unrecognized_chemical_name`}>
            {(id, _labelId, errorProps) => (
              <TextInput
                id={id}
                placeholder="Enter the vehicle's name"
                {...errorProps}
                {...register(`${at}.unrecognized_chemical_name`)}
              />
            )}
          </Field>
        )}

        <QuantityField
          label="Vehicle concentration"
          placeholder="e.g. 0.1"
          units={VEHICLE_UNITS}
          name={`${at}.concentration`}
        />

        <Supplier
          at={at}
          label="Supplier of the vehicle"
          nameLabel="Vehicle supplier name"
        />
      </FieldGrid>
    </div>
  );
};

/**
 * One exposure event: what the fish met, by what route, and for how long.
 * The schema's exposure pattern has no slot yet, so it is not asked for.
 */
export const ExposureFields = ({ at }: { at: ExposurePath }) => {
  const { register, setValue } = useFormContext<Values>();
  const stressors = useRows<StressorRow>(`${at}.stressors`);
  const vehicles = useRows<VehicleRow>(`${at}.vehicles`);
  const route = useWatch<Values, `${ExposurePath}.route`>({ name: `${at}.route` });
  const regimen = useWatch<Values, `${ExposurePath}.regimen.exposure_regimen_type`>({
    name: `${at}.regimen.exposure_regimen_type`,
  });

  const chooseRegimen = (next: Regimen) => {
    setValue(`${at}.regimen.exposure_regimen_type`, next, { shouldDirty: true });
    for (const slot of NOT_ASKED[next]) {
      setValue(`${at}.regimen.${slot}`, null, { shouldDirty: true });
    }
  };

  // The regimen options differ by route, so a route change picks the first of
  // the new set rather than leaving a value the radios no longer offer.
  const chooseRoute = (next: Route) => {
    setValue(`${at}.route`, next, { shouldDirty: true });
    chooseRegimen(regimens(next)[0]);
  };

  const repeated = regimen === "repeated";
  const sustained = regimen === "continuous";

  return (
    <>
      {stressors.keys.map((key, i) => (
        <Stressor
          key={key}
          n={i + 1}
          at={`${at}.stressors.${i}`}
          onRemove={() => stressors.remove(i)}
        />
      ))}
      {vehicles.keys.map((key, i) => (
        <Vehicle
          key={key}
          n={i + 1}
          at={`${at}.vehicles.${i}`}
          onRemove={() => vehicles.remove(i)}
        />
      ))}
      {/* A row with nothing filled in is not saved. */}
      <AddRowInline>
        <AddButton type="button" onClick={() => stressors.append({})}>
          + Add a substance
        </AddButton>
        <AddButton type="button" onClick={() => vehicles.append(BLANK_VEHICLE)}>
          + Add a vehicle
        </AddButton>
      </AddRowInline>

      <FieldGrid>
        <Field wide label="Exposure route" required labels="value">
          {(_id, labelId) => (
            <RadioGroup role="radiogroup" aria-labelledby={labelId}>
              {ROUTES.map((option) => (
                <RadioLabel key={option.value}>
                  <input
                    type="radio"
                    checked={route === option.value}
                    onChange={() => chooseRoute(option.value)}
                  />
                  {option.label}
                </RadioLabel>
              ))}
            </RadioGroup>
          )}
        </Field>

        {route && (
          <Field wide label="Exposure regimen" labels="value">
            {(_id, labelId) => (
              <RadioGroup role="radiogroup" aria-labelledby={labelId}>
                {regimens(route).map((option) => (
                  <RadioItem key={option}>
                    <RadioLabel>
                      <input
                        type="radio"
                        checked={regimen === option}
                        onChange={() => chooseRegimen(option)}
                      />
                      {REGIMEN_LABELS[option]}
                    </RadioLabel>
                    {REGIMEN_INFO[REGIMEN_LABELS[option]] && (
                      <InfoTip label={REGIMEN_LABELS[option]}>
                        <p>{REGIMEN_INFO[REGIMEN_LABELS[option]]}</p>
                      </InfoTip>
                    )}
                  </RadioItem>
                ))}
              </RadioGroup>
            )}
          </Field>
        )}

        <MeasureGrid>
          {sustained && (
            <QuantityField
              label="Exposure duration"
              placeholder="e.g. 24"
              units={DURATION_UNITS}
              name={`${at}.regimen.total_exposure_duration`}
            />
          )}

          {repeated && (
            <>
              <QuantityField
                label="Duration per exposure"
                placeholder="e.g. 24"
                units={DURATION_UNITS}
                name={`${at}.regimen.individual_exposure_duration`}
              />
              <Field
                label="Number of exposures"
                name={`${at}.regimen.number_of_individual_exposure`}
              >
                {(id, _labelId, errorProps) => (
                  <MeasureRow>
                    <TextInput
                      id={id}
                      inputMode="numeric"
                      placeholder="e.g. 3"
                      {...errorProps}
                      {...register(`${at}.regimen.number_of_individual_exposure`, {
                        setValueAs: asNumber,
                      })}
                    />
                  </MeasureRow>
                )}
              </Field>
              <QuantityField
                label="Interval between exposures"
                placeholder="e.g. 24"
                units={DURATION_UNITS}
                name={`${at}.regimen.interval_between_individual_exposures`}
              />
              <QuantityField
                label="Total duration of exposure"
                placeholder="e.g. 24"
                units={DURATION_UNITS}
                name={`${at}.regimen.total_exposure_duration`}
              />
            </>
          )}

          <AgeField
            label="Start of exposure"
            time={`${at}.exposure_start_time`}
            stage={`${at}.exposure_start_stage`}
          />
          <AgeField
            label="End of exposure"
            time={`${at}.exposure_end_time`}
            stage={`${at}.exposure_end_stage`}
          />
        </MeasureGrid>

        <Field
          wide
          label="Additional exposure condition"
          hint="Anything else about the conditions the exposure took place under."
        >
          {(id) => (
            <TextInput id={id} {...register(`${at}.additional_exposure_condition`)} />
          )}
        </Field>
      </FieldGrid>

      <OptionalNotes name={`${at}.comment`} />
    </>
  );
};
