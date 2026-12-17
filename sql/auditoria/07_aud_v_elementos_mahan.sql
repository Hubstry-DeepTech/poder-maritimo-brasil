-- Pacote de auditoria (PMB-PACOTE-AUDITORIA-01). View autorizada individualmente no
-- dataset de origem; colunas de saída enumeradas. Espelho da view analítica, com as colunas de saída enumeradas.
CREATE OR REPLACE VIEW `${projeto}.${dataset_auditoria}.aud_v_elementos_mahan` AS
SELECT pais_iso3,
       pais,
       ano,
       elemento_mahan,
       categoria_complementar,
       natureza,
       nome_indicador,
       valor,
       justificativa
FROM `${projeto}.${dataset}.v_elementos_mahan`;
