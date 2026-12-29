-- requer: wdi
-- obrigatoria: sim
-- Painel país-ano: um indicador por coluna (formato largo), para gráficos na Hex.
-- Nome do país em português, da dim_paises; o WDI só o traz em inglês.
CREATE OR REPLACE VIEW `${projeto}.${dataset}.v_painel_paises` AS
SELECT
  w.pais_iso3,
  ANY_VALUE(COALESCE(d.nome, w.pais)) AS pais,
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
FROM `${projeto}.${dataset}.wdi` AS w
LEFT JOIN `${projeto}.${dataset}.dim_paises` AS d ON d.iso3 = w.pais_iso3
GROUP BY w.pais_iso3, ano;
