-- Pacote de auditoria (PMB-PACOTE-AUDITORIA-01). View autorizada individualmente no
-- dataset de origem; colunas de saída enumeradas. Espelho da view analítica, com as colunas de saída enumeradas.
CREATE OR REPLACE VIEW `${projeto}.${dataset_auditoria}.aud_v_poder_naval` AS
SELECT pais_iso3,
       pais,
       cow,
       ano,
       tonelagem_total,
       tonelagem_base,
       participacao_tonelagem_mundial,
       navy_strength,
       navios_total,
       porta_avioes,
       encouracados,
       submarinos_nucleares_ataque,
       submarinos_diesel,
       navios_acima_10mil_t,
       navios_acima_10mil_t_com_anfibios
FROM `${projeto}.${dataset}.v_poder_naval`;
