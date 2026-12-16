-- requer: antaq
-- obrigatoria: sim
-- Brasil: carga por tipo de navegação aquaviária e ano (ANTAQ), em duas medidas:
--   movimentacao: soma de todos os registros (critério de movimentação portuária,
--                 em que a cabotagem aparece nas duas pontas);
--   transporte:   estimativa de carga transportada, contando só o embarque nos tipos
--                 com as duas pontas no Brasil (todos exceto longo curso).
-- Categorias normalizadas (caixa e acentos). Peso em toneladas; vírgula decimal da ANTAQ.
-- Regras a validar com a primeira coleta da ANTAQ e com a documentação da fonte.
CREATE OR REPLACE VIEW `${projeto}.${dataset}.v_brasil_navegacao` AS
WITH base AS (
  SELECT
    SAFE_CAST(ano AS INT64) AS ano,
    UPPER(TRIM(REGEXP_REPLACE(NORMALIZE(tipo_navegacao, NFD), r'\pM', ''))) AS tipo_navegacao,
    UPPER(TRIM(REGEXP_REPLACE(NORMALIZE(sentido, NFD), r'\pM', ''))) AS sentido,
    SAFE_CAST(
      CASE
        WHEN STRPOS(vlpesocargabruta, ',') > 0 THEN REPLACE(REPLACE(vlpesocargabruta, '.', ''), ',', '.')
        WHEN REGEXP_CONTAINS(vlpesocargabruta, r'^[0-9]{1,3}(\.[0-9]{3})+$') THEN REPLACE(vlpesocargabruta, '.', '')
        ELSE vlpesocargabruta
      END AS FLOAT64) AS peso_t
  FROM `${projeto}.${dataset}.antaq_carga`
),
medidas AS (
  SELECT ano, tipo_navegacao, 'movimentacao' AS medida, peso_t FROM base
  UNION ALL
  SELECT ano, tipo_navegacao, 'transporte' AS medida, peso_t FROM base
  WHERE tipo_navegacao LIKE 'LONGO CURSO%' OR sentido LIKE 'EMBARC%'
),
agregado AS (
  SELECT ano, medida, tipo_navegacao, SUM(peso_t) AS toneladas, COUNTIF(peso_t IS NULL) AS pesos_invalidos
  FROM medidas
  WHERE ano IS NOT NULL
  GROUP BY 1, 2, 3
)
SELECT
  ano, medida, tipo_navegacao, toneladas, pesos_invalidos,
  SAFE_DIVIDE(toneladas, SUM(toneladas) OVER (PARTITION BY ano, medida)) AS participacao
FROM agregado;
