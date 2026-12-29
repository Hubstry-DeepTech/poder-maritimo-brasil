-- requer: unctad
-- obrigatoria: sim
-- Bandeira de registro x propriedade efetiva, por país e ano (2014 em diante).
-- Fontes: US.MerchantFleet (frota sob a bandeira do país, tipo '0' = total) e
-- US.FleetBeneficialOwners (frota de propriedade efetiva de empresas do país).
-- Códigos de bandeira da tabela de propriedade: '0000' = todas as bandeiras;
-- 'C00001' = "National flag"; '0000u' = "Foreign flag" (no campo do proprietário, o mesmo
-- '0000u' significa "World n.e.s."). Além deles, a tabela lista por nome só os maiores
-- registros: a bandeira nacional se lê em 'C00001', não no código do país.
-- Bandeira desconhecida: a UNCTAD não publica código para ela. É o resto
-- total - nacional - estrangeira, publicado à parte e nunca somado à estrangeira.
-- pct_propria_sob_bandeira_estrangeira = estrangeira / total (com a desconhecida no
-- denominador): é a conta que reproduz a Tabela II.5 do Review of Maritime Transport 2026,
-- embora a nota da tabela diga que o percentual considera só navios de bandeira conhecida.
-- Território: na tabela de propriedade, a bandeira nacional do Reino Unido inclui Ilha de
-- Man, Guernsey e Jersey, e a dos EUA, Porto Rico e Ilhas Virgens. US.MerchantFleet traz em
-- linhas próprias a Ilha de Man (833), Porto Rico (630, desde 2021) e as Ilhas Virgens
-- Americanas (850, desde 2017), e não tem linha para Guernsey nem Jersey.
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
    SUM(IF(o.flagofregistration = 'C00001',
           SAFE_CAST(NULLIF(TRIM(o.dead_weight_tons_in_thousands), '') AS FLOAT64), NULL)) AS propria_bandeira_nacional_mil_tpb,
    SUM(IF(o.flagofregistration = '0000u',
           SAFE_CAST(NULLIF(TRIM(o.dead_weight_tons_in_thousands), '') AS FLOAT64), NULL)) AS propria_bandeira_estrangeira_mil_tpb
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
  o.propria_bandeira_estrangeira_mil_tpb,
  ROUND(o.propria_mil_tpb - o.propria_bandeira_nacional_mil_tpb - o.propria_bandeira_estrangeira_mil_tpb, 3)
    AS propria_bandeira_desconhecida_mil_tpb,
  o.propria_bandeira_nacional_mil_tpb IS NOT NULL AS bandeira_detalhada,
  SAFE_DIVIDE(b.bandeira_mil_tpb, o.propria_mil_tpb) AS razao_bandeira_propriedade,
  SAFE_DIVIDE(o.propria_bandeira_estrangeira_mil_tpb, o.propria_mil_tpb) AS pct_propria_sob_bandeira_estrangeira
FROM dono AS o
FULL OUTER JOIN bandeira AS b ON b.pais_iso3 = o.pais_iso3 AND b.ano = o.ano
JOIN `${projeto}.${dataset}.dim_paises` AS p ON p.iso3 = COALESCE(o.pais_iso3, b.pais_iso3)
WHERE COALESCE(b.ano, o.ano) >= 2014
  -- Ano aberto pela fonte ainda sem nenhum valor ("Not applicable") não vira linha vazia.
  AND COALESCE(b.bandeira_mil_tpb, o.propria_mil_tpb,
               o.propria_bandeira_nacional_mil_tpb, o.propria_bandeira_estrangeira_mil_tpb) IS NOT NULL;
