-- Pacote de auditoria (PMB-PACOTE-AUDITORIA-01). View autorizada individualmente no
-- dataset de origem; colunas de saída enumeradas. Países da comparação (códigos COW como gravados pelo Stata).
CREATE OR REPLACE VIEW `${projeto}.${dataset_auditoria}.aud_naval_poweratsea` AS
SELECT cowcode, year, grandtotal_ton, base_ton, grandtotal_prop, navy_strength,
       grandtotal_count, aircraftcarriers, battleships, nukeattsubs, dieselsubs,
       bigship10k, bigships10k_amph, bigships10k_grandtotal
FROM `${projeto}.${dataset}.naval_poweratsea_v2_data_1865_2025`
WHERE SAFE_CAST(cowcode AS FLOAT64) IN (140, 200, 2, 740, 710);
