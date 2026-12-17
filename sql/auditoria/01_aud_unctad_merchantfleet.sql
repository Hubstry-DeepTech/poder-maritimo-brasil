-- Pacote de auditoria (PMB-PACOTE-AUDITORIA-01). View autorizada individualmente no
-- dataset de origem; colunas de saída enumeradas. Economias da comparação e total mundial (0000).
CREATE OR REPLACE VIEW `${projeto}.${dataset_auditoria}.aud_unctad_merchantfleet` AS
SELECT year, economy, shiptype, shiptype_label, thousands_of_dead_weight_tons,
       thousands_of_gross_tonnage, number_of_ships, percentage_of_total_world,
       average_age_of_vessels_years, thousands_of_dead_weight_tons_footnote,
       thousands_of_dead_weight_tons_missing_value
FROM `${projeto}.${dataset}.unctad_merchantfleet`
WHERE economy IN ('076', '826', '840', '392', '156', '0000');
