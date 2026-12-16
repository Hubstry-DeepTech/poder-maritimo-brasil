-- requer: wdi
-- obrigatoria: sim
-- Painel país-ano: um indicador por coluna (formato largo), para gráficos na Hex.
CREATE OR REPLACE VIEW `${projeto}.${dataset}.v_painel_paises` AS
SELECT
  pais_iso3,
  ANY_VALUE(pais) AS pais,
  ano,
  MAX(IF(nome_indicador = 'conectividade_linhas_regulares', valor, NULL)) AS conectividade_linhas_regulares,
  MAX(IF(nome_indicador = 'trafego_conteineres_teu', valor, NULL))        AS trafego_conteineres_teu,
  MAX(IF(nome_indicador = 'comercio_pct_pib', valor, NULL))               AS comercio_pct_pib,
  MAX(IF(nome_indicador = 'exportacoes_usd', valor, NULL))                AS exportacoes_usd,
  MAX(IF(nome_indicador = 'pib_usd', valor, NULL))                        AS pib_usd,
  MAX(IF(nome_indicador = 'transporte_pct_importacoes_servicos', valor, NULL)) AS transporte_pct_importacoes_servicos,
  MAX(IF(nome_indicador = 'transporte_pct_exportacoes_servicos', valor, NULL)) AS transporte_pct_exportacoes_servicos,
  MAX(IF(nome_indicador = 'gasto_militar_pct_pib', valor, NULL))          AS gasto_militar_pct_pib,
  MAX(IF(nome_indicador = 'gasto_militar_usd', valor, NULL))              AS gasto_militar_usd,
  MAX(IF(nome_indicador = 'populacao', valor, NULL))                      AS populacao,
  MAX(IF(nome_indicador = 'area_terrestre_km2', valor, NULL))             AS area_terrestre_km2
FROM `${projeto}.${dataset}.wdi`
GROUP BY pais_iso3, ano;
