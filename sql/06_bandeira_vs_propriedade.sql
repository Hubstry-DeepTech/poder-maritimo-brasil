-- requer: unctad
-- obrigatoria: sim
-- Bandeira de registro x propriedade efetiva, por país e ano (2014 em diante).
-- Fontes: US.MerchantFleet (frota sob a bandeira do país, tipo '0' = total) e
-- US.FleetBeneficialOwners (frota de propriedade efetiva de empresas do país;
-- bandeira '0000' = todas as bandeiras).
-- A tabela de propriedade só detalha as principais bandeiras do mundo. Quando a
-- bandeira do país não está entre elas (caso do Brasil), a frota própria sob
-- bandeira nacional fica NULL: ausência de dado, não zero.
-- razao_bandeira_propriedade compara duas frotas diferentes (a de bandeira pode
-- incluir navios de donos estrangeiros); é indicador indireto, não participação.
CREATE OR REPLACE VIEW `${projeto}.${dataset}.v_bandeira_vs_propriedade` AS
WITH bandeira AS (
  SELECT pais_iso3, ano, mil_tpb AS bandeira_mil_tpb
  FROM `${projeto}.${dataset}.v_frota_bandeira`
  WHERE total_frota AND nacional
),
dono AS (
  SELECT
    d.iso3 AS pais_iso3,
    SAFE_CAST(o.year AS INT64) AS ano,
    SUM(IF(o.flagofregistration = '0000',
           SAFE_CAST(NULLIF(TRIM(o.dead_weight_tons_in_thousands), '') AS FLOAT64), NULL)) AS propria_mil_tpb,
    SUM(IF(o.flagofregistration = d.unctad,
           SAFE_CAST(NULLIF(TRIM(o.dead_weight_tons_in_thousands), '') AS FLOAT64), NULL)) AS propria_bandeira_nacional_mil_tpb,
    LOGICAL_OR(o.flagofregistration = d.unctad) AS bandeira_detalhada
  FROM `${projeto}.${dataset}.unctad_fleetbeneficialowners` AS o
  JOIN `${projeto}.${dataset}.dim_paises` AS d ON d.unctad = o.beneficialownership AND d.nacional
  GROUP BY 1, 2
)
SELECT
  p.iso3 AS pais_iso3,
  p.nome AS pais,
  COALESCE(b.ano, o.ano) AS ano,
  b.bandeira_mil_tpb,
  o.propria_mil_tpb,
  o.propria_bandeira_nacional_mil_tpb,
  COALESCE(o.bandeira_detalhada, FALSE) AS bandeira_detalhada,
  SAFE_DIVIDE(b.bandeira_mil_tpb, o.propria_mil_tpb) AS razao_bandeira_propriedade,
  1 - SAFE_DIVIDE(o.propria_bandeira_nacional_mil_tpb, o.propria_mil_tpb) AS pct_propria_sob_bandeira_estrangeira
FROM dono AS o
FULL OUTER JOIN bandeira AS b ON b.pais_iso3 = o.pais_iso3 AND b.ano = o.ano
JOIN `${projeto}.${dataset}.dim_paises` AS p ON p.iso3 = COALESCE(o.pais_iso3, b.pais_iso3)
WHERE COALESCE(b.ano, o.ano) >= 2014;
