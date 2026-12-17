-- Pacote de auditoria (PMB-PACOTE-AUDITORIA-01). View autorizada individualmente no
-- dataset de origem; colunas de saída enumeradas. Proprietários efetivos da comparação, em todas as bandeiras.
CREATE OR REPLACE VIEW `${projeto}.${dataset_auditoria}.aud_unctad_fleetbeneficialowners` AS
SELECT year, flagofregistration, beneficialownership, dead_weight_tons_in_thousands
FROM `${projeto}.${dataset}.unctad_fleetbeneficialowners`
WHERE beneficialownership IN ('076', '826', '840', '392', '156');
