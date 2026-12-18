-- Pacote de auditoria (PMB-PACOTE-AUDITORIA-01). View autorizada individualmente no
-- dataset de origem; colunas de saída enumeradas. Linhas dos países da comparação e do mundo.
CREATE OR REPLACE VIEW `${projeto}.${dataset_auditoria}.aud_wdi` AS
SELECT pais_iso3, pais, indicador, nome_indicador, ano, valor
FROM `${projeto}.${dataset}.wdi`
WHERE pais_iso3 IN ('BRA', 'GBR', 'USA', 'JPN', 'CHN', 'WLD');
