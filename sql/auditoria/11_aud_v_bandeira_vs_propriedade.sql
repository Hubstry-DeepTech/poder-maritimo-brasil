-- Pacote de auditoria (PMB-PACOTE-AUDITORIA-01). View autorizada individualmente no
-- dataset de origem; colunas de saída enumeradas. Espelho da view analítica, com as colunas de saída enumeradas.
CREATE OR REPLACE VIEW `${projeto}.${dataset_auditoria}.aud_v_bandeira_vs_propriedade` AS
SELECT pais_iso3,
       pais,
       ano,
       bandeira_mil_tpb,
       propria_mil_tpb,
       propria_bandeira_nacional_mil_tpb,
       bandeira_detalhada,
       razao_bandeira_propriedade,
       pct_propria_sob_bandeira_estrangeira
FROM `${projeto}.${dataset}.v_bandeira_vs_propriedade`;
