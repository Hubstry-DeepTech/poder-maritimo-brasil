-- Pacote de auditoria (PMB-PACOTE-AUDITORIA-01). View autorizada individualmente no
-- dataset de origem; colunas de saída enumeradas. Espelho da view analítica, com as colunas de saída enumeradas.
CREATE OR REPLACE VIEW `${projeto}.${dataset_auditoria}.aud_v_frota_bandeira` AS
SELECT pais_iso3,
       pais,
       nacional,
       ano,
       tipo_navio_cod,
       tipo_navio,
       total_frota,
       mil_tpb,
       mil_gt,
       navios,
       pct_mundo,
       idade_media_anos,
       nota,
       ausencia
FROM `${projeto}.${dataset}.v_frota_bandeira`;
