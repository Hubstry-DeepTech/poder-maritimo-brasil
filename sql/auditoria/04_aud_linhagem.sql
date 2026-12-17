-- Pacote de auditoria (PMB-PACOTE-AUDITORIA-01). View autorizada individualmente no
-- dataset de origem; colunas de saída enumeradas. Linhagem por TABELA APROVADA: para
-- cada tabela tratada do pacote, a execução da última promoção aceita e os arquivos
-- baixados para ESSA tabela (tabela auxiliar e outras tabelas da mesma execução ficam
-- fora). Sem caminhos internos do bucket e sem texto livre.
CREATE OR REPLACE VIEW `${projeto}.${dataset_auditoria}.aud_linhagem` AS
WITH ultima_promocao AS (
  SELECT tabela, ARRAY_AGG(run_id ORDER BY execucao DESC LIMIT 1)[OFFSET(0)] AS run_id
  FROM `${projeto}.${dataset}.manifesto`
  WHERE estado = 'PROMOVIDA'
    AND tabela IN ('wdi', 'unctad_merchantfleet', 'unctad_fleetbeneficialowners',
                   'naval_poweratsea_v2_data_1865_2025')
  GROUP BY tabela
)
SELECT m.tabela, m.fonte, m.execucao, m.run_id, m.git_commit, m.url, m.arquivo, m.bytes, m.sha256, m.licenca
FROM `${projeto}.${dataset}.manifesto` AS m
JOIN ultima_promocao AS u USING (tabela, run_id)
WHERE m.estado = 'BAIXADO';
