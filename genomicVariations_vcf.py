from cyvcf2 import VCF
import json
from tqdm import tqdm
import glob
import re
import conf.conf as conf
from validators.ga4gh.vcf import Genomicvariations, LegacyVariation, SequenceLocation, SequenceInterval, Number, OntologyTerm, MolecularAttributes, FrequencyInPopulations, PopulationFrequency, Identifiers
from pymongo.errors import BulkWriteError
import hashlib
import argparse
from pydantic import ValidationError
import os
from validators.templates.populations import AllelePopulations, GenotypePopulations
from ga4gh.vrs.dataproxy import create_dataproxy
import subprocess
import yaml
from mongo_connection import build_mongo_database
from bff_writer import open_bff_writer

BATCH_SIZE = 10000

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

GENOMIC_VARIATIONS_SCHEMA = os.path.join(
    BASE_DIR,
    "files",
    "deref_schemas",
    "genomicVariations.json"
)

TEMPLATE_FILE = os.path.join(
    BASE_DIR,
    "pipelines",
    "default",
    "templates",
    "template.json"
)

MOLECULAREFFECTS_FILE = os.path.join(
    BASE_DIR,
    "pipelines",
    "default",
    "templates",
    "moleculareffects.json" or "molecularEffects.json"
)

GRCH38_FILE = os.path.join(
    BASE_DIR,
    "vrs",
    "sequence_id",
    "GRCh38.yml"
)

GRCH37_FILE = os.path.join(
    BASE_DIR,
    "vrs",
    "sequence_id",
    "GRCh37.yml"
)

seqrepo_rest_service_url = "seqrepo+https://services.genomicmedlab.org/seqrepo"
try:
    seqrepo_dataproxy = create_dataproxy(uri=seqrepo_rest_service_url)
except Exception:
    seqrepo_dataproxy = None

db = build_mongo_database()

with open(GENOMIC_VARIATIONS_SCHEMA) as json_file:
    dict_properties = json.load(json_file)

try:
    with open(TEMPLATE_FILE) as template_file:
        template = json.load(template_file)
        if template["template"]==False:
            template=None
except Exception:
    template = None

try:
    with open(MOLECULAREFFECTS_FILE) as molecularEffects_file:
        moleculareffects_ontologies = json.load(molecularEffects_file)
except Exception:
    moleculareffects_ontologies = []

def get_hash(string:str):
    return hashlib.sha256(string.encode("utf-8")).hexdigest()

def bulk_write_ops(bulk_error):
    details = getattr(bulk_error, "details", None)
    if not isinstance(details, dict):
        return []

    write_errors = details.get("writeErrors", [])
    if not isinstance(write_errors, list):
        return []

    operations = []
    for entry in write_errors:
        if isinstance(entry, dict) and entry.get("op") is not None:
            operations.append(entry["op"])
    return operations

def process_alleles(allele_property):
    if allele_property == None:
        pass
    elif isinstance(allele_property, tuple):
        allele_property=list(allele_property)
        allele_property=allele_property[0]
    else:
        allele_property = float(allele_property)
    return allele_property

def population_info(info, population, key):
    """
    Value of the INFO field that ``key`` of a populations.json entry names
    """
    field = population.get(key,"")
    if field == "":
        return None
    return process_alleles(info.get(field))

def generate_molecular_attributes(moleculareffect_input):
    list_of_molecular_effects=[]
    if moleculareffect_input is not None:
        if  "&" in moleculareffect_input:
            moleculareffects=moleculareffect_input.split("&")
        else:
            moleculareffects=[moleculareffect_input]
        if moleculareffects_ontologies != []:
            for moleculareffect in moleculareffects:
                for ontology in moleculareffects_ontologies:
                    if ontology["label"] == moleculareffect:
                        list_of_molecular_effects.append(OntologyTerm(id=ontology["id"], label=ontology["label"]))
    return list_of_molecular_effects

def flush_variants(records, args, writer):
    """Write a batch of genomicVariations documents, returning how many were skipped.

    When ``writer`` is set the batch goes to the BFF output file, otherwise it is
    inserted into MongoDB as a single bulk operation.
    """
    if records == []:
        return 0
    if writer is not None:
        writer.write_many(records)
        return 0
    variants_errors=[]
    try:
        db.genomicVariations.insert_many(records, ordered=False)
    except BulkWriteError as BulkError:
        variants_errors.extend(bulk_write_ops(BulkError))
    for error in variants_errors:
        if args.verbosity == True:
            print("following duplicated variant found was skipped: {}".format(error))
    return len(variants_errors)

def flush_case_level_data(records, writer):
    """Write a batch of caseLevelData documents, merging any duplicate _id."""
    if records == []:
        return
    if writer is not None:
        writer.write_many(records)
        return
    catch_errors=[]
    try:
        db.caseLevelData.insert_many(records, ordered=False)
    except BulkWriteError as BulkError:
        catch_errors.extend(bulk_write_ops(BulkError))
    for caught_error in catch_errors:
        final_dict=caught_error
        caseLevelData_to_update=db.caseLevelData.find_one({"_id": caught_error["_id"]})
        if caseLevelData_to_update != {} and caseLevelData_to_update != None:
            for k, v in caseLevelData_to_update.items():
                final_dict[k]=v
            set_dict={}
            set_dict["$set"]=final_dict
            db.caseLevelData.update_one({"_id": caught_error["_id"]},set_dict)

def generate(dict_properties, args):
    """Open the BFF output writers (if any) for the run and convert every VCF.

    The writers are closed in a ``finally`` so a JSON array is always terminated,
    even if conversion raises part way through.
    """
    variants_writer=None
    case_level_writer=None
    if args.json == True:
        jsonl=getattr(args, 'jsonl', False)
        variants_writer=open_bff_writer(args.output, 'genomicVariations', jsonl)
        if args.caseLevelData == True:
            case_level_writer=open_bff_writer(args.output, 'caseLevelData', jsonl)
    try:
        return _generate(dict_properties, args, variants_writer, case_level_writer)
    finally:
        for writer in (variants_writer, case_level_writer):
            if writer is not None:
                writer.close()

def _generate(dict_properties, args, variants_writer, case_level_writer):
    POPULATIONS_FILE = os.path.join(
        BASE_DIR,
        args.populations
    )
    pipeline=None
    if args.alleleFrequency == True:
        try:
            with open(POPULATIONS_FILE) as pipeline_file:
                pipeline = json.load(pipeline_file)
        except Exception:
            pipeline = None
            print('{} not found, VCF is being processed without AF reads'.format(args.populations))
    if args.scanAndDelete == True and args.json == False:
        db.genomicVariations.delete_many({})
        print("Deleted all pre-existing variants in the database")
        if args.caseLevelData==True:
            db.caseLevelData.delete_many({})
            db.targets.delete_many({})
            print("Deleted all pre-existing caseLevelData and targets in the database")
    elif args.scanAndDelete == False and args.json == False:
        variants_found=db.genomicVariations.find_one({})
        if variants_found is not None:
            print("Variants found in the database before processing the VCF. The variants will be added to the pre-existing variants in the database")
        if args.caseLevelData==True:
            caseLevelData_found=db.caseLevelData.find_one({})
            if caseLevelData_found is not None:
                print("CaseLevelData found in the database before processing the VCF. The new caseLevelData will be added to the pre-existing caseLevelData in the database")
            targets_found=db.targets.find_one({})
            if targets_found is not None:
                print("targets found in the database before processing the VCF. The new targets will be added to the pre-existing targets in the database")

    if pipeline is not None and args.alleleFrequency == True:
        print("VCFs being processed with AF for populations!")
    if args.alleleCounts == True and pipeline is not None:
        AllelePopulations(**pipeline)
    elif pipeline is not None:
        GenotypePopulations(**pipeline)

    if pipeline is not None and args.alleleFrequency == True:
        list_of_population_headers=[]
        for population_item in pipeline["populations"]:
            list_of_population_headers.append(population_item["alleleFrequency"])
            if "alleleCount" in population_item:
                list_of_population_headers.append(population_item["alleleCount"])
            if "alleleNumber" in population_item:
                list_of_population_headers.append(population_item["alleleNumber"])
            if args.alleleCounts == False:
                if "genotypeHomozygous" in population_item:
                    list_of_population_headers.append(population_item["genotypeHomozygous"])
                if "genotypeHeterozygous" in population_item:
                    list_of_population_headers.append(population_item["genotypeHeterozygous"])
                if "genotypeHemizygous" in population_item:
                    list_of_population_headers.append(population_item["genotypeHemizygous"])
            else:
                if "alleleCountHomozygous" in population_item:
                    list_of_population_headers.append(population_item["alleleCountHomozygous"])
                if "alleleCountHeterozygous" in population_item:
                    list_of_population_headers.append(population_item["alleleCountHeterozygous"])
                if "alleleCountHemizygous" in population_item:
                    list_of_population_headers.append(population_item["alleleCountHemizygous"])
        list_of_population_headers=list(set(list_of_population_headers))
        list_of_existing_headers=[]
    total_dict =[]
    case_level_dict =[]
    number_variants=1
    if args.caseLevelData == True and args.json == False:
        try:
            db.create_collection(name="targets")
        except Exception:
            pass
        try:
            db.create_collection(name="caseLevelData")
        except Exception:
            pass
    skipped_counts=0
    for vcf_filename in glob.glob(args.input):
        print(vcf_filename)

        if args.referenceGenome == None:

            print('Executing refgenDetector, wait a few moments until the reference genome is inferred...')
            execution = [
            "refgenDetector -f {} -t VCF".format(vcf_filename)
            ]
            try:
                execute_refgenDetector = subprocess.check_output(
                    execution,
                    stderr=subprocess.STDOUT,
                    shell=True
                )
            except Exception:
                print("Could not determine reference genome for file {}, this VCF will not get processed".format(vcf_filename))
                continue

            execute_refgenDetector=execute_refgenDetector.decode("utf-8")
            if args.verbosity==True:
                print(execute_refgenDetector)

            refGen_complete = re.search(r"Inferred Reference genome:\s*(\S+)", execute_refgenDetector)

            if refGen_complete:
                refGen = refGen_complete.group(1)
                print("Found a valid reference genome: {} for file: {}".format(refGen, vcf_filename))
            else:
                print("Could not determine reference genome for file {}, this VCF will not get processed".format(vcf_filename))
                continue
        else:
            refGen = args.referenceGenome
            
        try:
            seqid1=seqrepo_dataproxy.translate_sequence_identifier("{}:1".format(refGen), "ga4gh")
            seqid2=seqrepo_dataproxy.translate_sequence_identifier("{}:2".format(refGen), "ga4gh")
            seqid3=seqrepo_dataproxy.translate_sequence_identifier("{}:3".format(refGen), "ga4gh")
            seqid4=seqrepo_dataproxy.translate_sequence_identifier("{}:4".format(refGen), "ga4gh")
            seqid5=seqrepo_dataproxy.translate_sequence_identifier("{}:5".format(refGen), "ga4gh")
            seqid6=seqrepo_dataproxy.translate_sequence_identifier("{}:6".format(refGen), "ga4gh")
            seqid7=seqrepo_dataproxy.translate_sequence_identifier("{}:7".format(refGen), "ga4gh")
            seqid8=seqrepo_dataproxy.translate_sequence_identifier("{}:8".format(refGen), "ga4gh")
            seqid9=seqrepo_dataproxy.translate_sequence_identifier("{}:9".format(refGen), "ga4gh")
            seqid10=seqrepo_dataproxy.translate_sequence_identifier("{}:10".format(refGen), "ga4gh")
            seqid11=seqrepo_dataproxy.translate_sequence_identifier("{}:11".format(refGen), "ga4gh")
            seqid12=seqrepo_dataproxy.translate_sequence_identifier("{}:12".format(refGen), "ga4gh")
            seqid13=seqrepo_dataproxy.translate_sequence_identifier("{}:13".format(refGen), "ga4gh")
            seqid14=seqrepo_dataproxy.translate_sequence_identifier("{}:14".format(refGen), "ga4gh")
            seqid15=seqrepo_dataproxy.translate_sequence_identifier("{}:15".format(refGen), "ga4gh")
            seqid16=seqrepo_dataproxy.translate_sequence_identifier("{}:16".format(refGen), "ga4gh")
            seqid17=seqrepo_dataproxy.translate_sequence_identifier("{}:17".format(refGen), "ga4gh")
            seqid18=seqrepo_dataproxy.translate_sequence_identifier("{}:18".format(refGen), "ga4gh")
            seqid19=seqrepo_dataproxy.translate_sequence_identifier("{}:19".format(refGen), "ga4gh")
            seqid20=seqrepo_dataproxy.translate_sequence_identifier("{}:20".format(refGen), "ga4gh")
            seqid21=seqrepo_dataproxy.translate_sequence_identifier("{}:21".format(refGen), "ga4gh")
            seqid22=seqrepo_dataproxy.translate_sequence_identifier("{}:22".format(refGen), "ga4gh")
            seqid23=seqrepo_dataproxy.translate_sequence_identifier("{}:X".format(refGen), "ga4gh")
            seqid24=seqrepo_dataproxy.translate_sequence_identifier("{}:Y".format(refGen), "ga4gh")
            seqMT=['ga4gh:SQ.k3grVkjY-hoWcCUojHw6VU6GE3MZ8Sct']
        except Exception:
            if refGen == 'GRCh38':
                with open(GRCH38_FILE, 'r') as outfile:
                    sequence_ids=yaml.load(outfile, Loader=yaml.SafeLoader)
            elif refGen == 'GRCh37':
                with open(GRCH37_FILE, 'r') as outfile:
                    sequence_ids=yaml.load(outfile, Loader=yaml.SafeLoader)
            else:
                print("Could not determine GA4GH vrs sequence_id for ref genome {}, this VCF will not get processed".format(refGen))
            seqid1=[sequence_ids['chr1']]
            seqid2=[sequence_ids['chr2']]
            seqid3=[sequence_ids['chr3']]
            seqid4=[sequence_ids['chr4']]
            seqid5=[sequence_ids['chr5']]
            seqid6=[sequence_ids['chr6']]
            seqid7=[sequence_ids['chr7']]
            seqid8=[sequence_ids['chr8']]
            seqid9=[sequence_ids['chr9']]
            seqid10=[sequence_ids['chr10']]
            seqid11=[sequence_ids['chr11']]
            seqid12=[sequence_ids['chr12']]
            seqid13=[sequence_ids['chr13']]
            seqid14=[sequence_ids['chr14']]
            seqid15=[sequence_ids['chr15']]
            seqid16=[sequence_ids['chr16']]
            seqid17=[sequence_ids['chr17']]
            seqid18=[sequence_ids['chr18']]
            seqid19=[sequence_ids['chr19']]
            seqid20=[sequence_ids['chr20']]
            seqid21=[sequence_ids['chr21']]
            seqid22=[sequence_ids['chr22']]
            seqid23=[sequence_ids['chrX']]
            seqid24=[sequence_ids['chrY']]
            seqMT=['ga4gh:SQ.k3grVkjY-hoWcCUojHw6VU6GE3MZ8Sct']

        vcf = VCF(vcf_filename, strict_gt=True)
        formatted=False
        for rec in vcf.header_iter():
            d = rec.info()
            try:
                if d['ID'] == 'CSQ' and template == None:
                    format_annotation = d['Description']
                    format_list=format_annotation.split('|')
                    formatted=True
                    w=0
                    for entry in format_list:
                        if 'uploaded_allele' in entry.lower():
                            varianttype_num=w
                        elif entry.lower() == 'symbol':
                            gene_num=w
                        elif 'hgvsp' in entry.lower():
                            protein_num=w
                        elif 'consequence' in entry.lower():
                            moleculareffect_num=w
                        w+=1
            except Exception:
                continue
            if pipeline is not None and args.alleleFrequency == True:
                for population_header in list_of_population_headers:
                    if d['ID'] == population_header:
                        list_of_existing_headers.append(population_header)
        if pipeline is not None and args.alleleFrequency == True:
            non_existing_headers = list(set(list_of_population_headers) - set(list_of_existing_headers))
            if len(non_existing_headers)>0:
                raise Exception("There are properties in the populations.json that don't match the header INFO fields. The problematic INFO fields are: {}".format(non_existing_headers))
            
        if args.caseLevelData == False:
            vcf.set_samples([])
        else:
            my_target_list = vcf.samples
            target_errors=[]
            try:
                dict_target={}
                dict_target["_id"]=get_hash(args.datasetId)
                dict_target["datasetId"]=args.datasetId
                dict_target["biosampleIds"]=my_target_list
                if args.json == False:
                    db.targets.insert_many([dict_target],ordered=False)
                else:
                    targets_writer = open_bff_writer(args.output, 'targets', getattr(args, 'jsonl', False))
                    try:
                        targets_writer.write(dict_target)
                    finally:
                        targets_writer.close()
            except BulkWriteError as BulkError:
                target_errors.extend(bulk_write_ops(BulkError))
                pass
            if target_errors != []:
                for caught_error in target_errors:
                    target_to_update=db.targets.find_one({"_id": caught_error["_id"]})
                    if target_to_update != {} and target_to_update != None:
                        biosampleIds_to_update=target_to_update["biosampleIds"]
                        duplicated_ids = []
                        for element in biosampleIds_to_update:
                            if element in caught_error["biosampleIds"]:
                                duplicated_ids.append(element)
                        new_positions = []
                        t = len(biosampleIds_to_update)
                        for bioId in caught_error["biosampleIds"]:
                            if bioId in biosampleIds_to_update:
                                new_positions.append(biosampleIds_to_update.index(bioId))
                            else:
                                new_positions.append(t)
                                t+=1
                        for duplicated_id in duplicated_ids:
                            caught_error["biosampleIds"].remove(duplicated_id)
                        
                        
                        target_to_update["biosampleIds"] = biosampleIds_to_update + caught_error["biosampleIds"]
                        set_dict={}
                        set_dict["$set"]=target_to_update
                        if caught_error["biosampleIds"] != []:
                            db.targets.update_one({"_id": caught_error["_id"]},set_dict)

        pbar = tqdm(total = args.numRows)

        for v in vcf:
            try:
                molecular_attributes = None
                frequency_in_population = None
                if template != None:
                    varianttype=v.INFO.get(template["variantType"])
                    gene=v.INFO.get(template["geneId"])
                    aminoacidchange=v.INFO.get(template["aminoacidChange"])
                    moleculareffects_from_template=v.INFO.get(template["molecularEffects"])
                    list_of_molecular_effects = generate_molecular_attributes(moleculareffects_from_template)
                    if list_of_molecular_effects != []:
                        molecular_attributes = MolecularAttributes(molecularEffects=list_of_molecular_effects,geneIds=[gene] if gene != '' else None,aminoacidChanges=aminoacidchange if aminoacidchange != '' else None)
                    else:
                        molecular_attributes = None
                elif formatted == True:
                    annotation_list=v.INFO.get('CSQ')
                    if annotation_list != None:
                        annotation_list=annotation_list.split('|')
                        try:
                            varianttype=annotation_list[varianttype_num]
                            if '/' in varianttype:
                                if len(varianttype)> 3:
                                    varianttype='INDEL'
                                else:
                                    varianttype='SNP'
                            else:
                                varianttype='Structural Variant'
                        except Exception:
                            varianttype='UNKNOWN'
                        gene=annotation_list[gene_num]
                        protein=annotation_list[protein_num]
                        if protein != '':
                            protein=protein.split('p.')
                            aminoacidchange=protein[1]
                        moleculareffect_from_annotation_list=annotation_list[moleculareffect_num]
                        list_of_molecular_effects = generate_molecular_attributes(moleculareffect_from_annotation_list)
                        if list_of_molecular_effects != []:
                            molecular_attributes = MolecularAttributes(molecularEffects=list_of_molecular_effects,geneIds=[gene] if gene != '' else None,aminoacidChanges=[aminoacidchange] if protein != '' else None)
                        else:
                            molecular_attributes = None
                    else:
                        formatted=False
                else:
                    try:
                        varianttype=v.INFO.get('VT')
                    except Exception:
                        varianttype='UNKNOWN'
                try:
                    if varianttype == 'SV': 
                        number_variants+=1
                        pbar.update(1)
                        if args.verbosity==True:
                            ref=v.REF
                            chrom=v.CHROM
                            start=v.start
                            print('variant in chr: {} with start position: {} and reference base: {} skipped because being of type Structural Variant, which is not supported yet'.format(chrom, start, ref))
                        skipped_counts+=1
                        continue
                except Exception:
                    pass

                frequencies=[]
                allele_frequency=None
                ref=v.REF
                chrom=v.CHROM
                start=v.start
                ac_hom=None
                ac_hemi=None
                ac_het=None
                allele_count=None
                allele_number=None
                if pipeline is not None:
                    #Validate pipeline.json
                    source=pipeline["source"]
                    source_reference=pipeline["sourceReference"]
                    populations=pipeline["populations"]
                    zygosity="alleleCount" if args.alleleCounts==True else "genotype"
                    for population in populations:
                        dict_per_population={}

                        # Every field is read afresh, so a population never
                        # inherits the counts from the one in an earlier loop
                        allele_frequency=population_info(v.INFO, population, "alleleFrequency")
                        allele_count=population_info(v.INFO, population, "alleleCount")
                        allele_number=population_info(v.INFO, population, "alleleNumber")
                        ac_hom=population_info(v.INFO,population, zygosity+"Homozygous")
                        ac_het=population_info(v.INFO,population, zygosity+"Heterozygous")
                        ac_hemi=population_info(v.INFO,population, zygosity+"Hemizygous")

                        popu=population["population"]
                        if allele_frequency != None:
                            dict_per_population["alleleFrequency"]=allele_frequency
                            if allele_count != None:
                                dict_per_population["alleleCount"]=int(allele_count)
                                if args.alleleCounts==False:
                                    if ac_hom != None:
                                        dict_per_population["genotypeHomozygous"]=int(ac_hom)
                                    if ac_het != None:
                                        dict_per_population["genotypeHeterozygous"]=int(ac_het)
                                    if ac_hemi != None:
                                        dict_per_population["genotypeHemizygous"]=int(ac_hemi)
                                else:
                                    if ac_hom != None:
                                        dict_per_population["alleleCountHomozygous"]=int(ac_hom)
                                    if ac_het != None:
                                        dict_per_population["alleleCountHeterozygous"]=int(ac_het)
                                    if ac_hemi != None:
                                        dict_per_population["alleleCountHemizygous"]=int(ac_hemi)                                        
                            if allele_number != None:
                                dict_per_population["alleleNumber"]=int(allele_number)
                            dict_per_population["population"]=popu
                        if dict_per_population != {} and allele_frequency !=None:
                            frequencies.append(dict_per_population)

                if frequencies != []:
                    population_frequencies=[]
                    for frequency in frequencies:
                        population_frequency = PopulationFrequency(population=frequency["population"],alleleFrequency=frequency["alleleFrequency"]).model_dump(exclude_none=True)
                        population_frequencies.append(population_frequency)
                    frequency_in_population = FrequencyInPopulations(sourceReference=pipeline["sourceReference"],source=pipeline["source"],frequencies=population_frequencies)
                    population_frequencies=[]
                elif allele_frequency == None and args.alleleFrequency == True:
                    number_variants+=1
                    pbar.update(1)
                    if args.verbosity==True:
                        print('variant in chr: {} with start position: {} and reference base: {} skipped because allele frequency could not be found for this variant'.format(chrom, start, ref))
                    skipped_counts+=1
                    continue

                try:
                    end=v.end
                    alt=v.ALT
                except Exception:
                    end=v.INFO.get('END')
                    alt=v.ALT
                if alt != [] and '<' and '>' in alt[0]:
                    number_variants+=1
                    pbar.update(1)
                    if args.verbosity==True:
                        ref=v.REF
                        chrom=v.CHROM
                        start=v.start
                        print('variant in chr: {} with start position: {} and reference base: {} skipped because alternateBases: {} format not supported'.format(ref, chrom, start, alt))
                    skipped_counts+=1
                    continue
                elif alt == []:
                    alt=['N']

                try:
                    if varianttype is None:
                        if len(alt[0]) == len(ref):
                            varianttype='SNP'
                        else:
                            varianttype='INDEL'
                except Exception:
                    varianttype = 'UNKNOWN'


                chromos=re.sub(r"</?\[>", "", chrom)
                chromos=chromos.replace("chr","")
                if 'X' in chrom:
                    chromos = '23'
                elif 'Y' in chrom:
                    chromos = '24'
                if len (str(chromos))>1:
                    rootHGVS='NC_0000'
                else:
                    rootHGVS='NC_00000'
                
                if refGen == 'GRCh37':
                    if chromos in ['14', '21']:
                        HGVSId=rootHGVS+str(chromos) + '.8' + ':' + 'g.'
                    elif chromos in ['5', '11', '15', '16', '18', '19', '24']:
                        HGVSId=rootHGVS+str(chromos) + '.9' + ':' + 'g.' 
                    elif chromos in ['1', '8', '10', '13', '17', '20', '22', '23']:
                        HGVSId=rootHGVS+str(chromos) + '.10' + ':' + 'g.' 
                    elif chromos in ['2', '3', '4', '6', '9', '12']:
                        HGVSId=rootHGVS+str(chromos) + '.11' + ':' + 'g.'
                    elif chromos == '7':
                        HGVSId=rootHGVS+str(chromos) + '.13' + ':' + 'g.' 
                elif refGen == 'GRCh38':
                    if chromos in ['14', '21']:
                        HGVSId=rootHGVS+str(chromos) + '.9' + ':' + 'g.'
                    elif chromos in ['5', '11', '15', '16', '18', '19', '24']:
                        HGVSId=rootHGVS+str(chromos) + '.10' + ':' + 'g.' 
                    elif chromos in ['1', '8', '10', '13', '17', '20', '22', '23']:
                        HGVSId=rootHGVS+str(chromos) + '.11' + ':' + 'g.' 
                    elif chromos in ['2', '3', '4', '6', '9', '12']:
                        HGVSId=rootHGVS+str(chromos) + '.12' + ':' + 'g.'
                    elif chromos == '7':
                        HGVSId=rootHGVS+str(chromos) + '.14' + ':' + 'g.' 
                elif refGen == 'NCBI36' or refGen == 'Hg18':
                    if chromos in ['14', '21']:
                        HGVSId=rootHGVS+str(chromos) + '.7' + ':' + 'g.'
                    elif chromos in ['5', '11', '15', '16', '18', '19', '24']:
                        HGVSId=rootHGVS+str(chromos) + '.8' + ':' + 'g.' 
                    elif chromos in ['1', '8', '10', '13', '17', '20', '22', '23']:
                        HGVSId=rootHGVS+str(chromos) + '.9' + ':' + 'g.' 
                    elif chromos in ['2', '3', '4', '6', '9', '12']:
                        HGVSId=rootHGVS+str(chromos) + '.10' + ':' + 'g.'
                    elif chromos == '7':
                        HGVSId=rootHGVS+str(chromos) + '.12' + ':' + 'g.'

                if chromos in ['MT', 'M']:
                    HGVSId="NC_012920.1:m."
                
                if reversed(ref) == alt[0]:
                    HGVSId = HGVSId + str(start+1) + '_' + str(start+len(ref)-1) + 'inv'
                    varianttype = 'INV'
                elif len(ref) > len(alt[0]):
                    if ref[-1] == alt[0]:
                        HGVSId = HGVSId + str(start+1) + '_' + str(start+len(ref)-1) + 'del'
                        varianttype = 'DEL'
                    elif len(ref)-len(alt[0])>1:
                        HGVSId = HGVSId + str(start+1) + '_' + str(start+len(ref)) + 'delins' + alt[0]
                        varianttype = 'INDEL'
                    else:
                        HGVSId = HGVSId + str(start+2) + 'del' 
                        varianttype = 'DEL'
                elif len(ref) < len(alt[0]):
                    if len(ref) < len(alt[0]) and len(alt[0])>len(ref)+3:
                        if alt[0][len(ref):len(ref)+2] == alt[0][len(ref)+2:len(ref)+4]:
                            num_of_duplications = len(alt[0])-len(ref)
                            num_of_duplications = num_of_duplications//2
                            for i in range(num_of_duplications):
                                if alt[0][len(ref):len(ref)+2] == alt[0][len(ref)*2*i:len(ref)+2*2*i]:
                                    continue
                                else:
                                    num_of_duplications = 'not a duplication'
                            if num_of_duplications == 'not a duplication':
                                pass
                            elif num_of_duplications == 1:
                                HGVSId = HGVSId + str(start+1)+ 'dup'
                                varianttype = 'DUP'
                            else:
                                HGVSId = HGVSId + str(start+1) + '_' + str(start+1+len(alt[0])-num_of_duplications*2) + 'dup'
                                varianttype = 'DUP'
                    if varianttype != 'DUP':
                        if len(ref) > 1:
                            HGVSId = HGVSId + str(start+1) + '_' + str(start+len(ref)) + 'delins' + alt[0]
                            varianttype = 'INDEL'
                        elif ref[0] == alt[0][0]:
                            varianttype = 'INS'
                            HGVSId = HGVSId + str(start+1) + '_' + str(start+2) + 'ins' + alt[0][1:]
                        else:
                            HGVSId = HGVSId + str(start+1) + 'delins' + alt[0]
                            varianttype = 'INDEL'
                elif len(alt[0])==1 and len(ref)==1:
                    HGVSId = HGVSId + str(start+1) + ref + '>' + alt[0]
                    varianttype = 'SNP'
                else:
                    HGVSId = HGVSId + str(start+1) + ref + '>' + alt[0]

                _id=get_hash(args.datasetId+HGVSId)
                if chromos == '1':
                    sequence_id=seqid1
                elif chromos == '2':
                    sequence_id=seqid2
                elif chromos == '3':
                    sequence_id=seqid3
                elif chromos == '4':
                    sequence_id=seqid4
                elif chromos == '5':
                    sequence_id=seqid5
                elif chromos == '6':
                    sequence_id=seqid6
                elif chromos == '7':
                    sequence_id=seqid7
                elif chromos == '8':
                    sequence_id=seqid8
                elif chromos == '9':
                    sequence_id=seqid9
                elif chromos == '10':
                    sequence_id=seqid10
                elif chromos == '11':
                    sequence_id=seqid11
                elif chromos == '12':
                    sequence_id=seqid12
                elif chromos == '13':
                    sequence_id=seqid13
                elif chromos == '14':
                    sequence_id=seqid14
                elif chromos == '15':
                    sequence_id=seqid15
                elif chromos == '16':
                    sequence_id=seqid16
                elif chromos == '17':
                    sequence_id=seqid17
                elif chromos == '18':
                    sequence_id=seqid18
                elif chromos == '19':
                    sequence_id=seqid19
                elif chromos == '20':
                    sequence_id=seqid20
                elif chromos == '21':
                    sequence_id=seqid21
                elif chromos == '22':
                    sequence_id=seqid22
                elif chromos == '23' or chromos == 'X':
                    sequence_id=seqid23
                elif chromos == '24' or chromos == 'Y':
                    sequence_id=seqid24
                elif chromos in ['MT', 'M']:
                    sequence_id=seqMT
                end_range = Number(type="Number",value=int(end))
                start_range = Number(type="Number",value=int(start))
                interval = SequenceInterval(type="SequenceInterval", start=start_range, end=end_range)
                location = SequenceLocation(interval=interval, type="SequenceLocation", sequence_id=sequence_id[0])
                variation = LegacyVariation(alternateBases=alt[0], referenceBases=ref, variantType=varianttype, location=location)
                ##
                if args.caseLevelData == True:
                    j=0
                    p=0
                    dict_trues={"_id": _id,"id": HGVSId, "datasetId": args.datasetId}
                    for zygo in v.genotypes:
                        try:
                            j = new_positions[p]
                            p+=1
                        except Exception:
                            pass
                        if zygo[0] == 1 and zygo[1]== 1:
                            dict_trues[str(j)]="11"
                            j+=1
                        elif zygo[0] == 1 and zygo[1]== 0:
                            dict_trues[str(j)]="10"
                            j+=1
                        elif zygo[0] == 0 and zygo[1]== 1:
                            dict_trues[str(j)]="01"
                            j+=1
                        else:
                            j+=1
                if allele_frequency != None:
                    variant = Genomicvariations(variation=variation, variantInternalId=_id, frequencyInPopulations=[frequency_in_population.model_dump(exclude_none=True)], molecularAttributes=molecular_attributes, identifiers=Identifiers(genomicHGVSId=HGVSId))
                else:
                    variant = Genomicvariations(variation=variation, variantInternalId=_id, molecularAttributes=molecular_attributes, identifiers=Identifiers(genomicHGVSId=HGVSId))

                definitivedict = variant.model_dump(exclude_none=True)
                definitivedict["datasetId"]=args.datasetId
                definitivedict["length"]=int(end)-int(start)
                definitivedict["_id"]=_id

                try:
                    if pipeline is not None:
                        if frequencies!=[]:
                            definitivedict["frequencyInPopulations"]=[]
                            dictfrequency={}
                            dictfrequency["source"]=source
                            dictfrequency["sourceReference"]=source_reference
                            dictfrequency["frequencies"]=frequencies
                            definitivedict["frequencyInPopulations"].append(dictfrequency)
                except Exception:
                    pass

                total_dict.append(definitivedict)

                pbar.update(1)
                number_variants+=1
                if args.caseLevelData == True:
                    case_level_dict.append(dict_trues)

                dict_trues={}

                if number_variants == args.numRows or len(total_dict) >= BATCH_SIZE:
                    skipped_counts += flush_variants(total_dict, args, variants_writer)
                    total_dict = []
                    flush_case_level_data(case_level_dict, case_level_writer)
                    case_level_dict = []
                    if number_variants == args.numRows:
                        break
            except ValidationError:
                print("Validation error for variant in chr: {} with start position: {} and reference base: {}".format(chrom, start, ref))
                raise




    skipped_counts += flush_variants(total_dict, args, variants_writer)
    total_dict = []
    flush_case_level_data(case_level_dict, case_level_writer)
    case_level_dict = []


    try:
        pbar.close()
        return number_variants, skipped_counts
    except Exception:
        print('No vcf.gz file could be found or processed.')
        return 0,0

def _parse_args():
    parser = argparse.ArgumentParser(
                        prog='genomicVariationsVCFtoJSON',
                        description='This script translates a vcf of genomic variations to a beaconized json for g_variants')

    parser.add_argument('-o', '--output', default=conf.output_docs_folder)
    parser.add_argument('-d', '--datasetId', default=conf.datasetId)
    parser.add_argument('-c', '--caseLevelData', default=conf.case_level_data, action=argparse.BooleanOptionalAction)
    parser.add_argument('-n', '--numRows', type=int, default=conf.num_rows)
    parser.add_argument('-v', '--verbosity', default=conf.verbosity, action=argparse.BooleanOptionalAction)
    parser.add_argument('-j', '--json', default=False, action=argparse.BooleanOptionalAction)
    parser.add_argument('-jl', '--jsonl', default=False, action=argparse.BooleanOptionalAction)
    parser.add_argument('-i', '--input', default="files/vcf/files_to_read/*.vcf.gz")
    parser.add_argument('-p', '--populations', default="pipelines/default/templates/populations.json")
    parser.add_argument('-ac', '--alleleCounts', default=conf.populations_by_allele_counts, action=argparse.BooleanOptionalAction)
    parser.add_argument('-af', '--alleleFrequency', default=conf.only_process_reads_with_allele_frequency, action=argparse.BooleanOptionalAction)
    parser.add_argument('-rg', '--referenceGenome', default=None, choices=["hg18", "GRCh37", "GRCh38" ,"T2T", None])
    parser.add_argument('-del', '--scanAndDelete', default=conf.scan_and_delete_variants_before_processing, action=argparse.BooleanOptionalAction)

    return parser.parse_args()

if __name__ == '__main__':
    args = _parse_args()
    if args.jsonl == True:
        args.json = True
    total_i, skipped_variants=generate(dict_properties, args)


    if total_i-skipped_variants > 0:
        print('Successfully inserted {} records into beacon'.format(total_i-skipped_variants-1))
        print('A total of {} variants were processed'.format(total_i-1))
        print('A total of {} variants were skipped'.format(skipped_variants))
