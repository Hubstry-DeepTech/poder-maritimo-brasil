-- Brasil: carga por tipo de navegação e ano (ANTAQ), com a fatia da cabotagem.
-- Peso em toneladas; o texto da ANTAQ usa vírgula decimal.
CREATE OR REPLACE VIEW `${projeto}.${dataset}.v_brasil_navegacao` AS
WITH base AS (
  SELECT
    SAFE_CAST(ano AS INT64) AS ano,
    TRIM(tipo_navegacao) AS tipo_navegacao,
    SAFE_CAST(
      IF(STRPOS(vlpesocargabruta, ',') > 0,
         REPLACE(REPLACE(vlpesocargabruta, '.', ''), ',', '.'),
         vlpesocargabruta) AS FLOAT64) AS peso_t
  FROM `${projeto}.${dataset}.antaq_carga`
),
agregado AS (
  SELECT ano, tipo_navegacao, SUM(peso_t) AS toneladas
  FROM base
  WHERE ano IS NOT NULL
  GROUP BY ano, tipo_navegacao
)
SELECT
  ano,
  tipo_navegacao,
  toneladas,
  SAFE_DIVIDE(toneladas, SUM(toneladas) OVER (PARTITION BY ano)) AS fatia_do_ano
FROM agregado;
