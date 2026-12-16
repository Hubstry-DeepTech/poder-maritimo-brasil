-- requer: unctad
-- obrigatoria: sim
-- Frota mercante por bandeira de registro (UNCTADstat US.MerchantFleet), tipada,
-- só para os países da comparação e o mundo.
-- shiptype '0' é o total ("Total fleet"): não somar com os tipos 1 a 5.
-- Valor ausente ("Not applicable") fica NULL; `nota` traz quebras de série ("Break").
-- Unidades: milhares de toneladas de porte bruto (TPB/DWT) e de arqueação bruta (GT).
CREATE OR REPLACE VIEW `${projeto}.${dataset}.v_frota_bandeira` AS
SELECT
  d.iso3 AS pais_iso3,
  d.nome AS pais,
  d.nacional,
  SAFE_CAST(f.year AS INT64) AS ano,
  f.shiptype AS tipo_navio_cod,
  f.shiptype_label AS tipo_navio,
  f.shiptype = '0' AS total_frota,
  SAFE_CAST(NULLIF(TRIM(f.thousands_of_dead_weight_tons), '') AS FLOAT64) AS mil_tpb,
  SAFE_CAST(NULLIF(TRIM(f.thousands_of_gross_tonnage), '') AS FLOAT64) AS mil_gt,
  SAFE_CAST(NULLIF(TRIM(f.number_of_ships), '') AS INT64) AS navios,
  SAFE_CAST(NULLIF(TRIM(f.percentage_of_total_world), '') AS FLOAT64) AS pct_mundo,
  SAFE_CAST(NULLIF(TRIM(f.average_age_of_vessels_years), '') AS FLOAT64) AS idade_media_anos,
  NULLIF(TRIM(f.thousands_of_dead_weight_tons_footnote), '') AS nota,
  NULLIF(TRIM(f.thousands_of_dead_weight_tons_missing_value), '') AS ausencia
FROM `${projeto}.${dataset}.unctad_merchantfleet` AS f
JOIN `${projeto}.${dataset}.dim_paises` AS d ON d.unctad = f.economy;
