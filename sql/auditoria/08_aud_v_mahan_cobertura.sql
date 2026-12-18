-- Pacote de auditoria (PMB-PACOTE-AUDITORIA-01). View autorizada individualmente no
-- dataset de origem; colunas de saída enumeradas. Espelho da view analítica, com as colunas de saída enumeradas.
CREATE OR REPLACE VIEW `${projeto}.${dataset_auditoria}.aud_v_mahan_cobertura` AS
SELECT ordem,
       elemento,
       indicadores,
       situacao
FROM `${projeto}.${dataset}.v_mahan_cobertura`;
