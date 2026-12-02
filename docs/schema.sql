-- irs_analysis schema: generated from src/pipeline/schema.yml by src/pipeline/dictionary.py.
-- load.py creates these tables itself; this file is for review.

CREATE SCHEMA IF NOT EXISTS irs_analysis;

-- One row per pipeline run (a master-DAG run, or a single step run by hand).
CREATE TABLE IF NOT EXISTS irs_analysis.pipeline_runs (
    run_id         bigserial PRIMARY KEY,
    started_at     timestamptz NOT NULL DEFAULT now(),
    finished_at    timestamptz,
    status         text NOT NULL DEFAULT 'running'
                   CHECK (status IN ('running', 'success', 'failed')),
    triggered_by   text,          -- 'airflow' or 'manual'
    airflow_run_id text,          -- Airflow dag_run.run_id, when run from Airflow
    git_sha        text,          -- code version that ran
    error          text
);

-- Every number we want to track over time: row counts, match rates,
-- placement rates, check failures. One row per (run, step, table, metric, dimension).
CREATE TABLE IF NOT EXISTS irs_analysis.run_metrics (
    run_id      bigint NOT NULL REFERENCES irs_analysis.pipeline_runs(run_id),
    step        text   NOT NULL,      -- e.g. 'load', 'match', 'geocode'
    table_name  text   NOT NULL,      -- '' when not about one table
    metric      text   NOT NULL,      -- e.g. 'rows', 'placed_pct', 'match_rate_rows'
    dimension   text   NOT NULL DEFAULT 'ALL',  -- e.g. a state, a method, or 'ALL'
    value       numeric,
    recorded_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (run_id, step, table_name, metric, dimension)
);

-- The data dictionary: generated from schema.yml on every load.
CREATE TABLE IF NOT EXISTS irs_analysis.data_dictionary (
    table_name   text NOT NULL,
    column_name  text NOT NULL,
    position     int  NOT NULL,
    data_type    text NOT NULL,
    is_key       boolean NOT NULL,
    nullable     boolean NOT NULL,
    allowed_values text,
    description  text NOT NULL,
    source_column text,
    PRIMARY KEY (table_name, column_name)
);

-- One row per table: what it is, its grain, key, source and owner.
CREATE TABLE IF NOT EXISTS irs_analysis.table_catalog (
    table_name  text PRIMARY KEY,
    description text NOT NULL,
    grain       text NOT NULL,
    key_columns text NOT NULL,
    source_file text,
    load_mode   text,
    owner       text,
    scope       text,
    last_loaded_run_id bigint,
    last_loaded_at     timestamptz
);
ALTER TABLE irs_analysis.table_catalog ADD COLUMN IF NOT EXISTS notes text;

-- Where each New England 990 / 990-EZ / 990-PF filing is located: its census tract, and how that tract was found (direct geocode, retry, or ZIP fallback).
-- One row per filing (EIN + tax year + form type).
CREATE TABLE IF NOT EXISTS irs_analysis.filing_placement (
    "ein" text NOT NULL CHECK ("ein" ~ '^[0-9]{9}$'),
    "tax_year" smallint NOT NULL,
    "form_type" text NOT NULL CHECK ("form_type" IN ('990', '990EZ', '990-PF')),
    "record_id" text NOT NULL,
    "org_name" text,
    "source_file" text,
    "street_clean" text,
    "city_clean" text,
    "state" text CHECK ("state" IN ('MA', 'CT', 'RI', 'NH', 'VT', 'ME')),
    "zip5" text CHECK ("zip5" ~ '^[0-9]{5}$'),
    "is_po_box" boolean,
    "geocode_status" text CHECK ("geocode_status" IN ('eligible_street', 'po_box')),
    "census_match_status" text CHECK ("census_match_status" IN ('Match', 'No_Match', 'Tie', 'Not_Submitted')),
    "fallback_reason" text CHECK ("fallback_reason" IN ('po_box', 'No_Match', 'Tie', 'no_house_number')),
    "geocode_method" text CHECK ("geocode_method" IN ('tract_direct', 'tract_retry')),
    "latitude" double precision,
    "longitude" double precision,
    "placement_method" text NOT NULL CHECK ("placement_method" IN ('tract_direct', 'tract_retry', 'zip_fallback_cluster', 'zip_fallback_area', 'unplaced')),
    "placement_precision" text NOT NULL CHECK ("placement_precision" IN ('tract', 'zip_approx', 'none')),
    "final_tract_geoid" text CHECK ("final_tract_geoid" ~ '^[0-9]{11}$'),
    "final_county_fips" text CHECK ("final_county_fips" ~ '^[0-9]{5}$'),
    "cluster_tract_orgs" integer,
    "zip_geocoded_orgs" integer,
    "cluster_share" numeric CHECK ("cluster_share" >= 0) CHECK ("cluster_share" <= 1),
    "zcta_overlap_share" numeric CHECK ("zcta_overlap_share" >= 0) CHECK ("zcta_overlap_share" <= 1),
    "n_tracts_in_zcta" integer,
    run_id bigint,
    loaded_at timestamptz,
    PRIMARY KEY ("ein", "tax_year", "form_type")
);

-- One location per organization, used as the shared organization list for all views. Picks the filing with the best placement, then the latest tax year.
-- One row per organization (EIN).
CREATE TABLE IF NOT EXISTS irs_analysis.org_placement (
    "ein" text NOT NULL CHECK ("ein" ~ '^[0-9]{9}$'),
    "tax_year" smallint NOT NULL,
    "form_type" text NOT NULL CHECK ("form_type" IN ('990', '990EZ', '990-PF')),
    "n_filings" smallint,
    "record_id" text,
    "org_name" text,
    "source_file" text,
    "street_clean" text,
    "city_clean" text,
    "state" text CHECK ("state" IN ('MA', 'CT', 'RI', 'NH', 'VT', 'ME')),
    "zip5" text CHECK ("zip5" ~ '^[0-9]{5}$'),
    "is_po_box" boolean,
    "geocode_status" text CHECK ("geocode_status" IN ('eligible_street', 'po_box')),
    "census_match_status" text CHECK ("census_match_status" IN ('Match', 'No_Match', 'Tie', 'Not_Submitted')),
    "fallback_reason" text CHECK ("fallback_reason" IN ('po_box', 'No_Match', 'Tie', 'no_house_number')),
    "geocode_method" text CHECK ("geocode_method" IN ('tract_direct', 'tract_retry')),
    "latitude" double precision,
    "longitude" double precision,
    "placement_method" text NOT NULL CHECK ("placement_method" IN ('tract_direct', 'tract_retry', 'zip_fallback_cluster', 'zip_fallback_area', 'unplaced')),
    "placement_precision" text NOT NULL CHECK ("placement_precision" IN ('tract', 'zip_approx', 'none')),
    "final_tract_geoid" text CHECK ("final_tract_geoid" ~ '^[0-9]{11}$'),
    "final_county_fips" text CHECK ("final_county_fips" ~ '^[0-9]{5}$'),
    "cluster_tract_orgs" integer,
    "zip_geocoded_orgs" integer,
    "cluster_share" numeric CHECK ("cluster_share" >= 0) CHECK ("cluster_share" <= 1),
    "zcta_overlap_share" numeric CHECK ("zcta_overlap_share" >= 0) CHECK ("zcta_overlap_share" <= 1),
    "n_tracts_in_zcta" integer,
    run_id bigint,
    loaded_at timestamptz,
    PRIMARY KEY ("ein")
);

-- How NTEE major-group letters are grouped into the nonprofit categories used in the views.
-- One row per NTEE major-group letter.
CREATE TABLE IF NOT EXISTS irs_analysis.ntee_category_map (
    "ntee_letter" text NOT NULL CHECK ("ntee_letter" ~ '^[A-Z]$'),
    "category" text NOT NULL CHECK ("category" IN ('Human services', 'Health', 'Education', 'Arts & culture', 'Environment & animals', 'Recreation & sports', 'Religion', 'Community & philanthropy', 'Other')),
    "category_description" text,
    run_id bigint,
    loaded_at timestamptz,
    PRIMARY KEY ("ntee_letter")
);

-- NTEE code and nonprofit category for every New England organization, from the IRS Business Master File.
-- One row per organization (EIN).
CREATE TABLE IF NOT EXISTS irs_analysis.org_ntee (
    "ein" text NOT NULL CHECK ("ein" ~ '^[0-9]{9}$'),
    "ntee_cd" text,
    "ntee_letter" text CHECK ("ntee_letter" ~ '^[A-Z]$'),
    "category" text NOT NULL CHECK ("category" IN ('Human services', 'Health', 'Education', 'Arts & culture', 'Environment & animals', 'Recreation & sports', 'Religion', 'Community & philanthropy', 'Other', 'Unknown (no NTEE code)')),
    "subsection" text,
    "foundation_code" text,
    "in_bmf" boolean,
    run_id bigint,
    loaded_at timestamptz,
    PRIMARY KEY ("ein")
);

-- Town (county subdivision) each Massachusetts organization is placed in, for town-level views.
-- One row per organization (EIN) placed in a Massachusetts tract.
CREATE TABLE IF NOT EXISTS irs_analysis.org_town (
    "ein" text NOT NULL CHECK ("ein" ~ '^[0-9]{9}$'),
    "town_geoid" text NOT NULL CHECK ("town_geoid" ~ '^[0-9]{10}$'),
    "town" text,
    "town_method" text NOT NULL CHECK ("town_method" IN ('point_in_town', 'nearest_town', 'zip_largest_overlap', 'tract_center')),
    run_id bigint,
    loaded_at timestamptz,
    PRIMARY KEY ("ein")
);

-- View 1 (nonprofit density vs. need) by census tract: population, poverty, income, student measures, nonprofits per 1,000 residents by type, desert classification and gap score.
-- One row per Massachusetts census tract.
CREATE TABLE IF NOT EXISTS irs_analysis.view1_tracts (
    "final_tract_geoid" text NOT NULL CHECK ("final_tract_geoid" ~ '^[0-9]{11}$'),
    "tract_name" text,
    "county_fips" text CHECK ("county_fips" ~ '^[0-9]{5}$'),
    "population" integer,
    "poverty_rate_pct" numeric CHECK ("poverty_rate_pct" >= 0) CHECK ("poverty_rate_pct" <= 100),
    "median_household_income" numeric,
    "median_age" numeric,
    "low_population_flag" boolean,
    "college_area_flag" boolean,
    "college_students" integer,
    "student_share_of_poverty_pct" numeric CHECK ("student_share_of_poverty_pct" >= 0) CHECK ("student_share_of_poverty_pct" <= 100),
    "poverty_rate_excl_students_pct" numeric CHECK ("poverty_rate_excl_students_pct" >= 0) CHECK ("poverty_rate_excl_students_pct" <= 100),
    "college_student_share_pct" numeric CHECK ("college_student_share_pct" >= 0) CHECK ("college_student_share_pct" <= 100),
    "n_all_nonprofits" integer CHECK ("n_all_nonprofits" >= 0),
    "per1k_all_nonprofits" numeric CHECK ("per1k_all_nonprofits" >= 0),
    "n_people_serving_human_services_health" integer CHECK ("n_people_serving_human_services_health" >= 0),
    "per1k_people_serving_human_services_health" numeric CHECK ("per1k_people_serving_human_services_health" >= 0),
    "n_human_services" integer CHECK ("n_human_services" >= 0),
    "per1k_human_services" numeric CHECK ("per1k_human_services" >= 0),
    "n_health" integer CHECK ("n_health" >= 0),
    "per1k_health" numeric CHECK ("per1k_health" >= 0),
    "n_education" integer CHECK ("n_education" >= 0),
    "per1k_education" numeric CHECK ("per1k_education" >= 0),
    "n_arts_culture" integer CHECK ("n_arts_culture" >= 0),
    "per1k_arts_culture" numeric CHECK ("per1k_arts_culture" >= 0),
    "n_environment_animals" integer CHECK ("n_environment_animals" >= 0),
    "per1k_environment_animals" numeric CHECK ("per1k_environment_animals" >= 0),
    "n_recreation_sports" integer CHECK ("n_recreation_sports" >= 0),
    "per1k_recreation_sports" numeric CHECK ("per1k_recreation_sports" >= 0),
    "n_religion" integer CHECK ("n_religion" >= 0),
    "per1k_religion" numeric CHECK ("per1k_religion" >= 0),
    "n_community_philanthropy" integer CHECK ("n_community_philanthropy" >= 0),
    "per1k_community_philanthropy" numeric CHECK ("per1k_community_philanthropy" >= 0),
    "n_other" integer CHECK ("n_other" >= 0),
    "per1k_other" numeric CHECK ("per1k_other" >= 0),
    "n_unknown_no_ntee_code" integer CHECK ("n_unknown_no_ntee_code" >= 0),
    "per1k_unknown_no_ntee_code" numeric CHECK ("per1k_unknown_no_ntee_code" >= 0),
    "group_all_nonprofits" text CHECK ("group_all_nonprofits" IN ('Possible nonprofit desert', 'Possible over-concentration', 'High need, many nonprofits', 'Other', 'Low population (excluded)')),
    "gap_all_nonprofits" numeric CHECK ("gap_all_nonprofits" >= -100) CHECK ("gap_all_nonprofits" <= 100),
    "group_people_serving_human_services_health" text CHECK ("group_people_serving_human_services_health" IN ('Possible nonprofit desert', 'Possible over-concentration', 'High need, many nonprofits', 'Other', 'Low population (excluded)')),
    "gap_people_serving_human_services_health" numeric CHECK ("gap_people_serving_human_services_health" >= -100) CHECK ("gap_people_serving_human_services_health" <= 100),
    run_id bigint,
    loaded_at timestamptz,
    PRIMARY KEY ("final_tract_geoid")
);

-- View 1 (nonprofit density vs. need) by town: population, poverty, income, student measures, nonprofits per 1,000 residents by type, desert classification and gap score for every type.
-- One row per Massachusetts city or town (county subdivision).
CREATE TABLE IF NOT EXISTS irs_analysis.view1_towns (
    "town_geoid" text NOT NULL CHECK ("town_geoid" ~ '^[0-9]{10}$'),
    "town" text,
    "population" integer,
    "poverty_rate_pct" numeric CHECK ("poverty_rate_pct" >= 0) CHECK ("poverty_rate_pct" <= 100),
    "median_household_income" numeric,
    "low_population_flag" boolean,
    "college_area_flag" boolean,
    "college_students" integer,
    "student_share_of_poverty_pct" numeric CHECK ("student_share_of_poverty_pct" >= 0) CHECK ("student_share_of_poverty_pct" <= 100),
    "poverty_rate_excl_students_pct" numeric CHECK ("poverty_rate_excl_students_pct" >= 0) CHECK ("poverty_rate_excl_students_pct" <= 100),
    "college_student_share_pct" numeric CHECK ("college_student_share_pct" >= 0) CHECK ("college_student_share_pct" <= 100),
    "n_all_nonprofits" integer CHECK ("n_all_nonprofits" >= 0),
    "per1k_all_nonprofits" numeric CHECK ("per1k_all_nonprofits" >= 0),
    "n_people_serving_human_services_health" integer CHECK ("n_people_serving_human_services_health" >= 0),
    "per1k_people_serving_human_services_health" numeric CHECK ("per1k_people_serving_human_services_health" >= 0),
    "n_human_services" integer CHECK ("n_human_services" >= 0),
    "per1k_human_services" numeric CHECK ("per1k_human_services" >= 0),
    "n_health" integer CHECK ("n_health" >= 0),
    "per1k_health" numeric CHECK ("per1k_health" >= 0),
    "n_education" integer CHECK ("n_education" >= 0),
    "per1k_education" numeric CHECK ("per1k_education" >= 0),
    "n_arts_culture" integer CHECK ("n_arts_culture" >= 0),
    "per1k_arts_culture" numeric CHECK ("per1k_arts_culture" >= 0),
    "n_environment_animals" integer CHECK ("n_environment_animals" >= 0),
    "per1k_environment_animals" numeric CHECK ("per1k_environment_animals" >= 0),
    "n_recreation_sports" integer CHECK ("n_recreation_sports" >= 0),
    "per1k_recreation_sports" numeric CHECK ("per1k_recreation_sports" >= 0),
    "n_religion" integer CHECK ("n_religion" >= 0),
    "per1k_religion" numeric CHECK ("per1k_religion" >= 0),
    "n_community_philanthropy" integer CHECK ("n_community_philanthropy" >= 0),
    "per1k_community_philanthropy" numeric CHECK ("per1k_community_philanthropy" >= 0),
    "n_other" integer CHECK ("n_other" >= 0),
    "per1k_other" numeric CHECK ("per1k_other" >= 0),
    "n_unknown_no_ntee_code" integer CHECK ("n_unknown_no_ntee_code" >= 0),
    "per1k_unknown_no_ntee_code" numeric CHECK ("per1k_unknown_no_ntee_code" >= 0),
    "group_all_nonprofits" text CHECK ("group_all_nonprofits" IN ('Possible nonprofit desert', 'Possible over-concentration', 'High need, many nonprofits', 'Other', 'Low population (excluded)')),
    "gap_all_nonprofits" numeric CHECK ("gap_all_nonprofits" >= -100) CHECK ("gap_all_nonprofits" <= 100),
    "group_people_serving_human_services_health" text CHECK ("group_people_serving_human_services_health" IN ('Possible nonprofit desert', 'Possible over-concentration', 'High need, many nonprofits', 'Other', 'Low population (excluded)')),
    "gap_people_serving_human_services_health" numeric CHECK ("gap_people_serving_human_services_health" >= -100) CHECK ("gap_people_serving_human_services_health" <= 100),
    "group_human_services" text CHECK ("group_human_services" IN ('Possible nonprofit desert', 'Possible over-concentration', 'High need, many nonprofits', 'Other', 'Low population (excluded)')),
    "gap_human_services" numeric CHECK ("gap_human_services" >= -100) CHECK ("gap_human_services" <= 100),
    "group_health" text CHECK ("group_health" IN ('Possible nonprofit desert', 'Possible over-concentration', 'High need, many nonprofits', 'Other', 'Low population (excluded)')),
    "gap_health" numeric CHECK ("gap_health" >= -100) CHECK ("gap_health" <= 100),
    "group_education" text CHECK ("group_education" IN ('Possible nonprofit desert', 'Possible over-concentration', 'High need, many nonprofits', 'Other', 'Low population (excluded)')),
    "gap_education" numeric CHECK ("gap_education" >= -100) CHECK ("gap_education" <= 100),
    "group_arts_culture" text CHECK ("group_arts_culture" IN ('Possible nonprofit desert', 'Possible over-concentration', 'High need, many nonprofits', 'Other', 'Low population (excluded)')),
    "gap_arts_culture" numeric CHECK ("gap_arts_culture" >= -100) CHECK ("gap_arts_culture" <= 100),
    "group_environment_animals" text CHECK ("group_environment_animals" IN ('Possible nonprofit desert', 'Possible over-concentration', 'High need, many nonprofits', 'Other', 'Low population (excluded)')),
    "gap_environment_animals" numeric CHECK ("gap_environment_animals" >= -100) CHECK ("gap_environment_animals" <= 100),
    "group_recreation_sports" text CHECK ("group_recreation_sports" IN ('Possible nonprofit desert', 'Possible over-concentration', 'High need, many nonprofits', 'Other', 'Low population (excluded)')),
    "gap_recreation_sports" numeric CHECK ("gap_recreation_sports" >= -100) CHECK ("gap_recreation_sports" <= 100),
    "group_religion" text CHECK ("group_religion" IN ('Possible nonprofit desert', 'Possible over-concentration', 'High need, many nonprofits', 'Other', 'Low population (excluded)')),
    "gap_religion" numeric CHECK ("gap_religion" >= -100) CHECK ("gap_religion" <= 100),
    "group_community_philanthropy" text CHECK ("group_community_philanthropy" IN ('Possible nonprofit desert', 'Possible over-concentration', 'High need, many nonprofits', 'Other', 'Low population (excluded)')),
    "gap_community_philanthropy" numeric CHECK ("gap_community_philanthropy" >= -100) CHECK ("gap_community_philanthropy" <= 100),
    run_id bigint,
    loaded_at timestamptz,
    PRIMARY KEY ("town_geoid")
);

-- View 1 summary by nonprofit type (tract level): how many tracts and residents are possible deserts or over-concentrated, and the quarter cut-offs used.
-- One row per nonprofit type (filter).
CREATE TABLE IF NOT EXISTS irs_analysis.view1_desert_summary_tracts (
    "filter" text NOT NULL,
    "desert_tracts" integer,
    "desert_residents" integer,
    "desert_per_1k" numeric,
    "overconc_tracts" integer,
    "overconc_residents" integer,
    "overconc_per_1k" numeric,
    "poverty_cutoff_top_pct" numeric,
    "density_cutoff_bottom" numeric,
    "density_cutoff_top" numeric,
    "tracts_with_zero_pct" numeric,
    "desert_tracts_college_flagged" integer,
    run_id bigint,
    loaded_at timestamptz,
    PRIMARY KEY ("filter")
);

-- View 1 summary by nonprofit type (town level): how many towns and residents are possible deserts or over-concentrated, and the quarter cut-offs used.
-- One row per nonprofit type (filter).
CREATE TABLE IF NOT EXISTS irs_analysis.view1_desert_summary_towns (
    "filter" text NOT NULL,
    "desert_towns" integer,
    "desert_residents" integer,
    "desert_per_1k" numeric,
    "overconc_towns" integer,
    "overconc_residents" integer,
    "overconc_per_1k" numeric,
    "poverty_cutoff_top_pct" numeric,
    "density_cutoff_bottom" numeric,
    "density_cutoff_top" numeric,
    "towns_with_zero_pct" numeric,
    "desert_towns_college_flagged" integer,
    run_id bigint,
    loaded_at timestamptz,
    PRIMARY KEY ("filter")
);

-- Nonprofit types (filters) used in Views 1 and 3: what each includes and which maps use it.
-- One row per nonprofit type (filter).
CREATE TABLE IF NOT EXISTS irs_analysis.view1_filter_definitions (
    "filter" text NOT NULL,
    "includes" text,
    "tract_map" text,
    "town_map" text,
    run_id bigint,
    loaded_at timestamptz,
    PRIMARY KEY ("filter")
);

-- View 3 (nonprofit mix) by census tract: need group, and counts and share of each nonprofit type. One row per area, in the format agreed for the combined map.
-- One row per Massachusetts census tract.
CREATE TABLE IF NOT EXISTS irs_analysis.view3_tracts (
    "final_tract_geoid" text NOT NULL CHECK ("final_tract_geoid" ~ '^[0-9]{11}$'),
    "tract_name" text,
    "population" integer,
    "poverty_rate_pct" numeric CHECK ("poverty_rate_pct" >= 0) CHECK ("poverty_rate_pct" <= 100),
    "median_household_income" numeric,
    "college_area_flag" boolean,
    "need_group" text NOT NULL CHECK ("need_group" IN ('High need', 'Middle', 'Low need', 'Low population (excluded)')),
    "n_all_nonprofits" integer,
    "n_known" integer,
    "n_human_services" integer,
    "n_health" integer,
    "n_education" integer,
    "n_arts_culture" integer,
    "n_environment_animals" integer,
    "n_recreation_sports" integer,
    "n_religion" integer,
    "n_community_philanthropy" integer,
    "n_other" integer,
    "n_unknown_no_ntee_code" integer,
    "share_human_services" numeric CHECK ("share_human_services" >= 0) CHECK ("share_human_services" <= 100),
    "share_health" numeric CHECK ("share_health" >= 0) CHECK ("share_health" <= 100),
    "share_education" numeric CHECK ("share_education" >= 0) CHECK ("share_education" <= 100),
    "share_arts_culture" numeric CHECK ("share_arts_culture" >= 0) CHECK ("share_arts_culture" <= 100),
    "share_environment_animals" numeric CHECK ("share_environment_animals" >= 0) CHECK ("share_environment_animals" <= 100),
    "share_recreation_sports" numeric CHECK ("share_recreation_sports" >= 0) CHECK ("share_recreation_sports" <= 100),
    "share_religion" numeric CHECK ("share_religion" >= 0) CHECK ("share_religion" <= 100),
    "share_community_philanthropy" numeric CHECK ("share_community_philanthropy" >= 0) CHECK ("share_community_philanthropy" <= 100),
    "share_other" numeric CHECK ("share_other" >= 0) CHECK ("share_other" <= 100),
    run_id bigint,
    loaded_at timestamptz,
    PRIMARY KEY ("final_tract_geoid")
);

-- View 3 (nonprofit mix) by town: need group, and counts and share of each nonprofit type. One row per area, in the format agreed for the combined map.
-- One row per Massachusetts city or town.
CREATE TABLE IF NOT EXISTS irs_analysis.view3_towns (
    "town_geoid" text NOT NULL CHECK ("town_geoid" ~ '^[0-9]{10}$'),
    "town" text,
    "population" integer,
    "poverty_rate_pct" numeric CHECK ("poverty_rate_pct" >= 0) CHECK ("poverty_rate_pct" <= 100),
    "median_household_income" numeric,
    "college_area_flag" boolean,
    "need_group" text NOT NULL CHECK ("need_group" IN ('High need', 'Middle', 'Low need', 'Low population (excluded)')),
    "n_all_nonprofits" integer,
    "n_known" integer,
    "n_human_services" integer,
    "n_health" integer,
    "n_education" integer,
    "n_arts_culture" integer,
    "n_environment_animals" integer,
    "n_recreation_sports" integer,
    "n_religion" integer,
    "n_community_philanthropy" integer,
    "n_other" integer,
    "n_unknown_no_ntee_code" integer,
    "share_human_services" numeric CHECK ("share_human_services" >= 0) CHECK ("share_human_services" <= 100),
    "share_health" numeric CHECK ("share_health" >= 0) CHECK ("share_health" <= 100),
    "share_education" numeric CHECK ("share_education" >= 0) CHECK ("share_education" <= 100),
    "share_arts_culture" numeric CHECK ("share_arts_culture" >= 0) CHECK ("share_arts_culture" <= 100),
    "share_environment_animals" numeric CHECK ("share_environment_animals" >= 0) CHECK ("share_environment_animals" <= 100),
    "share_recreation_sports" numeric CHECK ("share_recreation_sports" >= 0) CHECK ("share_recreation_sports" <= 100),
    "share_religion" numeric CHECK ("share_religion" >= 0) CHECK ("share_religion" <= 100),
    "share_community_philanthropy" numeric CHECK ("share_community_philanthropy" >= 0) CHECK ("share_community_philanthropy" <= 100),
    "share_other" numeric CHECK ("share_other" >= 0) CHECK ("share_other" <= 100),
    run_id bigint,
    loaded_at timestamptz,
    PRIMARY KEY ("town_geoid")
);

-- Every 990-PF grant made by a New England foundation, or made to a New England recipient, with the recipient EIN found by matching (exact Task 3 match, else fuzzy F1/F2/F3).
-- One row per grant line (foundation EIN + tax year + line number).
CREATE TABLE IF NOT EXISTS irs_analysis.grants (
    "filer_ein" text NOT NULL CHECK ("filer_ein" ~ '^[0-9]{9}$'),
    "tax_year" smallint NOT NULL,
    "line_number" text NOT NULL,
    "filer_state" text CHECK ("filer_state" ~ '^[A-Z]{2}$'),
    "recipient_state" text CHECK ("recipient_state" ~ '^[A-Z]{2}$'),
    "recipient_ein" text CHECK ("recipient_ein" ~ '^[0-9]{9}$'),
    "match_method" text,
    "match_tier" text NOT NULL CHECK ("match_tier" IN ('T3_VERIFIED', 'T3_NAME', 'T3_FLAGGED', 'MATCHED_F1', 'MATCHED_F2', 'MATCHED_F3', 'AMBIGUOUS', 'BELOW_THRESHOLD', 'NO_CANDIDATE', 'NOT_FUZZY_GOVERNMENT', 'NOT_FUZZY_ELIGIBLE', 'GOV_NAME_REVIEW', 'SET_ASIDE')),
    "is_matched" boolean NOT NULL,
    "recipient_class" text CHECK ("recipient_class" IN ('organization', 'government', 'individual', 'foreign', 'unspecified', 'unidentifiable')),
    "amount" numeric,
    run_id bigint,
    loaded_at timestamptz,
    PRIMARY KEY ("filer_ein", "tax_year", "line_number")
);

-- Pass-through label for each grant: whether the recipient passes the money on to other grantees (donor-advised fund sponsor, community foundation, federated giving, public or private foundation) or is a direct recipient. Used by the View 2 pass-through toggle.
-- One row per grant line (same key as grants).
CREATE TABLE IF NOT EXISTS irs_analysis.grant_passthrough (
    "filer_ein" text NOT NULL CHECK ("filer_ein" ~ '^[0-9]{9}$'),
    "tax_year" smallint NOT NULL,
    "line_number" text NOT NULL,
    "recipient_ntee" text,
    "passthrough_type" text NOT NULL CHECK ("passthrough_type" IN ('direct', 'daf_sponsor', 'community_foundation', 'federated_giving', 'public_foundation', 'private_foundation', 'unmatched')),
    "is_passthrough" boolean NOT NULL,
    run_id bigint,
    loaded_at timestamptz,
    PRIMARY KEY ("filer_ein", "tax_year", "line_number")
);

-- Why grants from New England foundations did not get a recipient EIN, by reason and recipient class. Documents the unmatched share for the client.
-- One row per foundation state x reason x recipient class.
CREATE TABLE IF NOT EXISTS irs_analysis.grants_unmatched_breakdown (
    "filer_state" text NOT NULL CHECK ("filer_state" IN ('CT', 'MA', 'ME', 'NH', 'RI', 'VT')),
    "category" text NOT NULL,
    "label" text,
    "recipient_class" text NOT NULL CHECK ("recipient_class" IN ('organization', 'government', 'individual', 'foreign', 'unspecified', 'unidentifiable')),
    "rows" integer CHECK ("rows" >= 0),
    "dollars" numeric,
    "pct_of_eligible_rows" numeric,
    run_id bigint,
    loaded_at timestamptz,
    PRIMARY KEY ("filer_state", "category", "recipient_class")
);

-- Census tract of every matched grant recipient registered in New England, by its IRS-registered address (reused from org_placement when the recipient files a 990 itself, else its BMF address geocoded, else ZIP fallback). View 2 places grant dollars with this table.
-- One row per recipient EIN.
CREATE TABLE IF NOT EXISTS irs_analysis.recipient_placement (
    "recipient_ein" text NOT NULL CHECK ("recipient_ein" ~ '^[0-9]{9}$'),
    "state" text CHECK ("state" IN ('CT', 'MA', 'ME', 'NH', 'RI', 'VT')),
    "n_grants" integer CHECK ("n_grants" >= 0),
    "total_amount" numeric,
    "placement_method" text NOT NULL CHECK ("placement_method" IN ('tract_direct', 'tract_retry', 'zip_fallback_cluster', 'zip_fallback_area', 'unplaced')),
    "placement_precision" text NOT NULL CHECK ("placement_precision" IN ('tract', 'zip_approx', 'none')),
    "final_tract_geoid" text CHECK ("final_tract_geoid" ~ '^[0-9]{11}$'),
    "final_county_fips" text CHECK ("final_county_fips" ~ '^[0-9]{5}$'),
    "source" text NOT NULL CHECK ("source" IN ('filer_placement', 'bmf_geocode', 'bmf_zip', 'none')),
    "unplaced_reason" text CHECK ("unplaced_reason" IN ('government_no_bmf', 'revoked_ein', 'unlisted_ein', 'no_address', 'zip_not_placeable')),
    "census_match_status" text CHECK ("census_match_status" IN ('Match', 'No_Match', 'Tie')),
    "latitude" double precision,
    "longitude" double precision,
    "zip5" text CHECK ("zip5" ~ '^[0-9]{5}$'),
    "main_match_method" text,
    run_id bigint,
    loaded_at timestamptz,
    PRIMARY KEY ("recipient_ein")
);

-- View 2 (where foundation money lands) by census tract: foundation grant dollars received per resident, with and without pass-through recipients, next to poverty and income. Money is placed at the recipient's registered address.
-- One row per Massachusetts census tract.
CREATE TABLE IF NOT EXISTS irs_analysis.view2_tracts (
    "final_tract_geoid" text NOT NULL CHECK ("final_tract_geoid" ~ '^[0-9]{11}$'),
    "tract_name" text,
    "population" integer CHECK ("population" >= 0),
    "poverty_rate_pct" numeric CHECK ("poverty_rate_pct" >= 0) CHECK ("poverty_rate_pct" <= 100),
    "median_household_income" numeric,
    "need_group" text NOT NULL CHECK ("need_group" IN ('High need', 'Middle', 'Low need', 'Low population (excluded)')),
    "income_group" text NOT NULL CHECK ("income_group" IN ('Lowest income quarter', 'Second quarter', 'Third quarter', 'Highest income quarter', 'Low population (excluded)')),
    "low_population_flag" boolean,
    "college_area_flag" boolean,
    "n_grants" integer CHECK ("n_grants" >= 0),
    "n_recipients" integer CHECK ("n_recipients" >= 0),
    "grant_dollars" numeric CHECK ("grant_dollars" >= 0),
    "grant_dollars_per_resident" numeric CHECK ("grant_dollars_per_resident" >= 0),
    "grant_dollars_per_1k" numeric CHECK ("grant_dollars_per_1k" >= 0),
    "grant_dollars_excl_passthrough" numeric CHECK ("grant_dollars_excl_passthrough" >= 0),
    "grant_dollars_per_resident_excl_passthrough" numeric CHECK ("grant_dollars_per_resident_excl_passthrough" >= 0),
    "grant_dollars_per_1k_excl_passthrough" numeric CHECK ("grant_dollars_per_1k_excl_passthrough" >= 0),
    "passthrough_dollars" numeric CHECK ("passthrough_dollars" >= 0),
    "dollars_placed_by_zip" numeric CHECK ("dollars_placed_by_zip" >= 0),
    "dollars_unmatched_recipient" numeric CHECK ("dollars_unmatched_recipient" >= 0),
    run_id bigint,
    loaded_at timestamptz,
    PRIMARY KEY ("final_tract_geoid")
);

-- View 2 (where foundation money lands) by town: foundation grant dollars received per resident, with and without pass-through recipients, next to poverty and income. Money is placed at the recipient's registered address.
-- One row per Massachusetts city or town.
CREATE TABLE IF NOT EXISTS irs_analysis.view2_towns (
    "town_geoid" text NOT NULL CHECK ("town_geoid" ~ '^[0-9]{10}$'),
    "town" text,
    "population" integer CHECK ("population" >= 0),
    "poverty_rate_pct" numeric CHECK ("poverty_rate_pct" >= 0) CHECK ("poverty_rate_pct" <= 100),
    "median_household_income" numeric,
    "need_group" text NOT NULL CHECK ("need_group" IN ('High need', 'Middle', 'Low need', 'Low population (excluded)')),
    "income_group" text NOT NULL CHECK ("income_group" IN ('Lowest income quarter', 'Second quarter', 'Third quarter', 'Highest income quarter', 'Low population (excluded)')),
    "low_population_flag" boolean,
    "college_area_flag" boolean,
    "n_grants" integer CHECK ("n_grants" >= 0),
    "n_recipients" integer CHECK ("n_recipients" >= 0),
    "grant_dollars" numeric CHECK ("grant_dollars" >= 0),
    "grant_dollars_per_resident" numeric CHECK ("grant_dollars_per_resident" >= 0),
    "grant_dollars_per_1k" numeric CHECK ("grant_dollars_per_1k" >= 0),
    "grant_dollars_excl_passthrough" numeric CHECK ("grant_dollars_excl_passthrough" >= 0),
    "grant_dollars_per_resident_excl_passthrough" numeric CHECK ("grant_dollars_per_resident_excl_passthrough" >= 0),
    "grant_dollars_per_1k_excl_passthrough" numeric CHECK ("grant_dollars_per_1k_excl_passthrough" >= 0),
    "passthrough_dollars" numeric CHECK ("passthrough_dollars" >= 0),
    "dollars_placed_by_zip" numeric CHECK ("dollars_placed_by_zip" >= 0),
    "dollars_unmatched_recipient" numeric CHECK ("dollars_unmatched_recipient" >= 0),
    run_id bigint,
    loaded_at timestamptz,
    PRIMARY KEY ("town_geoid")
);

-- View 3 summary (tract level): share of each nonprofit type in high-, middle- and low-need areas.
-- One row per need group x nonprofit type.
CREATE TABLE IF NOT EXISTS irs_analysis.view3_mix_summary_tracts (
    "need_group" text NOT NULL CHECK ("need_group" IN ('High need', 'Middle', 'Low need')),
    "category" text NOT NULL CHECK ("category" IN ('Human services', 'Health', 'Education', 'Arts & culture', 'Environment & animals', 'Recreation & sports', 'Religion', 'Community & philanthropy', 'Other', 'Unknown (no NTEE code)')),
    "organizations" integer CHECK ("organizations" >= 0),
    "residents" integer CHECK ("residents" >= 0),
    "per_1k_residents" numeric CHECK ("per_1k_residents" >= 0),
    "share_of_known_pct" numeric CHECK ("share_of_known_pct" >= 0) CHECK ("share_of_known_pct" <= 100),
    "share_of_all_pct" numeric CHECK ("share_of_all_pct" >= 0) CHECK ("share_of_all_pct" <= 100),
    run_id bigint,
    loaded_at timestamptz,
    PRIMARY KEY ("need_group", "category")
);

-- View 3 summary (town level): share of each nonprofit type in high-, middle- and low-need areas.
-- One row per need group x nonprofit type.
CREATE TABLE IF NOT EXISTS irs_analysis.view3_mix_summary_towns (
    "need_group" text NOT NULL CHECK ("need_group" IN ('High need', 'Middle', 'Low need')),
    "category" text NOT NULL CHECK ("category" IN ('Human services', 'Health', 'Education', 'Arts & culture', 'Environment & animals', 'Recreation & sports', 'Religion', 'Community & philanthropy', 'Other', 'Unknown (no NTEE code)')),
    "organizations" integer CHECK ("organizations" >= 0),
    "residents" integer CHECK ("residents" >= 0),
    "per_1k_residents" numeric CHECK ("per_1k_residents" >= 0),
    "share_of_known_pct" numeric CHECK ("share_of_known_pct" >= 0) CHECK ("share_of_known_pct" <= 100),
    "share_of_all_pct" numeric CHECK ("share_of_all_pct" >= 0) CHECK ("share_of_all_pct" <= 100),
    run_id bigint,
    loaded_at timestamptz,
    PRIMARY KEY ("need_group", "category")
);

-- View 3 summary (tract level): share of areas with at least one nonprofit of each type (the main View 3 measure).
-- One row per need group x nonprofit type.
CREATE TABLE IF NOT EXISTS irs_analysis.view3_presence_summary_tracts (
    "need_group" text NOT NULL CHECK ("need_group" IN ('High need', 'Middle', 'Low need')),
    "category" text NOT NULL CHECK ("category" IN ('All nonprofits', 'Human services', 'Health', 'Education', 'Arts & culture', 'Environment & animals', 'Recreation & sports', 'Religion', 'Community & philanthropy', 'Other')),
    "areas" integer CHECK ("areas" >= 0),
    "areas_with_any" integer CHECK ("areas_with_any" >= 0),
    "pct_areas_with_any" numeric CHECK ("pct_areas_with_any" >= 0) CHECK ("pct_areas_with_any" <= 100),
    run_id bigint,
    loaded_at timestamptz,
    PRIMARY KEY ("need_group", "category")
);

-- View 3 summary (town level): share of areas with at least one nonprofit of each type (the main View 3 measure).
-- One row per need group x nonprofit type.
CREATE TABLE IF NOT EXISTS irs_analysis.view3_presence_summary_towns (
    "need_group" text NOT NULL CHECK ("need_group" IN ('High need', 'Middle', 'Low need')),
    "category" text NOT NULL CHECK ("category" IN ('All nonprofits', 'Human services', 'Health', 'Education', 'Arts & culture', 'Environment & animals', 'Recreation & sports', 'Religion', 'Community & philanthropy', 'Other')),
    "areas" integer CHECK ("areas" >= 0),
    "areas_with_any" integer CHECK ("areas_with_any" >= 0),
    "pct_areas_with_any" numeric CHECK ("pct_areas_with_any" >= 0) CHECK ("pct_areas_with_any" <= 100),
    run_id bigint,
    loaded_at timestamptz,
    PRIMARY KEY ("need_group", "category")
);
