-- Pacote de auditoria (PMB-PACOTE-AUDITORIA-01). View autorizada individualmente no
-- dataset de origem; colunas de saída enumeradas. Espelho da view analítica, com as colunas de saída enumeradas.
CREATE OR REPLACE VIEW `${projeto}.${dataset_auditoria}.aud_v_dependencia_fretes` AS
SELECT pais_iso3,
       pais,
       ano,
       transporte_pct_importacoes_servicos,
       transporte_pct_exportacoes_servicos,
       indice_dependencia
FROM `${projeto}.${dataset}.v_dependencia_fretes`;
