import type { ParentZygosity, Zygosity } from "@/api/types";
import { TrashIcon } from "@/components/icons";
import {
  PARENT_ZYGOSITIES,
  ZYGOSITIES,
  alleleDescription,
  mutagenGloss,
  zfinUrl,
  type AlleleChoice,
} from "@/fish";
import {
  AlleleChoices,
  AlleleDescription,
  AlleleItem,
  AlleleMeta,
  AlleleName,
  AlleleSummary,
  AlleleSymbol,
  AlleleTop,
  ModalField,
  ModalLabel,
  ModalSelect,
} from "@/styles/elements";

/** One allele on the fish: ZFIN's details, and the zygosity chosen for it. */
const AlleleCard = ({
  choice,
  isDisabled = false,
  onChange,
  onRemove,
}: {
  choice: AlleleChoice;
  isDisabled?: boolean;
  onChange: (choice: AlleleChoice) => void;
  onRemove: () => void;
}) => {
  const { allele } = choice;
  const gene = allele.genes.map((g) => `${g.symbol} (${g.gene_id})`).join(", ");
  const constructs = allele.constructs.map((c) => `${c.name} (${c.construct_id})`).join(", ");

  return (
    <AlleleItem>
      <AlleleSummary>
        <AlleleTop>
          <AlleleName>
            <AlleleSymbol>
              {allele.symbol}
              {allele.is_transgenic && " · Tg"}
            </AlleleSymbol>
            <a href={zfinUrl(allele.allele_id)} target="_blank" rel="noopener noreferrer">
              View on ZFIN ↗
            </a>
          </AlleleName>
          <button
            className="btn btn--neutral"
            type="button"
            onClick={onRemove}
            disabled={isDisabled}
          >
            <TrashIcon />
            Remove
          </button>
        </AlleleTop>

        <AlleleDescription>{alleleDescription(allele)}</AlleleDescription>
        <AlleleMeta>
          {gene && <span>Gene: {gene}</span>}
          {constructs && <span>Construct: {constructs}</span>}
          {allele.mutagen && <span>Made with: {mutagenGloss(allele.mutagen)}</span>}
          <span>Allele id: {allele.allele_id}</span>
        </AlleleMeta>
      </AlleleSummary>

      <AlleleChoices>
        <ModalField>
          <ModalLabel>Zygosity in this fish</ModalLabel>
          <ModalSelect
            value={choice.zygosity}
            onChange={(e) => onChange({ ...choice, zygosity: e.target.value as Zygosity | "" })}
            required
            disabled={isDisabled}
          >
            <option value="" disabled>
              Choose…
            </option>
            {ZYGOSITIES.map((z) => (
              <option key={z.value} value={z.value}>
                {z.label}
              </option>
            ))}
          </ModalSelect>
        </ModalField>
        <ModalField>
          <ModalLabel>Mother's zygosity</ModalLabel>
          <ModalSelect
            value={choice.motherZygosity}
            onChange={(e) =>
              onChange({
                ...choice,
                motherZygosity: e.target.value as ParentZygosity | "",
              })
            }
            disabled={isDisabled}
          >
            {PARENT_ZYGOSITIES.map((z) => (
              <option key={z.value} value={z.value}>
                {z.label}
              </option>
            ))}
          </ModalSelect>
        </ModalField>
        <ModalField>
          <ModalLabel>Father's zygosity</ModalLabel>
          <ModalSelect
            value={choice.fatherZygosity}
            onChange={(e) =>
              onChange({
                ...choice,
                fatherZygosity: e.target.value as ParentZygosity | "",
              })
            }
            disabled={isDisabled}
          >
            {PARENT_ZYGOSITIES.map((z) => (
              <option key={z.value} value={z.value}>
                {z.label}
              </option>
            ))}
          </ModalSelect>
        </ModalField>
      </AlleleChoices>
    </AlleleItem>
  );
};

export default AlleleCard;
