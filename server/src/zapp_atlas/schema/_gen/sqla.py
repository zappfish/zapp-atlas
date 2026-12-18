# GENERATED FILE. DO NOT EDIT.
from __future__ import annotations

from datetime import date, datetime, time
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Integer,
    Numeric,
    Text,
    Time,
)
from sqlalchemy.ext.associationproxy import AssociationProxy, association_proxy
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


metadata = Base.metadata


class ZappEntity(Base):
    """
    Internal entities with auto-generated integer IDs.
    """

    __tablename__ = "ZappEntity"

    id: Mapped[int] = mapped_column(Integer(), primary_key=True)

    def __repr__(self):
        return f"ZappEntity(id={self.id},)"


class OntologyEntity(Base):
    """
    Entities representing ontology terms with URI identifiers.
    """

    __tablename__ = "OntologyEntity"

    id: Mapped[int] = mapped_column(Integer(), primary_key=True, autoincrement=True)

    def __repr__(self):
        return f"OntologyEntity(id={self.id},)"


class QuantityValue(Base):
    """
    A value of an attribute that is quantitative and measurable, expressed as a combination of a unit and a numeric value
    """

    __tablename__ = "QuantityValue"

    id: Mapped[int] = mapped_column(Integer(), primary_key=True, autoincrement=True)
    unit: Mapped[str | None] = mapped_column(Text())
    numeric_value: Mapped[float] = mapped_column(Float())

    def __repr__(self):
        return f"QuantityValue(id={self.id},unit={self.unit},numeric_value={self.numeric_value},)"


class StudyAnnotators(Base):
    """
    None
    """

    __tablename__ = "Study_annotators"

    Study_id: Mapped[int] = mapped_column(Integer(), ForeignKey("Study.id"), primary_key=True)
    annotators: Mapped[str] = mapped_column(Text(), primary_key=True)

    def __repr__(self):
        return f"Study_annotators(Study_id={self.Study_id},annotators={self.annotators},)"


class ObservationControls(Base):
    """
    None
    """

    __tablename__ = "Observation_controls"

    Observation_id: Mapped[int] = mapped_column(Integer(), ForeignKey("Observation.id"), primary_key=True)
    controls_id: Mapped[int] = mapped_column(Integer(), ForeignKey("TreatmentGroup.id"), primary_key=True)

    def __repr__(self):
        return f"Observation_controls(Observation_id={self.Observation_id},controls_id={self.controls_id},)"


class StressorChemicalSynonyms(Base):
    """
    None
    """

    __tablename__ = "StressorChemical_synonyms"

    StressorChemical_id: Mapped[int] = mapped_column(Integer(), ForeignKey("StressorChemical.id"), primary_key=True)
    synonyms: Mapped[str] = mapped_column(Text(), primary_key=True)

    def __repr__(self):
        return f"StressorChemical_synonyms(StressorChemical_id={self.StressorChemical_id},synonyms={self.synonyms},)"


class VehicleSynonyms(Base):
    """
    None
    """

    __tablename__ = "Vehicle_synonyms"

    Vehicle_id: Mapped[int] = mapped_column(Integer(), ForeignKey("Vehicle.id"), primary_key=True)
    synonyms: Mapped[str] = mapped_column(Text(), primary_key=True)

    def __repr__(self):
        return f"Vehicle_synonyms(Vehicle_id={self.Vehicle_id},synonyms={self.synonyms},)"


class ImageControlImages(Base):
    """
    None
    """

    __tablename__ = "Image_control_images"

    Image_id: Mapped[int] = mapped_column(Integer(), ForeignKey("Image.id"), primary_key=True)
    control_images_id: Mapped[int] = mapped_column(Integer(), ForeignKey("Image.id"), primary_key=True)

    def __repr__(self):
        return f"Image_control_images(Image_id={self.Image_id},control_images_id={self.control_images_id},)"


class Study(ZappEntity):
    """
    A toxicological investigation, including the experimental conditions and phenotypic outcomes, with information provenance.
    """

    __tablename__ = "Study"

    status: Mapped[str] = mapped_column(Enum('draft', 'published', name='StudyStatusEnum'))
    publication: Mapped[str | None] = mapped_column(Text())
    nickname: Mapped[str | None] = mapped_column(Text())
    description: Mapped[str | None] = mapped_column(Text())
    lab: Mapped[str | None] = mapped_column(Text())
    id: Mapped[int] = mapped_column(Integer(), primary_key=True)
    research_group_id: Mapped[int] = mapped_column(Integer(), ForeignKey("ResearchGroup.id"))
    research_group: Mapped[ResearchGroup | None] = relationship(foreign_keys=[research_group_id])

    # One-To-Many: OneToAnyMapping(source_class='Study', source_slot='experiments', mapping_type=None, target_class='Experiment', target_slot='Study_id', join_class=None, uses_join_table=None, multivalued=False)
    experiments: Mapped[list[Experiment]] = relationship(foreign_keys="[Experiment.Study_id]")

    annotators_rel: Mapped[list[StudyAnnotators]] = relationship()
    annotators: AssociationProxy[list[str]] = association_proxy(
        "annotators_rel",
        "annotators",
        creator=lambda x_: StudyAnnotators(annotators=x_),
    )

    def __repr__(self):
        return f"Study(status={self.status},publication={self.publication},nickname={self.nickname},description={self.description},lab={self.lab},id={self.id},research_group_id={self.research_group_id},)"

    __mapper_args__ = {"concrete": True}


class Experiment(ZappEntity):
    """
    A researcher-defined collection of treatment groups within a study, including any associated controls.
    """

    __tablename__ = "Experiment"

    name: Mapped[str | None] = mapped_column(Text())
    id: Mapped[int] = mapped_column(Integer(), primary_key=True)
    Study_id: Mapped[int | None] = mapped_column(Integer(), ForeignKey("Study.id"))

    # One-To-Many: OneToAnyMapping(source_class='Experiment', source_slot='treatment_groups', mapping_type=None, target_class='TreatmentGroup', target_slot='Experiment_id', join_class=None, uses_join_table=None, multivalued=False)
    treatment_groups: Mapped[list[TreatmentGroup]] = relationship(foreign_keys="[TreatmentGroup.Experiment_id]", order_by="TreatmentGroup.position, TreatmentGroup.id")

    def __repr__(self):
        return f"Experiment(name={self.name},id={self.id},Study_id={self.Study_id},)"

    __mapper_args__ = {"concrete": True}


class TreatmentGroup(ZappEntity):
    """
    A group of fish studied together under the same experimental conditions. A treatment group may serve as a control and may receive no exposure.
    """

    __tablename__ = "TreatmentGroup"

    position: Mapped[int] = mapped_column(Integer(), default=0)

    standard_rearing_condition: Mapped[bool | None] = mapped_column(Boolean())
    rearing_condition_comment: Mapped[str | None] = mapped_column(Text())
    control_type: Mapped[str | None] = mapped_column(Enum('negative_control', 'vehicle_control', name='ControlTypeEnum'))
    id: Mapped[int] = mapped_column(Integer(), primary_key=True)
    Experiment_id: Mapped[int | None] = mapped_column(Integer(), ForeignKey("Experiment.id"))
    fish_id: Mapped[int | None] = mapped_column(Integer(), ForeignKey("Fish.id"))
    fish: Mapped[Fish | None] = relationship(foreign_keys=[fish_id])

    # One-To-Many: OneToAnyMapping(source_class='TreatmentGroup', source_slot='exposures', mapping_type=None, target_class='ExposureEvent', target_slot='TreatmentGroup_id', join_class=None, uses_join_table=None, multivalued=False)
    exposures: Mapped[list[ExposureEvent]] = relationship(foreign_keys="[ExposureEvent.TreatmentGroup_id]", order_by="ExposureEvent.position, ExposureEvent.id")

    # One-To-Many: OneToAnyMapping(source_class='TreatmentGroup', source_slot='observations', mapping_type=None, target_class='Observation', target_slot='TreatmentGroup_id', join_class=None, uses_join_table=None, multivalued=False)
    observations: Mapped[list[Observation]] = relationship(foreign_keys="[Observation.TreatmentGroup_id]", order_by="Observation.position, Observation.id")

    def __repr__(self):
        return f"TreatmentGroup(standard_rearing_condition={self.standard_rearing_condition},rearing_condition_comment={self.rearing_condition_comment},control_type={self.control_type},id={self.id},Experiment_id={self.Experiment_id},fish_id={self.fish_id},)"

    __mapper_args__ = {"concrete": True}


class Observation(ZappEntity):
    """
    What was observed in a treatment group at a particular time: phenotypes, images or both. Its timing places it within the group's exposure history without implying a causal relationship.
    """

    __tablename__ = "Observation"

    position: Mapped[int] = mapped_column(Integer(), default=0)

    stage: Mapped[str | None] = mapped_column(Text())
    id: Mapped[int] = mapped_column(Integer(), primary_key=True)
    TreatmentGroup_id: Mapped[int | None] = mapped_column(Integer(), ForeignKey("TreatmentGroup.id"))
    time_id: Mapped[int | None] = mapped_column(Integer(), ForeignKey("DevelopmentalTime.id"))
    time: Mapped[DevelopmentalTime | None] = relationship(foreign_keys=[time_id])

    # One-To-Many: OneToAnyMapping(source_class='Observation', source_slot='phenotypes', mapping_type=None, target_class='Phenotype', target_slot='Observation_id', join_class=None, uses_join_table=None, multivalued=False)
    phenotypes: Mapped[list[Phenotype]] = relationship(foreign_keys="[Phenotype.Observation_id]")

    # One-To-Many: OneToAnyMapping(source_class='Observation', source_slot='images', mapping_type=None, target_class='Image', target_slot='Observation_id', join_class=None, uses_join_table=None, multivalued=False)
    images: Mapped[list[Image]] = relationship(foreign_keys="[Image.Observation_id]")

    # ManyToMany
    controls: Mapped[list[TreatmentGroup]] = relationship(secondary="Observation_controls")

    def __repr__(self):
        return f"Observation(stage={self.stage},id={self.id},TreatmentGroup_id={self.TreatmentGroup_id},time_id={self.time_id},)"

    __mapper_args__ = {"concrete": True}


class Phenotype(ZappEntity):
    """
    A measurable or visible trait observed in the fish.
    """

    __tablename__ = "Phenotype"

    prevalence: Mapped[float | None] = mapped_column(Float())
    severity: Mapped[str | None] = mapped_column(Enum('mild', 'moderate', 'severe', name='SeverityEnum'))
    id: Mapped[int] = mapped_column(Integer(), primary_key=True)
    Observation_id: Mapped[int | None] = mapped_column(Integer(), ForeignKey("Observation.id"))
    phenotype_term_id_term_uri: Mapped[str | None] = mapped_column(Text(), ForeignKey("PhenotypeTerm.term_uri"))
    phenotype_term_id: Mapped[PhenotypeTerm | None] = relationship(foreign_keys=[phenotype_term_id_term_uri])

    def __repr__(self):
        return f"Phenotype(prevalence={self.prevalence},severity={self.severity},id={self.id},Observation_id={self.Observation_id},phenotype_term_id_term_uri={self.phenotype_term_id_term_uri},)"

    __mapper_args__ = {"concrete": True}


class ExposureEvent(ZappEntity):
    """
    An exposure of a treatment group to one or more stressors, a vehicle, or a combination of the two.
    """

    __tablename__ = "ExposureEvent"

    position: Mapped[int] = mapped_column(Integer(), default=0)

    route: Mapped[str | None] = mapped_column(Enum('aquatic_environment', 'ingestion', 'gavage', 'injection', name='ExposureRouteEnum'))
    exposure_start_stage: Mapped[str | None] = mapped_column(Text())
    exposure_end_stage: Mapped[str | None] = mapped_column(Text())
    comment: Mapped[str | None] = mapped_column(Text())
    additional_exposure_condition: Mapped[str | None] = mapped_column(Text())
    id: Mapped[int] = mapped_column(Integer(), primary_key=True)
    TreatmentGroup_id: Mapped[int | None] = mapped_column(Integer(), ForeignKey("TreatmentGroup.id"))
    regimen_id: Mapped[int | None] = mapped_column(Integer(), ForeignKey("Regimen.id"))
    regimen: Mapped[Regimen | None] = relationship(foreign_keys=[regimen_id])
    exposure_start_time_id: Mapped[int | None] = mapped_column(Integer(), ForeignKey("DevelopmentalTime.id"))
    exposure_start_time: Mapped[DevelopmentalTime | None] = relationship(foreign_keys=[exposure_start_time_id])
    exposure_end_time_id: Mapped[int | None] = mapped_column(Integer(), ForeignKey("DevelopmentalTime.id"))
    exposure_end_time: Mapped[DevelopmentalTime | None] = relationship(foreign_keys=[exposure_end_time_id])
    exposure_type_term_uri: Mapped[str | None] = mapped_column(Text(), ForeignKey("ExposureType.term_uri"))
    exposure_type: Mapped[ExposureType | None] = relationship(foreign_keys=[exposure_type_term_uri])

    # One-To-Many: OneToAnyMapping(source_class='ExposureEvent', source_slot='stressors', mapping_type=None, target_class='StressorChemical', target_slot='ExposureEvent_id', join_class=None, uses_join_table=None, multivalued=False)
    stressors: Mapped[list[StressorChemical]] = relationship(foreign_keys="[StressorChemical.ExposureEvent_id]")

    # One-To-Many: OneToAnyMapping(source_class='ExposureEvent', source_slot='vehicles', mapping_type=None, target_class='Vehicle', target_slot='ExposureEvent_id', join_class=None, uses_join_table=None, multivalued=False)
    vehicles: Mapped[list[Vehicle]] = relationship(foreign_keys="[Vehicle.ExposureEvent_id]")

    def __repr__(self):
        return f"ExposureEvent(route={self.route},exposure_start_stage={self.exposure_start_stage},exposure_end_stage={self.exposure_end_stage},comment={self.comment},additional_exposure_condition={self.additional_exposure_condition},id={self.id},TreatmentGroup_id={self.TreatmentGroup_id},regimen_id={self.regimen_id},exposure_start_time_id={self.exposure_start_time_id},exposure_end_time_id={self.exposure_end_time_id},exposure_type_term_uri={self.exposure_type_term_uri},)"

    __mapper_args__ = {"concrete": True}


class Regimen(ZappEntity):
    """
    The schedule and pattern of an exposure event.
    """

    __tablename__ = "Regimen"

    exposure_regimen_type: Mapped[str | None] = mapped_column(Enum('single', 'continuous', 'repeated', name='ExposureRegimenTypeEnum'))
    number_of_individual_exposure: Mapped[int | None] = mapped_column(Integer())
    id: Mapped[int] = mapped_column(Integer(), primary_key=True)
    interval_between_individual_exposures_id: Mapped[int | None] = mapped_column(Integer(), ForeignKey("QuantityValue.id"))
    interval_between_individual_exposures: Mapped[QuantityValue | None] = relationship(foreign_keys=[interval_between_individual_exposures_id])
    total_exposure_duration_id: Mapped[int | None] = mapped_column(Integer(), ForeignKey("QuantityValue.id"))
    total_exposure_duration: Mapped[QuantityValue | None] = relationship(foreign_keys=[total_exposure_duration_id])
    individual_exposure_duration_id: Mapped[int | None] = mapped_column(Integer(), ForeignKey("QuantityValue.id"))
    individual_exposure_duration: Mapped[QuantityValue | None] = relationship(foreign_keys=[individual_exposure_duration_id])

    def __repr__(self):
        return f"Regimen(exposure_regimen_type={self.exposure_regimen_type},number_of_individual_exposure={self.number_of_individual_exposure},id={self.id},interval_between_individual_exposures_id={self.interval_between_individual_exposures_id},total_exposure_duration_id={self.total_exposure_duration_id},individual_exposure_duration_id={self.individual_exposure_duration_id},)"

    __mapper_args__ = {"concrete": True}


class StressorChemical(ZappEntity):
    """
    A chemical whose effects on the subject are being investigated.
    """

    __tablename__ = "StressorChemical"

    chemical_id: Mapped[str | None] = mapped_column(Text())
    cas_id: Mapped[str | None] = mapped_column(Text())
    unrecognized_chemical_name: Mapped[str | None] = mapped_column(Text())
    manufacturer: Mapped[str | None] = mapped_column(Enum('sigma_aldrich', 'merck_kgaa', 'millipore_sigma', 'thermo_fisher_scientific', 'fisher_scientific', 'avantor', 'vwr', 'new_england_biolabs', 'bio_rad_laboratories', 'promega_corporation', 'corning_life_sciences', 'lonza_group', 'tocris_bioscience', 'cayman_chemical_company', 'selleck_chemicals', 'medchemexpress', 'enzo_life_sciences', 'aquaneering_inc', 'pentair_aquatic_eco_systems', 'tecniplast', 'zebrafish_international_resource_center', 'tokyo_chemical_industry', 'alfa_aesar', 'acros_organics', 'honeywell', 'abcam', 'cell_signaling_technology', 'genscript', 'addgene', 'thomas_scientific', 'cole_parmer', 'other_not_listed', name='ManufacturerEnum'))
    unrecognized_manufacturer_name: Mapped[str | None] = mapped_column(Text())
    comment: Mapped[str | None] = mapped_column(Text())
    id: Mapped[int] = mapped_column(Integer(), primary_key=True)
    ExposureEvent_id: Mapped[int | None] = mapped_column(Integer(), ForeignKey("ExposureEvent.id"))
    concentration_id: Mapped[int | None] = mapped_column(Integer(), ForeignKey("QuantityValue.id"))
    concentration: Mapped[QuantityValue | None] = relationship(foreign_keys=[concentration_id])

    synonyms_rel: Mapped[list[StressorChemicalSynonyms]] = relationship()
    synonyms: AssociationProxy[list[str]] = association_proxy(
        "synonyms_rel",
        "synonyms",
        creator=lambda x_: StressorChemicalSynonyms(synonyms=x_),
    )

    def __repr__(self):
        return f"StressorChemical(chemical_id={self.chemical_id},cas_id={self.cas_id},unrecognized_chemical_name={self.unrecognized_chemical_name},manufacturer={self.manufacturer},unrecognized_manufacturer_name={self.unrecognized_manufacturer_name},comment={self.comment},id={self.id},ExposureEvent_id={self.ExposureEvent_id},concentration_id={self.concentration_id},)"

    __mapper_args__ = {"concrete": True}


class Vehicle(ZappEntity):
    """
    A substance or medium used to deliver a stressor or administered on its own.
    """

    __tablename__ = "Vehicle"

    vehicle_type: Mapped[str] = mapped_column(Enum('acetone', 'acetonitrile', 'bsa', 'butanone_mek', 'cyclodextrin_hpbcd', 'dimethyl_formamide', 'dmso', 'embryonic_media', 'ethanol', 'glycerol', 'isopropanol', 'methanol', 'methylcellulose', 'pbs', 'polyethylene_glycol', 'propylene_glycol', 'solketal', 'water', 'other_not_listed', name='VehicleEnum'))
    chemical_id: Mapped[str | None] = mapped_column(Text())
    cas_id: Mapped[str | None] = mapped_column(Text())
    unrecognized_chemical_name: Mapped[str | None] = mapped_column(Text())
    manufacturer: Mapped[str | None] = mapped_column(Enum('sigma_aldrich', 'merck_kgaa', 'millipore_sigma', 'thermo_fisher_scientific', 'fisher_scientific', 'avantor', 'vwr', 'new_england_biolabs', 'bio_rad_laboratories', 'promega_corporation', 'corning_life_sciences', 'lonza_group', 'tocris_bioscience', 'cayman_chemical_company', 'selleck_chemicals', 'medchemexpress', 'enzo_life_sciences', 'aquaneering_inc', 'pentair_aquatic_eco_systems', 'tecniplast', 'zebrafish_international_resource_center', 'tokyo_chemical_industry', 'alfa_aesar', 'acros_organics', 'honeywell', 'abcam', 'cell_signaling_technology', 'genscript', 'addgene', 'thomas_scientific', 'cole_parmer', 'other_not_listed', name='ManufacturerEnum'))
    unrecognized_manufacturer_name: Mapped[str | None] = mapped_column(Text())
    comment: Mapped[str | None] = mapped_column(Text())
    id: Mapped[int] = mapped_column(Integer(), primary_key=True)
    ExposureEvent_id: Mapped[int | None] = mapped_column(Integer(), ForeignKey("ExposureEvent.id"))
    concentration_id: Mapped[int | None] = mapped_column(Integer(), ForeignKey("QuantityValue.id"))
    concentration: Mapped[QuantityValue | None] = relationship(foreign_keys=[concentration_id])

    synonyms_rel: Mapped[list[VehicleSynonyms]] = relationship()
    synonyms: AssociationProxy[list[str]] = association_proxy(
        "synonyms_rel",
        "synonyms",
        creator=lambda x_: VehicleSynonyms(synonyms=x_),
    )

    def __repr__(self):
        return f"Vehicle(vehicle_type={self.vehicle_type},chemical_id={self.chemical_id},cas_id={self.cas_id},unrecognized_chemical_name={self.unrecognized_chemical_name},manufacturer={self.manufacturer},unrecognized_manufacturer_name={self.unrecognized_manufacturer_name},comment={self.comment},id={self.id},ExposureEvent_id={self.ExposureEvent_id},concentration_id={self.concentration_id},)"

    __mapper_args__ = {"concrete": True}


class Image(ZappEntity):
    """
    An image recorded during an observation.
    """

    __tablename__ = "Image"

    magnification: Mapped[str | None] = mapped_column(Text())
    resolution: Mapped[str | None] = mapped_column(Text())
    scale_bar: Mapped[str | None] = mapped_column(Text())
    image_scope: Mapped[str | None] = mapped_column(Enum('whole_organism', 'partial_organism', name='ImageScopeEnum'))
    id: Mapped[int] = mapped_column(Integer(), primary_key=True)
    Observation_id: Mapped[int | None] = mapped_column(Integer(), ForeignKey("Observation.id"))

    # ManyToMany
    control_images: Mapped[list[Image]] = relationship(secondary="Image_control_images", primaryjoin="Image.id == Image_control_images.c.Image_id", secondaryjoin="Image.id == Image_control_images.c.control_images_id")

    def __repr__(self):
        return f"Image(magnification={self.magnification},resolution={self.resolution},scale_bar={self.scale_bar},image_scope={self.image_scope},id={self.id},Observation_id={self.Observation_id},)"

    __mapper_args__ = {"concrete": True}


class PhenotypeTerm(OntologyEntity):
    """
    A phenotype ontology term from the Zebrafish Phenotype ontology (ZP). Named by its id; the server takes its label from the ontology.
    """

    __tablename__ = "PhenotypeTerm"

    term_uri: Mapped[str] = mapped_column(Text(), primary_key=True)
    term_label: Mapped[str] = mapped_column(Text(), primary_key=True)

    def __repr__(self):
        return f"PhenotypeTerm(term_uri={self.term_uri},term_label={self.term_label},)"

    __mapper_args__ = {"concrete": True}


class ExposureType(OntologyEntity):
    """
    An exposure-type term from the Environmental Conditions, Treatments and Exposures Ontology (ECTO). Named by its id; the server takes its label from the ontology.
    """

    __tablename__ = "ExposureType"

    term_uri: Mapped[str] = mapped_column(Text(), primary_key=True)
    term_label: Mapped[str] = mapped_column(Text(), primary_key=True)

    def __repr__(self):
        return f"ExposureType(term_uri={self.term_uri},term_label={self.term_label},)"

    __mapper_args__ = {"concrete": True}


class Fish(ZappEntity):
    """
    A zebrafish line as the curator describes it: alleles on a wild-type background, plus any transient reagents injected into the embryos. The server sets fish_zfin_id and genotype_zfin_id when the fish is saved, by matching the description against ZFIN's registered records; they are absent when ZFIN has no such record.
    """

    __tablename__ = "Fish"

    fish_zfin_id: Mapped[str | None] = mapped_column(Text())
    genotype_zfin_id: Mapped[str | None] = mapped_column(Text())
    background_zfin_id: Mapped[str | None] = mapped_column(Text())
    background_name: Mapped[str | None] = mapped_column(Text())
    line_description: Mapped[str | None] = mapped_column(Text())
    id: Mapped[int] = mapped_column(Integer(), primary_key=True)

    # One-To-Many: OneToAnyMapping(source_class='Fish', source_slot='alleles', mapping_type=None, target_class='Allele', target_slot='Fish_id', join_class=None, uses_join_table=None, multivalued=False)
    alleles: Mapped[list[Allele]] = relationship(foreign_keys="[Allele.Fish_id]")

    # One-To-Many: OneToAnyMapping(source_class='Fish', source_slot='transient_reagents', mapping_type=None, target_class='TransientReagent', target_slot='Fish_id', join_class=None, uses_join_table=None, multivalued=False)
    transient_reagents: Mapped[list[TransientReagent]] = relationship(foreign_keys="[TransientReagent.Fish_id]")

    def __repr__(self):
        return f"Fish(fish_zfin_id={self.fish_zfin_id},genotype_zfin_id={self.genotype_zfin_id},background_zfin_id={self.background_zfin_id},background_name={self.background_name},line_description={self.line_description},id={self.id},)"

    __mapper_args__ = {"concrete": True}


class Allele(ZappEntity):
    """
    An allele the fish carries, mutant or transgenic: the gene it alters or the construct it holds, and its zygosity in the fish and, when known, the parents. ``alteration_type`` says which kind it is.
    """

    __tablename__ = "Allele"

    allele_zfin_id: Mapped[str | None] = mapped_column(Text())
    allele_symbol: Mapped[str] = mapped_column(Text())
    alteration_type: Mapped[str | None] = mapped_column(Enum('point_mutation', 'substitution', 'deletion', 'insertion', 'indel', 'mnv', 'inversion', 'duplication', 'transgenic_insertion', 'complex_substitution', 'deficiency', 'translocation', 'multiple_variants', 'unknown', name='SequenceAlterationTypeEnum'))
    affected_gene_zfin_id: Mapped[str | None] = mapped_column(Text())
    affected_gene_symbol: Mapped[str | None] = mapped_column(Text())
    construct_zfin_id: Mapped[str | None] = mapped_column(Text())
    construct_name: Mapped[str | None] = mapped_column(Text())
    zygosity: Mapped[str] = mapped_column(Enum('unknown', 'heterozygous', 'homozygous', 'complex', name='ZygosityEnum'))
    mother_zygosity: Mapped[str | None] = mapped_column(Enum('unknown', 'heterozygous', 'homozygous', 'complex', 'wild_type', name='ParentZygosityEnum'))
    father_zygosity: Mapped[str | None] = mapped_column(Enum('unknown', 'heterozygous', 'homozygous', 'complex', 'wild_type', name='ParentZygosityEnum'))
    id: Mapped[int] = mapped_column(Integer(), primary_key=True)
    Fish_id: Mapped[int | None] = mapped_column(Integer(), ForeignKey("Fish.id"))

    def __repr__(self):
        return f"Allele(allele_zfin_id={self.allele_zfin_id},allele_symbol={self.allele_symbol},alteration_type={self.alteration_type},affected_gene_zfin_id={self.affected_gene_zfin_id},affected_gene_symbol={self.affected_gene_symbol},construct_zfin_id={self.construct_zfin_id},construct_name={self.construct_name},zygosity={self.zygosity},mother_zygosity={self.mother_zygosity},father_zygosity={self.father_zygosity},id={self.id},Fish_id={self.Fish_id},)"

    __mapper_args__ = {"concrete": True}


class TransientReagent(ZappEntity):
    """
    A sequence-targeting reagent injected into the embryos (a morpholino, CRISPR or TALEN). Transient and not heritable, so part of the fish and not of its genotype. Dose and injection stage belong to the experiment.
    """

    __tablename__ = "TransientReagent"

    reagent_zfin_id: Mapped[str | None] = mapped_column(Text())
    reagent_symbol: Mapped[str] = mapped_column(Text())
    reagent_type: Mapped[str | None] = mapped_column(Enum('morpholino', 'crispr', 'talen', name='ReagentTypeEnum'))
    affected_gene_zfin_id: Mapped[str | None] = mapped_column(Text())
    affected_gene_symbol: Mapped[str | None] = mapped_column(Text())
    id: Mapped[int] = mapped_column(Integer(), primary_key=True)
    Fish_id: Mapped[int | None] = mapped_column(Integer(), ForeignKey("Fish.id"))

    def __repr__(self):
        return f"TransientReagent(reagent_zfin_id={self.reagent_zfin_id},reagent_symbol={self.reagent_symbol},reagent_type={self.reagent_type},affected_gene_zfin_id={self.affected_gene_zfin_id},affected_gene_symbol={self.affected_gene_symbol},id={self.id},Fish_id={self.Fish_id},)"

    __mapper_args__ = {"concrete": True}


class ResearchGroup(ZappEntity):
    """
    A named collection of users that have shared editing access.
    """

    __tablename__ = "ResearchGroup"

    name: Mapped[str] = mapped_column(Text())
    id: Mapped[int] = mapped_column(Integer(), primary_key=True)

    def __repr__(self):
        return f"ResearchGroup(name={self.name},id={self.id},)"

    __mapper_args__ = {"concrete": True}


class ResearchGroupMember(ZappEntity):
    """
    Membership of an ORCID identity in a research group.
    """

    __tablename__ = "ResearchGroupMember"

    member: Mapped[str] = mapped_column(Text())
    role: Mapped[str] = mapped_column(Enum('admin', 'member', name='ResearchGroupRoleEnum'))
    title: Mapped[str | None] = mapped_column(Text())
    id: Mapped[int] = mapped_column(Integer(), primary_key=True)
    research_group_id: Mapped[int] = mapped_column(Integer(), ForeignKey("ResearchGroup.id"))
    research_group: Mapped[ResearchGroup | None] = relationship(foreign_keys=[research_group_id])

    def __repr__(self):
        return f"ResearchGroupMember(member={self.member},role={self.role},title={self.title},id={self.id},research_group_id={self.research_group_id},)"

    __mapper_args__ = {"concrete": True}


class ChemicalCabinetEntry(ZappEntity):
    """
    A chemical a research group keeps on hand. Recorded once, then reused to pre-fill curation instead of re-searching the chemical each time. An entry is one stock on the shelf: the same chemical from two suppliers is two entries, so both can be picked while a group transitions between suppliers.
    """

    __tablename__ = "ChemicalCabinetEntry"

    chemical_id: Mapped[str] = mapped_column(Text())
    nickname: Mapped[str | None] = mapped_column(Text())
    manufacturer: Mapped[str | None] = mapped_column(Enum('sigma_aldrich', 'merck_kgaa', 'millipore_sigma', 'thermo_fisher_scientific', 'fisher_scientific', 'avantor', 'vwr', 'new_england_biolabs', 'bio_rad_laboratories', 'promega_corporation', 'corning_life_sciences', 'lonza_group', 'tocris_bioscience', 'cayman_chemical_company', 'selleck_chemicals', 'medchemexpress', 'enzo_life_sciences', 'aquaneering_inc', 'pentair_aquatic_eco_systems', 'tecniplast', 'zebrafish_international_resource_center', 'tokyo_chemical_industry', 'alfa_aesar', 'acros_organics', 'honeywell', 'abcam', 'cell_signaling_technology', 'genscript', 'addgene', 'thomas_scientific', 'cole_parmer', 'other_not_listed', name='ManufacturerEnum'))
    unrecognized_manufacturer_name: Mapped[str | None] = mapped_column(Text())
    vehicle_type: Mapped[str | None] = mapped_column(Enum('acetone', 'acetonitrile', 'bsa', 'butanone_mek', 'cyclodextrin_hpbcd', 'dimethyl_formamide', 'dmso', 'embryonic_media', 'ethanol', 'glycerol', 'isopropanol', 'methanol', 'methylcellulose', 'pbs', 'polyethylene_glycol', 'propylene_glycol', 'solketal', 'water', 'other_not_listed', name='VehicleEnum'))
    id: Mapped[int] = mapped_column(Integer(), primary_key=True)
    research_group_id: Mapped[int] = mapped_column(Integer(), ForeignKey("ResearchGroup.id"))
    research_group: Mapped[ResearchGroup | None] = relationship(foreign_keys=[research_group_id])

    def __repr__(self):
        return f"ChemicalCabinetEntry(chemical_id={self.chemical_id},nickname={self.nickname},manufacturer={self.manufacturer},unrecognized_manufacturer_name={self.unrecognized_manufacturer_name},vehicle_type={self.vehicle_type},id={self.id},research_group_id={self.research_group_id},)"

    __mapper_args__ = {"concrete": True}


class FishTankEntry(ZappEntity):
    """
    A fish line a research group maintains. Recorded once, then reused to pre-fill curation instead of re-searching the line each time.
    """

    __tablename__ = "FishTankEntry"

    nickname: Mapped[str | None] = mapped_column(Text())
    id: Mapped[int] = mapped_column(Integer(), primary_key=True)
    research_group_id: Mapped[int] = mapped_column(Integer(), ForeignKey("ResearchGroup.id"))
    research_group: Mapped[ResearchGroup | None] = relationship(foreign_keys=[research_group_id])
    fish_id: Mapped[int] = mapped_column(Integer(), ForeignKey("Fish.id"))
    fish: Mapped[Fish | None] = relationship(foreign_keys=[fish_id])

    def __repr__(self):
        return f"FishTankEntry(nickname={self.nickname},id={self.id},research_group_id={self.research_group_id},fish_id={self.fish_id},)"

    __mapper_args__ = {"concrete": True}


class DevelopmentalTime(QuantityValue):
    """
    The reported age of the fish since fertilization, expressed in the original unit.
    """

    __tablename__ = "DevelopmentalTime"

    id: Mapped[int] = mapped_column(Integer(), primary_key=True, autoincrement=True)
    unit: Mapped[str] = mapped_column(Enum('minute', 'hour', 'day', 'week', 'month', 'year', name='DevelopmentalTimeUnitEnum'))
    numeric_value: Mapped[float] = mapped_column(Float())

    def __repr__(self):
        return f"DevelopmentalTime(id={self.id},unit={self.unit},numeric_value={self.numeric_value},)"

    __mapper_args__ = {"concrete": True}

