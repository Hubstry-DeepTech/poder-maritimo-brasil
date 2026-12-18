-- Pacote de auditoria (PMB-PACOTE-AUDITORIA-01). View autorizada individualmente no
-- dataset de origem; colunas de saída enumeradas. Espelho da view analítica, com as colunas de saída enumeradas.
CREATE OR REPLACE VIEW `${projeto}.${dataset_auditoria}.aud_dim_paises` AS
SELECT iso3,
       nome,
       unctad,
       cow,
       nacional
FROM `${projeto}.${dataset}.dim_paises`;
