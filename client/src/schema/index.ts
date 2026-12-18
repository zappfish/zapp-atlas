/*
GENERATED FILE. DO NOT EDIT.
*/

export type ZappEntityId = number;
export type StudyId = number;
export type ExperimentId = number;
export type TreatmentGroupId = number;
export type ObservationId = number;
export type PhenotypeId = number;
export type ExposureEventId = number;
export type RegimenId = number;
export type StressorChemicalId = number;
export type VehicleId = number;
export type ImageId = number;
export type PhenotypeTermTermUri = string;
export type ExposureTypeTermUri = string;
export type FishId = number;
export type AlleleId = number;
export type TransientReagentId = number;
export type ResearchGroupId = number;
export type ResearchGroupMemberId = number;
export type ChemicalCabinetEntryId = number;
export type FishTankEntryId = number;
/**
* An enumeration of vehicles used to deliver stressors in exposure events.
*/
export enum VehicleEnum {
    
    /** Acetone */
    acetone = "acetone",
    /** Acetonitrile */
    acetonitrile = "acetonitrile",
    /** Bovine serum albumin (BSA) */
    bsa = "bsa",
    /** Butanone (MEK) */
    butanone_mek = "butanone_mek",
    /** Cyclodextrin (HPBCD) */
    cyclodextrin_hpbcd = "cyclodextrin_hpbcd",
    /** Dimethyl formamide (DMF) */
    dimethyl_formamide = "dimethyl_formamide",
    /** Dimethyl sulfoxide (DMSO) */
    dmso = "dmso",
    /** Embryonic Media (EM/E3) */
    embryonic_media = "embryonic_media",
    /** Ethanol */
    ethanol = "ethanol",
    /** Glycerol */
    glycerol = "glycerol",
    /** Isopropanol */
    isopropanol = "isopropanol",
    /** Methanol */
    methanol = "methanol",
    /** Methylcellulose */
    methylcellulose = "methylcellulose",
    /** Phosphate-buffered saline (PBS) */
    pbs = "pbs",
    /** Polyethylene glycol */
    polyethylene_glycol = "polyethylene_glycol",
    /** Propylene glycol */
    propylene_glycol = "propylene_glycol",
    /** Solketal */
    solketal = "solketal",
    /** Water */
    water = "water",
    /** Other vehicle not in the controlled list */
    other_not_listed = "other_not_listed",
};
/**
* An enumeration of manufacturers and suppliers of chemicals used in exposure events.
*/
export enum ManufacturerEnum {
    
    /** Sigma-Aldrich */
    sigma_aldrich = "sigma_aldrich",
    /** Merck KGaA */
    merck_kgaa = "merck_kgaa",
    /** MilliporeSigma */
    millipore_sigma = "millipore_sigma",
    /** Thermo Fisher Scientific */
    thermo_fisher_scientific = "thermo_fisher_scientific",
    /** Fisher Scientific */
    fisher_scientific = "fisher_scientific",
    /** Avantor */
    avantor = "avantor",
    /** VWR */
    vwr = "vwr",
    /** New England Biolabs */
    new_england_biolabs = "new_england_biolabs",
    /** Bio-Rad Laboratories */
    bio_rad_laboratories = "bio_rad_laboratories",
    /** Promega Corporation */
    promega_corporation = "promega_corporation",
    /** Corning Life Sciences */
    corning_life_sciences = "corning_life_sciences",
    /** Lonza Group */
    lonza_group = "lonza_group",
    /** Tocris Bioscience */
    tocris_bioscience = "tocris_bioscience",
    /** Cayman Chemical Company */
    cayman_chemical_company = "cayman_chemical_company",
    /** Selleck Chemicals */
    selleck_chemicals = "selleck_chemicals",
    /** MedChemExpress */
    medchemexpress = "medchemexpress",
    /** Enzo Life Sciences */
    enzo_life_sciences = "enzo_life_sciences",
    /** Aquaneering Inc. */
    aquaneering_inc = "aquaneering_inc",
    /** Pentair Aquatic Eco-Systems */
    pentair_aquatic_eco_systems = "pentair_aquatic_eco_systems",
    /** Tecniplast */
    tecniplast = "tecniplast",
    /** Zebrafish International Resource Center */
    zebrafish_international_resource_center = "zebrafish_international_resource_center",
    /** Tokyo Chemical Industry */
    tokyo_chemical_industry = "tokyo_chemical_industry",
    /** Alfa Aesar */
    alfa_aesar = "alfa_aesar",
    /** Acros Organics */
    acros_organics = "acros_organics",
    /** Honeywell */
    honeywell = "honeywell",
    /** Abcam */
    abcam = "abcam",
    /** Cell Signaling Technology */
    cell_signaling_technology = "cell_signaling_technology",
    /** GenScript */
    genscript = "genscript",
    /** Addgene */
    addgene = "addgene",
    /** Thomas Scientific */
    thomas_scientific = "thomas_scientific",
    /** Cole-Parmer */
    cole_parmer = "cole_parmer",
    /** Other manufacturer not in the controlled list */
    other_not_listed = "other_not_listed",
};
/**
* Units for reporting the age of fish since fertilization.
*/
export enum DevelopmentalTimeUnitEnum {
    
    /** Minutes post-fertilization. */
    minute = "minute",
    /** Hours post-fertilization (hpf). */
    hour = "hour",
    /** Days post-fertilization (dpf). */
    day = "day",
    /** Weeks post-fertilization (wpf). */
    week = "week",
    /** Months post-fertilization. */
    month = "month",
    /** Years post-fertilization (ypf). */
    year = "year",
};
/**
* The control roles supported for a treatment group.
*/
export enum ControlTypeEnum {
    
    /** A reference group given neither a stressor nor a vehicle. */
    negative_control = "negative_control",
    /** A reference group given the vehicle without the stressor. */
    vehicle_control = "vehicle_control",
};
/**
* An enumeration of how much of the organism an image shows.
*/
export enum ImageScopeEnum {
    
    /** The entire fish, head to tail. */
    whole_organism = "whole_organism",
    /** A specific region, organ, or structure (e.g., head, heart, fin, eye). */
    partial_organism = "partial_organism",
};
/**
* An enumeration of how far along a study is.
*/
export enum StudyStatusEnum {
    
    /** Still being entered; visible only to its research group. */
    draft = "draft",
    /** Ready to be seen; visible to everyone. */
    published = "published",
};
/**
* An enumeration of permission levels within a research group.
*/
export enum ResearchGroupRoleEnum {
    
    /** Can manage group membership as well as the group's data. */
    admin = "admin",
    /** Can edit the group's data. */
    member = "member",
};
/**
* An enumeration of severity levels for phenotypes.
*/
export enum SeverityEnum {
    
    /** Mild severity */
    mild = "mild",
    /** Moderate severity */
    moderate = "moderate",
    /** Severe severity */
    severe = "severe",
};
/**
* The ways a fish comes into contact with a stressor, each one of EXO's exposure routes (ExO:0000055).
*/
export enum ExposureRouteEnum {
    
    /** Through the water the fish is kept in. */
    aquatic_environment = "aquatic_environment",
    /** Through the diet. */
    ingestion = "ingestion",
    /** Administered directly into the gastrointestinal tract. */
    gavage = "gavage",
    injection = "injection",
};
/**
* An enumeration of exposure regimen types. Where EXO has a term for one among its exposure regimens (ExO:0000172), that is its meaning.
*/
export enum ExposureRegimenTypeEnum {
    
    /** One exposure, given once. EXO has no term for it. */
    single = "single",
    /** Continuous exposure, uninterrupted over a period of time. */
    continuous = "continuous",
    /** Repeated exposure, more than once at intervals. */
    repeated = "repeated",
};
/**
* The kinds of sequence alteration ZFIN records for its alleles, each with its Sequence Ontology term. The SO id is how a ZFIN record maps onto these values.
*/
export enum SequenceAlterationTypeEnum {
    
    point_mutation = "point_mutation",
    substitution = "substitution",
    deletion = "deletion",
    insertion = "insertion",
    indel = "indel",
    /** A multiple-nucleotide variant. */
    mnv = "mnv",
    inversion = "inversion",
    duplication = "duplication",
    transgenic_insertion = "transgenic_insertion",
    complex_substitution = "complex_substitution",
    /** A chromosomal deletion. */
    deficiency = "deficiency",
    translocation = "translocation",
    /** An allele with several variants. */
    multiple_variants = "multiple_variants",
    /** An alteration ZFIN has not characterised. */
    unknown = "unknown",
};
/**
* An allele's zygosity, in ZFIN's terms. ZFIN registers genotypes with unknown zygosity, so unknown is a value here too, and a description saying unknown matches only those genotypes.
*/
export enum ZygosityEnum {
    
    unknown = "unknown",
    heterozygous = "heterozygous",
    homozygous = "homozygous",
    /** Several alleles of one gene in a combination ZFIN calls complex. */
    complex = "complex",
};
/**
* An allele's zygosity in one of the fish's parents. As ZygosityEnum, plus wild type: a parent, unlike the fish being described, may not carry the allele at all.
*/
export enum ParentZygosityEnum {
    
    unknown = "unknown",
    heterozygous = "heterozygous",
    homozygous = "homozygous",
    /** Several alleles of one gene in a combination ZFIN calls complex. */
    complex = "complex",
    /** The parent does not carry the allele. */
    wild_type = "wild_type",
};
/**
* The kinds of transient, sequence-targeting reagent ZFIN registers.
*/
export enum ReagentTypeEnum {
    
    morpholino = "morpholino",
    /** A CRISPR guide. ZFIN's SO term for these describes the binding site rather than the reagent, so none is given. */
    crispr = "crispr",
    /** A TALEN. As for CRISPR, no SO term is given. */
    talen = "talen",
};


/**
 * Internal entities with auto-generated integer IDs.
 */
export interface ZappEntity {
    /** Auto-generated integer identifier. */
    id: number,
}


/**
 * Entities representing ontology terms with URI identifiers.
 */
export interface OntologyEntity {
}


/**
 * A toxicological investigation, including the experimental conditions and phenotypic outcomes, with information provenance.
 */
export interface Study extends ZappEntity {
    /** The research group the study belongs to, whose members may edit it. */
    research_group: ResearchGroupId,
    /** Whether a study is still being worked on or is ready to be seen. A draft is visible only to the members of its research group. */
    status: string,
    /** The experiment in a study. */
    experiments?: Experiment[],
    /** The persistent publication identifier (e.g., PMID, DOI) for the study. Absent while the study is unpublished, in which case its nickname identifies it instead. A PubMed id as PMID:22194820, or a DOI as DOI:10.1000/xyz123. */
    publication?: string,
    /** A short working name for the study, and what it is listed under when picking a study. Required while the study has no publication identifier; no two studies in a research group may share one. */
    nickname?: string,
    /** A free-text summary of what the study set out to do. */
    description?: string,
    /** ORCID identifiers of the people who entered the study's data: everyone who has saved the study or anything in it. */
    annotators?: string[],
    /** ZFIN lab identifier of the laboratory that produced the study data. */
    lab?: string,
}


/**
 * A researcher-defined collection of treatment groups within a study, including any associated controls.
 */
export interface Experiment extends ZappEntity {
    /** Name or label of an entity. */
    name?: string,
    /** A group of fish participating in the experiment. */
    treatment_groups?: TreatmentGroup[],
}


/**
 * A group of fish studied together under the same experimental conditions. A treatment group may serve as a control and may receive no exposure.
 */
export interface TreatmentGroup extends ZappEntity {
    /** The fish line or genotype. */
    fish?: Fish,
    /** An indication of whether the subject was maintained under standard conditions, which are the established, consistent environmental and husbandry parameters (such as temperature, lighting, diet, and housing) designed to minimize variability and ensure reproducibility in experiments. */
    standard_rearing_condition?: boolean,
    /** Comments on rearing conditions, for example, about how conditions deviated from standard parameters. */
    rearing_condition_comment?: string,
    /** The control role of the treatment group, if any. */
    control_type?: string,
    /** An exposure event in the history of the treatment group. */
    exposures?: ExposureEvent[],
    /** What was observed in the treatment group at a particular time. */
    observations?: Observation[],
}


/**
 * What was observed in a treatment group at a particular time: phenotypes, images or both. Its timing places it within the group's exposure history without implying a causal relationship.
 */
export interface Observation extends ZappEntity {
    /** The age of the fish when the observation was made. */
    time?: DevelopmentalTime,
    /** The ZFIN developmental stage of the fish when the observation was made. */
    stage?: string,
    /** The phenotype observed. */
    phenotypes?: Phenotype[],
    /** Images associated with this observation. */
    images?: Image[],
    /** A treatment group used as a control for this observation. */
    controls?: TreatmentGroupId[],
}


/**
 * A measurable or visible trait observed in the fish.
 */
export interface Phenotype extends ZappEntity {
    /** The percentage of subjects exhibiting this phenotype, from 0 to 100. */
    prevalence?: number,
    /** The intensity of the observed phenotype. */
    severity?: string,
    /** The phenotype ontology term. */
    phenotype_term_id?: PhenotypeTerm,
}


/**
 * An exposure of a treatment group to one or more stressors, a vehicle, or a combination of the two.
 */
export interface ExposureEvent extends ZappEntity {
    /** A chemical administered to investigate its effects on the treatment group. */
    stressors?: StressorChemical[],
    /** The vehicle used in this exposure event. */
    vehicles?: Vehicle[],
    /** The route of exposure. */
    route?: string,
    /** The regimen for the exposure. */
    regimen?: Regimen,
    /** The age of the fish when exposure started. */
    exposure_start_time?: DevelopmentalTime,
    /** The developmental stage of fish when exposure started, as one of ZFIN's stages. */
    exposure_start_stage?: string,
    /** The age of the fish when exposure ended. Not one earlier than the age it started at. */
    exposure_end_time?: DevelopmentalTime,
    /** The developmental stage of fish when exposure ended, as one of ZFIN's stages. Not one that comes before the stage it started at. */
    exposure_end_stage?: string,
    /** Additional comments. */
    comment?: string,
    /** An instance of exposure specifying the type of stressor a subject was exposed to. */
    exposure_type?: ExposureType,
    /** Additional information about the conditions under which exposure event occurred. */
    additional_exposure_condition?: string,
}


/**
 * The schedule and pattern of an exposure event.
 */
export interface Regimen extends ZappEntity {
    /** The type of exposure regimen (e.g., continuous or repeated). */
    exposure_regimen_type?: string,
    /** Interval between individual exposures. */
    interval_between_individual_exposures?: QuantityValue,
    /** Time between first and last individual exposure. */
    total_exposure_duration?: QuantityValue,
    /** Individual exposure duration. */
    individual_exposure_duration?: QuantityValue,
    /** Total number of individual exposures. */
    number_of_individual_exposure?: number,
}


/**
 * A chemical whose effects on the subject are being investigated.
 */
export interface StressorChemical extends ZappEntity {
    /** The chemical's ChEBI identifier. */
    chemical_id?: string,
    /** CAS identifier for the chemical. */
    cas_id?: string,
    /** Free-text name for a chemical or vehicle that could not be resolved to a standardized identifier. */
    unrecognized_chemical_name?: string,
    /** Human-readable name(s) for the chemical (non-CURIE), used for display and search. The canonical identity is chemical_id. */
    synonyms?: string[],
    /** The manufacturer or supplier of the chemical. */
    manufacturer?: string,
    /** Free-text name for a manufacturer or supplier that is not in the controlled ManufacturerEnum list. */
    unrecognized_manufacturer_name?: string,
    /** The dose or concentration of the chemical to which the subject was exposed to. */
    concentration?: QuantityValue,
    /** Additional comments. */
    comment?: string,
}


/**
 * A substance or medium used to deliver a stressor or administered on its own.
 */
export interface Vehicle extends ZappEntity {
    /** The type of vehicle used to deliver a stressor, drawn from a controlled vocabulary. */
    vehicle_type: string,
    /** The chemical's ChEBI identifier. */
    chemical_id?: string,
    /** CAS identifier for the chemical. */
    cas_id?: string,
    /** Free-text name for a chemical or vehicle that could not be resolved to a standardized identifier. */
    unrecognized_chemical_name?: string,
    /** Human-readable name(s) for the chemical (non-CURIE), used for display and search. The canonical identity is chemical_id. */
    synonyms?: string[],
    /** The manufacturer or supplier of the chemical. */
    manufacturer?: string,
    /** Free-text name for a manufacturer or supplier that is not in the controlled ManufacturerEnum list. */
    unrecognized_manufacturer_name?: string,
    /** The dose or concentration of the chemical to which the subject was exposed to. */
    concentration?: QuantityValue,
    /** Additional comments. */
    comment?: string,
}


/**
 * An image recorded during an observation.
 */
export interface Image extends ZappEntity {
    /** The factor by which a microscope enlarges the apparent size of a subject compared to its actual size. */
    magnification?: string,
    /** The level of detail in the image. */
    resolution?: string,
    /** Scale bar information, including the physical length it represents and the unit of measurement. */
    scale_bar?: string,
    /** Whether the image shows the entire organism or only a region, organ, or structure. Phenotype annotations on a partial-organism image should be limited to what is visible in the imaged region. */
    image_scope?: string,
    /** An image of a control group selected for visual comparison with this image. */
    control_images?: ImageId[],
}


/**
 * A phenotype ontology term from the Zebrafish Phenotype ontology (ZP). Named by its id; the server takes its label from the ontology.
 */
export interface PhenotypeTerm extends OntologyEntity {
    /** The URI of the phenotype ontology term. */
    term_uri: string,
    /** The human-readable label of the ontology term. */
    term_label?: string,
}


/**
 * An exposure-type term from the Environmental Conditions, Treatments and Exposures Ontology (ECTO). Named by its id; the server takes its label from the ontology.
 */
export interface ExposureType extends OntologyEntity {
    /** The URI of the phenotype ontology term. */
    term_uri: string,
    /** The human-readable label of the ontology term. */
    term_label?: string,
}


/**
 * A zebrafish line as the curator describes it: alleles on a wild-type background, plus any transient reagents injected into the embryos. The server sets fish_zfin_id and genotype_zfin_id when the fish is saved, by matching the description against ZFIN's registered records; they are absent when ZFIN has no such record.
 */
export interface Fish extends ZappEntity {
    /** ZFIN's id for the registered fish this description matches (ZDB-FISH-…), when it matches one. */
    fish_zfin_id?: string,
    /** ZFIN's id for the registered genotype this description matches (ZDB-GENO-…), when it matches one. */
    genotype_zfin_id?: string,
    /** The wild-type line the fish is kept on, as ZFIN's genotype id for that line (ZDB-GENO-…). Picked from ZFIN's wild-type lines. */
    background_zfin_id?: string,
    /** The wild-type line's name as ZFIN abbreviates it, e.g. AB, TU, TL. */
    background_name?: string,
    /** The alleles the fish carries, mutant and transgenic alike, in the order the curator gave them. */
    alleles?: Allele[],
    /** The reagents injected into the embryos. */
    transient_reagents?: TransientReagent[],
    /** Free text for what the structured description cannot say: a line ZFIN has not registered, or how the fish differs from the record it matched. */
    line_description?: string,
}


/**
 * An allele the fish carries, mutant or transgenic: the gene it alters or the construct it holds, and its zygosity in the fish and, when known, the parents. ``alteration_type`` says which kind it is.
 */
export interface Allele extends ZappEntity {
    /** ZFIN's id for the allele (ZDB-ALT-…). */
    allele_zfin_id?: string,
    /** The allele's designation as ZFIN writes it, e.g. ti282a, fh111, w200Tg. */
    allele_symbol: string,
    /** The kind of sequence alteration the allele is. */
    alteration_type?: string,
    /** ZFIN's id for the gene the allele affects (ZDB-GENE-…); for a transgenic insertion, the construct's driver or reporter gene when ZFIN records one. */
    affected_gene_zfin_id?: string,
    /** The symbol of the gene the allele affects, e.g. fgf8a. */
    affected_gene_symbol?: string,
    /** ZFIN's id for the construct a transgenic insertion holds (ZDB-TGCONSTRCT-…). Absent for a mutant allele. */
    construct_zfin_id?: string,
    /** The construct's name as ZFIN writes it, e.g. Tg(mpeg1:YFP). */
    construct_name?: string,
    /** The allele's zygosity in the fish. ZFIN records unknown zygosity as a value, and so does this. */
    zygosity: string,
    /** The allele's zygosity in the mother. Absent when not recorded. */
    mother_zygosity?: string,
    /** The allele's zygosity in the father. Absent when not recorded. */
    father_zygosity?: string,
}


/**
 * A sequence-targeting reagent injected into the embryos (a morpholino, CRISPR or TALEN). Transient and not heritable, so part of the fish and not of its genotype. Dose and injection stage belong to the experiment.
 */
export interface TransientReagent extends ZappEntity {
    /** ZFIN's id for the reagent (ZDB-MRPHLNO-, ZDB-CRISPR- or ZDB-TALEN-…). */
    reagent_zfin_id?: string,
    /** The reagent's name as ZFIN writes it, e.g. MO1-fgf8a. */
    reagent_symbol: string,
    /** What kind of reagent it is. */
    reagent_type?: string,
    /** ZFIN's id for the gene the allele affects (ZDB-GENE-…); for a transgenic insertion, the construct's driver or reporter gene when ZFIN records one. */
    affected_gene_zfin_id?: string,
    /** The symbol of the gene the allele affects, e.g. fgf8a. */
    affected_gene_symbol?: string,
}


/**
 * A named collection of users that have shared editing access.
 */
export interface ResearchGroup extends ZappEntity {
    /** Name or label of an entity. */
    name: string,
}


/**
 * Membership of an ORCID identity in a research group.
 */
export interface ResearchGroupMember extends ZappEntity {
    /** The research group an entry belongs to. */
    research_group: ResearchGroupId,
    /** ORCID identifier of a research group member. */
    member: string,
    /** A member's permission level within a research group. */
    role: string,
    /** What a member does in the group, as free text, e.g. "PI" or "Lab manager". It grants nothing (role is what carries permissions) and is not unique within the group: two members can both be "Postdoc". At most 200 characters. */
    title?: string,
}


/**
 * A chemical a research group keeps on hand. Recorded once, then reused to pre-fill curation instead of re-searching the chemical each time. An entry is one stock on the shelf: the same chemical from two suppliers is two entries, so both can be picked while a group transitions between suppliers.
 */
export interface ChemicalCabinetEntry extends ZappEntity {
    /** The research group an entry belongs to. */
    research_group: ResearchGroupId,
    /** The chemical's ChEBI identifier. */
    chemical_id: string,
    /** What the group calls this chemical, e.g. "BPA stock". Optional; when given it is what the chemical is listed under when pre-filling a submission, and no two entries in the group may share it. */
    nickname?: string,
    /** The supplier this stock comes from. Optional, and part of the cabinet grain: entries for the same chemical are told apart by it. */
    manufacturer?: string,
    /** Free-text name for a manufacturer or supplier that is not in the controlled ManufacturerEnum list. */
    unrecognized_manufacturer_name?: string,
    /** The vehicle the group habitually delivers this chemical in, offered as a pre-fill default and corrected per submission like any other. other_not_listed is not accepted here, because the entry has no slot to name an unlisted vehicle with. */
    vehicle_type?: string,
}


/**
 * A fish line a research group maintains. Recorded once, then reused to pre-fill curation instead of re-searching the line each time.
 */
export interface FishTankEntry extends ZappEntity {
    /** The research group an entry belongs to. */
    research_group: ResearchGroupId,
    /** The fish line the group maintains. */
    fish: Fish,
    /** What the group calls this line, e.g. "our fli1 reporter". Optional; when given it is what the line is listed under when pre-filling a submission, and no two entries in the group may share it. */
    nickname?: string,
}


/**
 * A value of an attribute that is quantitative and measurable, expressed as a combination of a unit and a numeric value
 */
export interface QuantityValue {
    /** The unit of the quantity value. */
    unit?: string,
    /** The numeric value of the quantity value. */
    numeric_value: number,
}


/**
 * The reported age of the fish since fertilization, expressed in the original unit.
 */
export interface DevelopmentalTime extends QuantityValue {
}



