-- requer: crisher_souva
-- obrigatoria: sim
-- Poder naval por país e ano (Crisher & Souva, Power at Sea 2.0, 1865-2025), só para
-- os países da comparação. Fonte: tabela principal naval_poweratsea_v2_data_1865_2025.
-- A tabela auxiliar do modelo dos autores (naval_poweratsea_surmodel_data) fica fora.
--
-- Normalização: o Stata gravou códigos e anos como decimais ("140.0"). Só valores
-- inteiros são aceitos; um valor fracionário (ex.: "140.5") vira NULL e a linha sai da
-- junção, em vez de ser arredondado. Campos ausentes permanecem NULL, nunca zero.
--
-- Interpretação: tonelagem e navy_strength medem a dimensão material das frotas
-- militares segundo a metodologia dos autores. Não são medidas integrais do poder
-- marítimo (que inclui marinha mercante, portos, comércio e instituições).
--
-- Navios acima de 10 mil t: a base traz duas contagens com universos diferentes.
-- bigship10k (navios_acima_10mil_t) é a contagem-base dos autores; bigships10k_grandtotal
-- (navios_acima_10mil_t_com_anfibios) soma a base e os navios anfíbios, segundo o rótulo
-- do arquivo Stata. Diferem em 215 de 788 observações (ex.: Brasil 2025: 0 e 2). As duas
-- são publicadas lado a lado, com o universo explícito; nenhuma substitui a outra.
CREATE OR REPLACE VIEW `${projeto}.${dataset}.v_poder_naval` AS
WITH base AS (
  SELECT
    n.*,
    SAFE_CAST(n.cowcode AS FLOAT64) AS cow_f,
    SAFE_CAST(n.year AS FLOAT64) AS ano_f
  FROM `${projeto}.${dataset}.naval_poweratsea_v2_data_1865_2025` AS n
),
normalizada AS (
  SELECT
    *,
    IF(cow_f = TRUNC(cow_f), CAST(cow_f AS INT64), NULL) AS cow,
    IF(ano_f = TRUNC(ano_f), CAST(ano_f AS INT64), NULL) AS ano
  FROM base
)
SELECT
  d.iso3 AS pais_iso3,
  d.nome AS pais,
  b.cow,
  b.ano,
  SAFE_CAST(NULLIF(TRIM(b.grandtotal_ton), '') AS FLOAT64) AS tonelagem_total,
  SAFE_CAST(NULLIF(TRIM(b.base_ton), '') AS FLOAT64) AS tonelagem_base,
  SAFE_CAST(NULLIF(TRIM(b.grandtotal_prop), '') AS FLOAT64) AS participacao_tonelagem_mundial,
  SAFE_CAST(NULLIF(TRIM(b.navy_strength), '') AS FLOAT64) AS navy_strength,
  SAFE_CAST(SAFE_CAST(NULLIF(TRIM(b.grandtotal_count), '') AS FLOAT64) AS INT64) AS navios_total,
  SAFE_CAST(SAFE_CAST(NULLIF(TRIM(b.aircraftcarriers), '') AS FLOAT64) AS INT64) AS porta_avioes,
  SAFE_CAST(SAFE_CAST(NULLIF(TRIM(b.battleships), '') AS FLOAT64) AS INT64) AS encouracados,
  SAFE_CAST(SAFE_CAST(NULLIF(TRIM(b.nukeattsubs), '') AS FLOAT64) AS INT64) AS submarinos_nucleares_ataque,
  SAFE_CAST(SAFE_CAST(NULLIF(TRIM(b.dieselsubs), '') AS FLOAT64) AS INT64) AS submarinos_diesel,
  SAFE_CAST(SAFE_CAST(NULLIF(TRIM(b.bigship10k), '') AS FLOAT64) AS INT64) AS navios_acima_10mil_t,
  SAFE_CAST(SAFE_CAST(NULLIF(TRIM(b.bigships10k_grandtotal), '') AS FLOAT64) AS INT64) AS navios_acima_10mil_t_com_anfibios
FROM normalizada AS b
JOIN `${projeto}.${dataset}.dim_paises` AS d ON d.cow = b.cow AND d.nacional
WHERE b.ano IS NOT NULL;
