<p>
  <img src="https://github.com/EGA-archive/beacon-data-tools/blob/develop/files/Beacon-DT.png" alt="Beacon Data Tools" width="200">
</p>

# Beacon Data Tools

**Beacon Data Tools** is an open-source Python toolkit designed to convert biomedical and genomic data into **Beacon Friendly Format (BFF)** documents, following the [GA4GH Beacon v2 specifications](https://github.com/ga4gh-beacon/beacon-v2).

The tool simplifies the preparation and population of [Beacon v2](https://github.com/ga4gh-beacon/beacon-v2) instances by supporting multiple input formats, validating data against Beacon schemas, and generating compliant JSON documents ready for integration into a Beacon database.

Beacon Data Tools is the successor to the original [Beacon RI Tools](https://github.com/EGA-archive/beacon-data-tools), introducing an updated architecture, improved validation mechanisms, and support for additional data formats and Beacon models.

## Table of Contents

- [Key Features](#key-features)
- [Supported Input Formats](#supported-input-formats)
- [Documentation](#documentation)
- [Data Conversion Workflow](#data-conversion-workflow)
- [Installation](#installation)
- [Configuration](#configuration)
- [Command-Line Reference](#command-line-reference)
- [Usage Guide](#usage-guide)
  - [Converting CSV Files](#converting-csv-files)
  - [Converting VCF Files](#converting-vcf-files)
  - [Converting Phenopackets](#converting-phenopackets)
  - [Using Custom Beacon Models](#using-custom-beacon-models)
- [MongoDB Data Management](#mongodb-data-management)
  - [Data Persistence](#data-persistence)
  - [Exporting Records](#exporting-records)
  - [Removing a Dataset](#removing-a-dataset)
  - [Updating Existing Records](#updating-existing-records)
- [Important Notes](#important-notes)
- [Acknowledgements](#acknowledgements)

## Key Features

- **Multiple input formats:** Convert CSV, VCF and Phenopackets data into Beacon Friendly Format (BFF).
- **Beacon v2 compatibility:** Generate JSON documents compliant with the official Beacon v2 data models and specifications.
- **Data validation:** Raise informative exceptions to help users identify and correct errors in their input files before generating the final documents.
- **Flexible data models:** Support all seven standard Beacon entry types, as well as custom Beacon data models.
- **Comprehensive genomic variation support:** Represent variants using different Beacon variation models, including `LegacyVariation`, `MolecularVariation` and `SystemicVariation`.
- **VCF processing:** Support reference genome detection, variant annotation parsing, population allele frequencies and case-level data.
- **MongoDB integration:** Populate Beacon databases, update existing records and manage dataset-specific data.
- **Docker deployment:** Run the tools in a containerized environment with minimal local setup.

## Supported Input Formats

| Input format | Description | Supported Beacon models |
|---|---|---|
| CSV | Metadata and genomic variation conversion | All seven standard entry types |
| VCF / VCF.GZ | Genomic variant processing | GenomicVariations |
| Phenopackets v2 | Clinical and phenotypic data conversion | Individuals and Biosamples |

The seven standard Beacon entry types supported through CSV conversion are:

- Analyses
- Biosamples
- Cohorts
- Datasets
- GenomicVariations
- Individuals
- Runs

## Documentation

For detailed instructions, configuration options, data templates and examples, visit the [CRG Beacon Documentation](https://b2ri-documentation-demo.ega-archive.org/).

For additional information about the Beacon v2 specifications and data models, refer to the official [GA4GH Beacon v2 repository](https://github.com/ga4gh-beacon/beacon-v2).

## Data Conversion Workflow

Beacon Data Tools converts supported input files into Beacon Friendly Format (BFF), following the official GA4GH Beacon v2 specifications.

The resulting JSON documents can be used to populate a Beacon v2 database. The tools also provide integration with MongoDB, allowing users to insert, update and manage Beacon records.

The general conversion workflow is:

1. Prepare the input files using the provided templates or supported formats.
2. Configure the conversion parameters.
3. Run the appropriate conversion script.
4. Generate BFF JSON documents or populate the MongoDB database.
5. Deploy or update your Beacon v2 instance using the generated data.

![Beacon Data Tools architecture](https://github.com/EGA-archive/beacon-data-tools/blob/develop/files/beacon-data-tools-MAR25.png)

# Installation

Beacon Data Tools can be deployed using Docker Compose.

## Prerequisites

Before installing the software, make sure the following tools are available on your system:

- Git
- Docker
- Docker Compose

## Clone the repository

Clone the repository and move into the project directory:

```bash
git clone https://github.com/EGA-archive/beacon-data-tools.git
cd beacon-data-tools
```

## Build and start the containers

From the repository root directory, execute:

```bash
docker compose up -d --build
```

During the first build, the tools download the reference genome resources required by [`refgenDetector`](https://github.com/EGA-archive/refgenDetector). These resources are stored in a local `refgen-data` volume.

**Disk space requirement:** The reference genome resources can occupy several gigabytes of storage. Make sure sufficient disk space is available before starting the installation.

Once the containers are running, Beacon Data Tools is ready to use.

To check the status of the containers, execute:

```bash
docker compose ps
```

# Configuration

Before running any conversion, configure the parameters in [`conf/conf.py`](https://github.com/EGA-archive/beacon-data-tools/blob/main/conf/conf.py).

The configuration file defines input and output directories, the Beacon entry types to generate, VCF processing options and MongoDB connection settings.

## Configuration file

The following is an example of the configuration parameters:

```python
# Input and output configuration
csv_folder = './csv/examples/'
output_docs_folder = './output_docs/'
entry_type = 'all'

# VCF conversion configuration
only_process_reads_with_allele_frequency = True
populations_by_allele_counts = True
datasetId = 'COVID_pop11_fin_2'
case_level_data = False
num_rows = 15000000
verbosity = False

# Record update configuration
record_type = 'genomicVariation'
collection_name = 'genomicVariations'

# MongoDB connection configuration
database_uri = ''
database_host = 'mongo'
database_port = 27017
database_user = 'root'
database_password = 'example'
database_name = 'beacon_subject_test'
database_auth_source = 'admin'
```

**Important:** The values above are examples. In particular, configure the database credentials and database name according to your own environment. Do not use example credentials in production deployments.

## General configuration parameters

| Parameter | Description |
|---|---|
| `csv_folder` | Path to the directory containing the CSV files to be converted. |
| `output_docs_folder` | Directory where the generated BFF JSON documents will be stored. |
| `entry_type` | Beacon entry type to convert. Use `all` to process all supported entry types or specify an individual entry type. |

The `output_docs_folder` directory must be located inside the `output_docs` directory. Additional subdirectories can be created inside it.

For example:

```python
output_docs_folder = './output_docs/test1/'
```

The `entry_type` parameter accepts `all` or one of the following values:

- `individuals`
- `biosamples`
- `runs`
- `analyses`
- `genomicVariations`
- `datasets`
- `cohorts`

Using `all` processes every supported entry type for the selected model.

## VCF conversion parameters

| Parameter | Description |
|---|---|
| `only_process_reads_with_allele_frequency` | If enabled, only processes variants with allele frequency information matching the configured population annotations. |
| `populations_by_allele_counts` | Determines whether population information is interpreted using allele counts or genotype counts. |
| `datasetId` | Dataset identifier assigned to the generated records. It must match an existing dataset identifier when linking records to a dataset. |
| `case_level_data` | Enables the generation of case-level data, linking genomic variations to the samples in which they occur. |
| `num_rows` | Estimated number of variants expected in each VCF file. Set this higher than the expected number of variants to avoid processing limitations. |
| `verbosity` | Enables additional logging explaining why individual variants are skipped during processing. |

**Recommendation:** Keep `verbosity = False` during normal processing. Enable it when investigating unexpected conversion results.

The `num_rows` parameter is used to avoid the potentially slow operation of calculating the total number of variants in advance.

## Record update parameters

These parameters are used by the `update_record.py` script.

| Parameter | Description |
|---|---|
| `record_type` | Type of Beacon entry being updated. |
| `collection_name` | MongoDB collection containing the records to update. |

The `record_type` parameter accepts:

- `analysis`
- `biosample`
- `cohort`
- `dataset`
- `genomicVariation`
- `individual`
- `run`

The `collection_name` must match the corresponding MongoDB collection.

## MongoDB connection settings

Beacon Data Tools supports connecting to a standalone MongoDB instance using host and port parameters, or to a MongoDB cluster using a connection URI.

| Parameter | Description |
|---|---|
| `database_uri` | Full MongoDB connection string. Leave empty to use the individual connection parameters. |
| `database_host` | MongoDB hostname or service name. |
| `database_port` | MongoDB port. |
| `database_user` | MongoDB username. |
| `database_password` | MongoDB password. |
| `database_name` | Database used for reads and writes. |
| `database_auth_source` | Authentication database. |

For a standalone MongoDB instance, the connection can be configured using:

```python
database_uri = ''
database_host = 'mongo'
database_port = 27017
database_user = 'root'
database_password = 'example'
database_name = 'beacon'
database_auth_source = 'admin'
```

For a MongoDB cluster, configure `database_uri` with the appropriate connection string, for example:

```python
database_uri = 'mongodb+srv://<username>:<password>@<cluster>/<database>'
```

When using a connection URI, make sure the connection string contains the correct authentication and database information.

# Command-Line Reference

Most configuration parameters can also be supplied directly through command-line arguments when executing the conversion scripts.

Command-line arguments override the corresponding default configuration values.

## `jsonschema_to_csv.py`

Generates a CSV template from a JSON schema.

```bash
python jsonschema_to_csv.py <schema_url> <output.csv>
```

Arguments:

| Argument | Description |
|---|---|
| `schema_url` | URL of the JSON schema used to generate the template. |
| `output.csv` | Destination CSV file. |

## `csv_to_bff.py`

Converts CSV files into Beacon Friendly Format JSON documents.

```python
parser.add_argument('-o', '--output', default=output_docs_folder)
parser.add_argument('-d', '--datasetId', default=datasetId)
parser.add_argument('-i', '--input', default=csv_folder)
parser.add_argument('-m', '--model', default='ga4gh')
parser.add_argument('-e', '--entry_type', default=entry_type)
```

| Argument | Description |
|---|---|
| `-o`, `--output` | Output directory for generated BFF documents. |
| `-d`, `--datasetId` | Dataset identifier. |
| `-i`, `--input` | Input CSV directory or file. |
| `-m`, `--model` | Beacon data model to use. Defaults to `ga4gh`. |
| `-e`, `--entry_type` | Beacon entry type to convert. |

The `all` option is available for any supported model.

## `genomicVariations_postprocessing.py`

Performs post-processing of genomic variation data.

```python
parser.add_argument('-i', '--input', default=conf.csv_folder)
parser.add_argument('-d', '--datasetId', default=conf.datasetId)
```

| Argument | Description |
|---|---|
| `-i`, `--input` | Input directory or file. |
| `-d`, `--datasetId` | Dataset identifier. |

## `genomicVariations_vcf.py`

Converts VCF files into Beacon genomic variation records.

```python
parser.add_argument('-o', '--output', default=conf.output_docs_folder)
parser.add_argument('-d', '--datasetId', default=conf.datasetId)
parser.add_argument('-c', '--caseLevelData', default=conf.case_level_data, action=argparse.BooleanOptionalAction)
parser.add_argument('-n', '--numRows', type=int, default=conf.num_rows)
parser.add_argument('-v', '--verbosity', default=conf.verbosity, action=argparse.BooleanOptionalAction)
parser.add_argument('-j', '--json', default=False, action=argparse.BooleanOptionalAction)
parser.add_argument('-jl', '--jsonl', default=False, action=argparse.BooleanOptionalAction)
parser.add_argument('-i', '--input', default="files/vcf/files_to_read/*.vcf.gz")
parser.add_argument('-ac', '--alleleCounts', default=conf.populations_by_allele_counts, action=argparse.BooleanOptionalAction)
parser.add_argument('-af', '--alleleFrequency', default=conf.only_process_reads_with_allele_frequency, action=argparse.BooleanOptionalAction)
parser.add_argument('-rg', '--referenceGenome', default=None, choices=["hg18", "GRCh37", "GRCh38", "T2T", None])
```

| Argument | Description |
|---|---|
| `-o`, `--output` | Output directory. |
| `-d`, `--datasetId` | Dataset identifier. |
| `-c`, `--caseLevelData` | Enables or disables case-level data generation. |
| `-n`, `--numRows` | Estimated number of variants in the VCF. |
| `-v`, `--verbosity` | Enables or disables detailed processing logs. |
| `-j`, `--json` | Generates BFF JSON files directly instead of inserting variants into MongoDB. |
| `-jl`, `--jsonl` | Generates JSON Lines output. This option also enables JSON output. |
| `-i`, `--input` | Input VCF file or wildcard pattern matching multiple VCF files. |
| `-ac`, `--alleleCounts` | Enables allele-count-based population processing. |
| `-af`, `--alleleFrequency` | Enables allele frequency filtering. |
| `-rg`, `--referenceGenome` | Manually specifies the reference genome assembly. |

The `--referenceGenome` argument accepts the following values:

- `hg18`
- `GRCh37`
- `GRCh38`
- `T2T`

When provided, this argument bypasses `refgenDetector` and forces the specified reference genome assembly.

## `individuals_to_cohorts_csv.py`

Generates Beacon cohort records from individual information.

```python
parser.add_argument('-i', '--input', default=conf.csv_folder)
parser.add_argument('-o', '--output', default=conf.output_docs_folder+'cohorts.json')
parser.add_argument('-d', '--datasetId', default=conf.datasetId)
parser.add_argument('-c', '--cohortId', default='cohortId')
parser.add_argument('-n', '--cohortName', default='cohortName')
parser.add_argument('-t', '--cohortType', default='user-defined')
```

| Argument | Description |
|---|---|
| `-i`, `--input` | Input directory or file. |
| `-o`, `--output` | Output file. |
| `-d`, `--datasetId` | Dataset identifier. |
| `-c`, `--cohortId` | Cohort identifier. |
| `-n`, `--cohortName` | Cohort name. |
| `-t`, `--cohortType` | Cohort type. |

## `remove_dataset.py`

Removes a dataset and its associated records from the Beacon database.

```python
parser.add_argument('-d', '--datasetId', default=conf.datasetId)
```

| Argument | Description |
|---|---|
| `-d`, `--datasetId` | Identifier of the dataset to remove. |

## `update_record.py`

Updates existing Beacon records in MongoDB.

```python
parser.add_argument('-f', '--file', default=conf.output_docs_folder+'update.json')
parser.add_argument('-r', '--recordType', default=conf.record_type)
parser.add_argument('-c', '--collection', default=conf.collection_name)
```

| Argument | Description |
|---|---|
| `-f`, `--file` | JSON file containing the records to update. |
| `-r`, `--recordType` | Type of Beacon record. |
| `-c`, `--collection` | MongoDB collection containing the records. |

# Usage Guide

## Converting CSV Files

Beacon Data Tools supports CSV conversion for any model and Beacon entry types.

The CSV templates can be found in the [`csv/templates`](https://github.com/EGA-archive/beacon-data-tools/tree/main/csv/templates) directory.

These templates define the column names and data structures expected by the conversion scripts.

### Preparing CSV files

Before starting the conversion, consider the following requirements:

**1. Column names and structure**

Only correctly named fields will be recognized and inserted into Beacon. Column names must match the corresponding templates.

**2. Rows and documents**

Each row represents an independent Beacon document.

For example, if `datasets.csv` contains two rows, two independent dataset records will be generated.

If several values belong to the same document, they must be provided in the same row, using the pipe separator (`|`) where multiple values are supported.

For example, if several samples contain the same genomic variation, the case-level data can be represented as follows:

```text
caseLevelData|biosampleId|caseLevelData|phenotypicEffects|conditionId
SAMPLE2|SAMPLE3|SAMPLE4|Alzheimer||
```

The pipe separator allows multiple values to be associated with the same record. Empty values can be left between separators when appropriate.

**3. JSON fields**

Some fields, such as `info`, contain generic information and accept JSON-formatted data.

For genomic variations, fields such as `copies` and `subjects` may also require JSON-formatted values.

Make sure that JSON values are correctly formatted before running the conversion.

**4. Optional fields**

Not all CSV columns need to be populated.

Some fields are optional, while others are only compatible with specific Beacon schema configurations.

Beacon Data Tools only converts columns containing information. Empty or unused columns can be removed if desired.

If a field contains an invalid value or an incompatible data structure, the conversion will raise an exception.

### Mandatory fields

The fields that are mandatory are the same as the ones that each model specification requires.

**5. Relationships between Individuals, Biosamples and VCF samples for the GA4GH Beacon v2 default model**

The following relationships for the *ga4gh/beacon-v2-default-model* model should be considered when preparing the CSV files:

- The `id` field in Biosamples must match the sample identifiers in the VCF header.
- The `id` field in Individuals can match or differ from the sample identifiers in the VCF header.
- The `individualId` field in Biosamples and other entry types must map the Individual to the corresponding sample.

**6. Dataset identifiers**

The `datasetId` in the Datasets collection must match the `datasetId` configured in `conf.py` when using the Beacon Production Implementation environment.

**7. Optional collections**

Not all CSV files need to be provided.

If information for a particular collection is unavailable, the corresponding CSV file can be omitted.

### CSV conversion

Once the CSV files have been prepared, make sure that `conf.py` points to the correct input and output directories.

Execute the following command from the repository root directory:

```bash
docker exec -it data-tools python csv_to_bff.py
```

All CSV files contained in the configured `csv_folder` will be processed.

The resulting BFF documents will be generated in the configured `output_docs_folder`.

Files are named according to their corresponding collection, for example:

```text
output_docs/
├── analyses.json
├── biosamples.json
├── cohorts.json
├── datasets.json
├── genomicVariations.json
├── individuals.json
└── runs.json
```

The generated JSON documents can then be imported into a Beacon v2 database.

For instructions on deploying and populating a Beacon instance, refer to the [Beacon v2 Production Implementation API repository](https://github.com/EGA-archive/beacon2-pi-api).

### Using Custom Beacon Models

Beacon Data Tools supports custom Beacon models in addition to the standard GA4GH model.

The `--model` argument in `csv_to_bff.py` specifies which model should be used during conversion.

For example:

```bash
docker exec -it data-tools python csv_to_bff.py -m EUCAIM
```

See the [Custom Beacon Models](#using-custom-beacon-models) section for instructions on adding your own schemas.

## Converting VCF Files

Beacon Data Tools supports the conversion of VCF files into Beacon genomic variation records.

The VCF conversion pipeline supports:

- Reference genome detection.
- Variant annotation extraction.
- Population allele frequency processing.
- Genotype and allele count processing.
- Case-level data generation.
- Direct BFF JSON export.
- JSON Lines (JSONL) export.
- MongoDB insertion.

**Important:** Input VCF files should be sorted to improve processing performance.

### Preparing VCF files

Copy the VCF files you want to process into:

[`files/vcf/files_to_read/`](https://github.com/EGA-archive/beacon-data-tools/tree/main/files/vcf/files_to_read)

The default input pattern is:

```text
files/vcf/files_to_read/*.vcf.gz
```

You can also specify a different input file or wildcard pattern using the `--input` argument.

### Running the VCF conversion

To start the conversion, execute:

```bash
docker exec -it data-tools python genomicVariations_vcf.py
```

By default, the script reads the VCF files in the configured input directory and inserts the resulting genomic variation records into MongoDB.

You can override the default configuration parameters using command-line arguments.

For example:

```bash
docker exec -it data-tools python genomicVariations_vcf.py \
    --datasetId MY_DATASET \
    --referenceGenome GRCh38
```

### Generating BFF JSON directly

The VCF conversion script can generate BFF JSON documents directly instead of inserting the variants into MongoDB.

Use the `--json` argument:

```bash
docker exec -it data-tools python genomicVariations_vcf.py --json
```

This option generates JSON output directly from the VCF conversion process.

**Disk space consideration:** Large VCF files can generate very large JSON documents. Make sure sufficient disk space is available before enabling this option.

For very large datasets, JSONL output is recommended.

### Generating JSON Lines (JSONL)

The `--jsonl` argument generates JSON Lines output:

```bash
docker exec -it data-tools python genomicVariations_vcf.py --jsonl
```

The resulting file is:

```text
genomicVariations.jsonl
```

Each line contains one compact BFF document.

JSONL is particularly useful for large VCF files because:

- Documents can be processed line by line.
- The output can be streamed without loading the entire dataset into memory.
- It is compatible with MongoDB's `mongoimport` tool without requiring the `--jsonArray` option.
- It provides a convenient format for processing large genomic datasets.

The `--jsonl` option also enables JSON output.

### VCF output behaviour

The VCF processing pipeline streams documents to disk using a single open file handle and writes data in batches.

Each batch is serialized in one operation, and documents are written in compact form without unnecessary whitespace.

Each new execution starts a fresh output rather than appending to the previous run's output.

**Important:** If you need to preserve the output from multiple executions, use separate output directories for each run.

### VCF Annotations

Beacon Data Tools can extract additional information from annotated VCF files.

By default, the conversion pipeline expects annotations generated by [Ensembl VEP](https://www.ensembl.org/info/docs/tools/vep/index.html).

The following annotation fields are extracted:

| VEP annotation | Purpose |
|---|---|
| `UPLOADED_ALLELE` | Determines the variant type. |
| `SYMBOL` | Gene identifier. |
| `HGVSp` | Protein-level amino acid change. |
| `CONSEQUENCE` | Molecular consequence of the variant. |

#### Using custom annotation formats

If your VCF files have been annotated using a different tool, you can configure Beacon Data Tools to extract the corresponding information.

Modify the following file:

```text
pipelines/default/templates/template.json
```

Update the annotation key names to match the fields present in your VCF files and activate the template by setting its configuration to `true`.

**Important:** Activating the custom template disables the default VEP annotation parsing.

Once configured, the extracted annotation information can be included in the generated Beacon records and used in subsequent Beacon queries.

### Reference Genome Detection

Beacon Data Tools integrates [refgenDetector](https://github.com/), which automatically analyzes the input VCF files and attempts to identify their reference genome assembly.

This means that, in most cases, users do not need to manually specify the reference genome.

The supported assemblies are:

- hg18
- GRCh37
- GRCh38
- T2T

If a VCF has been modified in a way that prevents reliable reference genome detection, for example by swapping or altering variants, `refgenDetector` may fail to identify the assembly and the file may not be processed.

#### Manually specifying the reference genome

If the reference genome is already known, it can be specified using the `--referenceGenome` command-line argument.

For example:

```bash
docker exec -it data-tools python genomicVariations_vcf.py --referenceGenome GRCh38
```

When this argument is provided, the automatic reference genome detection step is bypassed and the specified assembly is used.

### Population Allele Frequencies

To include population allele frequency (AF) information in Beacon, configure the `populations.json` file located in:

```text
pipelines/default/templates/
```

This file defines how population-related annotations are extracted from the INFO column of the input VCF.

By default, Beacon Data Tools does not parse the INFO column for population allele frequency information unless the corresponding configuration is enabled.

#### Configuring populations.json

The `numberOfPopulations` field defines how many populations are described in the VCF annotations.

The following configurations are supported:

- **No population information:** Set `numberOfPopulations` to `0`.
- **Single population:** Set `numberOfPopulations` to `1` and define one population, for example `Total`.
- **Multiple populations:** Define each population separately and map its corresponding INFO annotations.

Population names and annotation keys must match the information configured in the VCF.

#### Example 1: Single population using genotype counts

For VCF files containing aggregated population information, the configuration can be:

```json
{
  "numberOfPopulations": 1,
  "source": "The Genome Aggregation Database (gnomAD)",
  "sourceReference": "https://gnomad.broadinstitute.org/",
  "populations": [
    {
      "population": "Total",
      "alleleFrequency": "AF",
      "alleleCount": "AC",
      "genotypeHomozygous": "AC_hom",
      "genotypeHeterozygous": "AC_het",
      "genotypeHemizygous": "AC_hemi",
      "alleleNumber": "AN"
    }
  ]
}
```

#### Example 2: Single population using allele counts

For VCF files containing aggregated allele information:

```json
{
  "numberOfPopulations": 1,
  "source": "The Genome Aggregation Database (gnomAD)",
  "sourceReference": "https://gnomad.broadinstitute.org/",
  "populations": [
    {
      "population": "Total",
      "alleleFrequency": "AF",
      "alleleCount": "AC",
      "alleleCountHomozygous": "AC_hom",
      "alleleCountHeterozygous": "AC_het",
      "alleleCountHemizygous": "AC_hemi",
      "alleleNumber": "AN"
    }
  ]
}
```

#### Example 3: Multiple populations

For VCF files containing population-stratified annotations, such as data separated by sex:

```json
{
  "numberOfPopulations": 2,
  "source": "The Genome Aggregation Database (gnomAD)",
  "sourceReference": "https://gnomad.broadinstitute.org/",
  "populations": [
    {
      "population": "Males",
      "alleleFrequency": "AF_male",
      "alleleCount": "AC_male",
      "genotypeHomozygous": "AC_hom_male",
      "genotypeHeterozygous": "AC_het_male",
      "genotypeHemizygous": "AC_hemi_male",
      "alleleNumber": "AN_male"
    },
    {
      "population": "Females",
      "alleleFrequency": "AF_female",
      "alleleCount": "AC_female",
      "genotypeHomozygous": "AC_hom_female",
      "genotypeHeterozygous": "AC_het_female",
      "genotypeHemizygous": "AC_hemi_female",
      "alleleNumber": "AN_female"
    }
  ]
}
```

### Important considerations

- Make sure the INFO annotation names in `populations.json` exactly match the field names in your VCF files.
- Split multiallelic variants before processing the VCF to ensure that population information is correctly interpreted.
- If a specific allele count or genotype count field is not available in your VCF, remove the corresponding entry from the configuration.
- Set `populations_by_allele_counts` in `conf.py` according to the type of population information you want to process.
- The `only_process_reads_with_allele_frequency` parameter controls whether variants without matching allele frequency information are skipped.

Properly configuring `populations.json` ensures that Beacon Data Tools can extract allele frequencies and related population statistics from your VCF files.

### Case-Level Data

Case-level data allows genomic variations to be linked to the samples in which they occur.

To enable this functionality, set the following parameter in `conf.py`:

```python
case_level_data = True
```

When case-level data is enabled, the conversion generates information in two additional MongoDB collections:

- `targets`
- `caseLevelData`

These collections contain the information required to associate genomic variations with individual samples and their corresponding data.

If you intend to export genomic variations for migration to another MongoDB database, remember to export both additional collections as well.

See [Exporting Records](#exporting-records) for the corresponding commands.

### Incremental Loading and Duplicate Prevention

Beacon Data Tools includes mechanisms to avoid duplicate records when loading data into MongoDB.

The conversion scripts have been updated to support repeated data loading without unnecessarily duplicating existing records.

The VCF conversion pipeline also supports incremental loading of case-level data.

When an existing variant is encountered, the conversion prioritizes the variant already stored in the database, while allowing case-level information to be incrementally processed.

The precise behaviour depends on the record type and the conversion workflow being used.

## Converting Phenopackets

Beacon Data Tools also supports conversion from [Phenopackets v2](https://phenopacket-schema.readthedocs.io/).

To deploy the needed container for converting phenopackets, execute the following command:

```bash
docker compose up -d --build phenopackets-to-BFF
```

This functionality converts Phenopackets into Beacon Friendly Format documents for the following GA4GH default Beacon model entry type:

- Biosamples
- Individuals

The conversion aims to preserve as much information as possible while mapping Phenopackets properties to the corresponding Beacon v2 fields.

For a detailed overview of the property mappings, refer to the following spreadsheet:

[Beacon + Phenopackets Schemas](https://docs.google.com/spreadsheets/d/1DfkV5BwXzOggDl53-ofi7obnHT4O7J-rtUrnhZH2BiE/edit?gid=474476020#gid=474476020)

### Mapping considerations

Most of the mappings between Phenopackets and Beacon models are straightforward. However, some Phenopackets properties do not have a direct equivalent in the Beacon v2 schemas.

When no direct mapping is available, relevant information is preserved in the `notes` field or other appropriate fields.

The following specific mappings are implemented:

#### Individuals.diseases.notes

The following Phenopackets disease properties are stored in the `notes` field:

- `resolution`
- `primary_site`
- `laterality`
- `excluded`

#### Individuals.info

The `file.individual_to_file_identifiers` field from Phenopackets is stored in the `info` property of the Beacon Individual.

#### Biosamples.notes

The `biosamples.description` field from Phenopackets is stored in the `notes` field of the Beacon Biosample.

### Handling collection time information

The Phenopackets `biosamples.timeOfCollection` property supports several data types:

- `gestationalAge`: Measure of the age of a pregnancy.
- `Age`: Age represented as an ISO 8601 duration, for example `P40Y10M05D`.
- `AgeRange`: Age represented as a range.
- `OntologyClass`: Age represented by an ontology class.
- `Timestamp`: Specific date and time.
- `TimeInterval`: Time interval.

In contrast, the Beacon schema defines `biosamples.collectionDate` as a string containing the date of biosample collection in ISO 8601 format.

To preserve as much information as possible, Beacon Data Tools converts the Phenopackets `timeOfCollection` value into a string and stores it in the Beacon `collectionDate` property.

**Note:** This approach preserves the original information but does not fully correspond to the intended semantic meaning of the Beacon `collectionDate` field for every Phenopackets data type.

### Running the Phenopackets conversion

Save the Phenopacket JSON file in the following directory:

[`phenopackets-to-BFF`](https://github.com/EGA-archive/phenopackets-to-BFF)

Then execute:

```bash
docker exec phenopackets-to-BFF python working-w-phenopackets.py /usr/src/app/examples/phenopacket.json datasetId
```

Replace `datasetId` with the identifier of the dataset to which the generated Biosamples and Individuals should be linked.

To generate the records without associating them with a dataset, execute:

```bash
docker exec phenopackets-to-BFF python working-w-phenopackets.py /usr/src/app/examples/phenopacket.json
```

**Important:** The path `/usr/src/app/examples` must remain unchanged.

The resulting BFF files will be generated in the Phenopackets conversion directory.

**Development status:** This functionality is currently considered beta. If you encounter problems or have questions, please open an issue in the [Phenopackets-to-BFF repository](https://github.com/EGA-archive/phenopackets-to-BFF/issues).

# MongoDB Data Management

Beacon Data Tools supports direct interaction with MongoDB to populate and manage Beacon records.

The following sections describe how to export, remove and update records.

## Data Persistence

All parsed variants are inserted into the configured MongoDB database.

By default, records are stored in the `beacon` database, although this depends on your configuration.

MongoDB data is persistent:

- Once records are inserted, they remain stored until explicitly updated or deleted.
- Running a conversion again can add new records alongside previously inserted records.
- Exporting a collection retrieves the records currently stored in that collection, regardless of when they were inserted.

**Important:** Exporting a MongoDB collection does not automatically restrict the output to the records generated during the latest conversion.

If you want to export only a newly processed dataset, make sure the collection contains only the records you intend to export or use an appropriate filtering strategy.

## Exporting Records

If you have populated MongoDB using the VCF conversion pipeline and want to export the genomic variations as a BFF JSON file, you can use `mongoexport`.

For example:

```bash
docker exec data-tools-mongo mongoexport \
    --jsonArray \
    --uri "mongodb://root:example@127.0.0.1:27017/beacon?authSource=admin" \
    --collection genomicVariations \
    > genomicVariations.json
```

This command exports the `genomicVariations` collection into a JSON array.

The output file will be saved in the directory from which the command is executed.

If you want to save the exported file in `output_docs`, specify the corresponding output path.

### Exporting case-level data

If case-level data was enabled during VCF conversion, you must also export the `caseLevelData` and `targets` collections.

Export `caseLevelData`:

```bash
docker exec data-tools-mongo mongoexport \
    --jsonArray \
    --uri "mongodb://root:example@127.0.0.1:27017/beacon?authSource=admin" \
    --collection caseLevelData \
    > caseLevelData.json
```

Export `targets`:

```bash
docker exec data-tools-mongo mongoexport \
    --jsonArray \
    --uri "mongodb://root:example@127.0.0.1:27017/beacon?authSource=admin" \
    --collection targets \
    > targets.json
```

Make sure all required collections are exported when migrating a Beacon database containing case-level information.

## Removing a Dataset

Beacon Data Tools provides a script to remove a dataset and its associated records from the database.

To remove the dataset configured in `conf.py`, execute:

```bash
docker exec data-tools python remove_dataset.py
```

Alternatively, specify the dataset identifier:

```bash
docker exec data-tools python remove_dataset.py --datasetId MY_DATASET
```

The script uses the configured dataset identifier by default.

**Warning:** Removing a dataset is a destructive operation. Make sure that you have selected the correct dataset identifier and that you have a backup of any information you may need.

## Updating Existing Records

Beacon Data Tools supports updating existing Beacon records using a JSON file.

### Preparing the update file

First, configure the following parameters in `conf.py`:

```python
record_type = 'genomicVariation'
collection_name = 'genomicVariations'
```

Then create a JSON file named:

```text
update.json
```

Place the file in:

```text
files/updated_json/
```

The file must contain one or more valid Beacon v2 JSON records inside a JSON array.

Each record must include:

- An `id` matching an existing record in MongoDB.
- A `datasetId` matching the dataset associated with the existing record.

For example:

```json
[
  {
    "id": "record_001",
    "datasetId": "MY_DATASET",
    "info": {
      "updated": true
    }
  }
]
```

The example illustrates the structure only; the record must also contain valid properties for its corresponding Beacon model.

### Running the update

Once the update file has been prepared, execute:

```bash
docker exec data-tools python update_record.py
```

The script reads the records from `update.json` and updates the corresponding documents in MongoDB.

The update operation modifies the fields provided in the JSON file while preserving the existing fields that are not included in the update.

If the JSON document does not comply with the corresponding Beacon v2 model, the conversion will raise an exception.

# Using Custom Beacon Models

Beacon Data Tools allows users to work with custom Beacon data models in addition to the standard GA4GH model.

This functionality makes it possible to generate BFF documents using schemas developed for specific projects or implementations.

To use a custom model, you must first generate the corresponding Pydantic classes and integrate them into the validators directory.

## Prerequisites

Install [`datamodel-code-generator`](https://github.com/koxudaxi/datamodel-code-generator) in your local environment.

## Generate Pydantic classes

Use the following command to generate Pydantic classes from an official JSON schema:

```bash
datamodel-codegen \
    --url <url_to_schema> \
    --input-file-type jsonschema \
    --output <entry_type_name.py> \
    --class-name <Entry_type_name_with_capital_letter> \
    --allow-remote-refs
```

Replace the placeholders with the URL of your JSON schema, the output Python file and the desired class name.

## Integrate the generated classes

Create a new directory inside the `validators` directory using the name of your custom model.

For example:

```text
validators/
├── config.py
├── ga4gh/
└── EUCAIM/
```

Place the generated Pydantic classes inside the new directory.

For each generated entry type file, add the following import:

```python
from validators.config import ConfigModel
```

Then modify the root class of the generated entry type, replacing `BaseModel` with `ConfigModel`.

For example:

```python
class Biosamples(ConfigModel):
```

This ensures that the custom model uses the configuration and validation behaviour expected by Beacon Data Tools.

## Generate CSV templates

Once the custom model has been integrated, you can generate CSV templates from its JSON schemas.

For example:

```bash
docker exec -it data-tools python jsonschema_to_csv.py \
    https://raw.githubusercontent.com/ga4gh-beacon/beacon-v2/refs/heads/main/models/json/beacon-v2-default-model/biosamples/defaultSchema.json \
    ./output_docs/biosamples.csv
```

Replace the schema URL with the corresponding schema for your custom model.

After generating the templates:

1. Fill in the CSV files with your data.
2. Save them in the directory configured in `csv_folder`.
3. Make sure the filenames correspond to the expected entry types.
4. Run the CSV conversion script using the custom model name.

For example:

```bash
docker exec -it data-tools python csv_to_bff.py -m EUCAIM
```

The generated JSON documents will follow the custom model schemas and validation rules.

# Important Notes

## Output files and execution behaviour

Each new conversion starts a fresh output.

Previously, a second execution using `--json` could append data to an existing output file, silently accumulating duplicate variants.

This behaviour has been changed.

If you need to preserve the results from multiple executions, specify a different output directory for each run.

For large VCF datasets, consider using `--jsonl` instead of `--json`.

## Input and output paths

The command-line arguments follow these general conventions:

- Output arguments expect directory paths.
- File arguments expect file paths.
- Input arguments can accept either directories or file paths, depending on the script.

For the `genomicVariations_vcf.py` script, the input must point to a VCF file ending in `.vcf.gz`, or a wildcard pattern matching files with that extension.

For example:

```bash
docker exec -it data-tools python genomicVariations_vcf.py \
    --input "files/vcf/files_to_read/*.vcf.gz"
```

For the other conversion scripts, input files can be specified as CSV files.

If a directory is provided instead of an individual CSV file, the default filename for the corresponding entry type will be used. For example, `analyses_csv` resolves to `analyses.csv`.

**Docker volume consideration:** Make sure that large input files are located in directories correctly mounted into the container. Otherwise, Docker storage limitations may affect processing, particularly when handling large VCF files.

## File and directory structure

Beacon Data Tools expects the repository's predefined file and directory structure.

Changing the names or locations of required files and directories may prevent the scripts from finding their inputs, templates or configuration files.

Unless explicitly supported through configuration parameters, use the original directory structure.

# Acknowledgements

Beacon Data Tools has been developed thanks to the support and contributions of the [EGA Archive](https://ega-archive.org/) team.

Special thanks to:

- **Jordi Rambla**, for his guidance, support and invaluable contribution to making this project possible.

We would also like to thank the GA4GH Beacon community and all contributors to the Beacon v2 specifications and data models.

