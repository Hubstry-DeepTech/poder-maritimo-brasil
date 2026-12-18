-- Pacote de auditoria (PMB-PACOTE-AUDITORIA-01). View autorizada individualmente no
-- dataset de origem; colunas de saída enumeradas. Espelho da view analítica, com as colunas de saída enumeradas.
CREATE OR REPLACE VIEW `${projeto}.${dataset_auditoria}.aud_v_painel_paises` AS
SELECT pais_iso3,
       pais,
       ano,
       conectividade_linhas_regulares,
       trafego_conteineres_teu,
       comercio_pct_pib,
       exportacoes_usd,
       pib_usd,
       transporte_pct_importacoes_servicos,
       transporte_pct_exportacoes_servicos,
       gasto_militar_pct_pib,
       gasto_militar_usd,
       populacao,
       area_terrestre_km2
FROM `${projeto}.${dataset}.v_painel_paises`;
