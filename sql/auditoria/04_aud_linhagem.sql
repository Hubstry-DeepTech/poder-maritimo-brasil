-- Pacote de auditoria (PMB-PACOTE-AUDITORIA-01). View autorizada individualmente no
-- dataset de origem; colunas de saída enumeradas. Só as execuções que alimentaram a versão atual: para cada fonte, a execução
-- da última promoção aceita. Sem caminhos internos do bucket e sem texto livre.
CREATE OR REPLACE VIEW `${projeto}.${dataset_auditoria}.aud_linhagem` AS
WITH ultima_promocao AS (
  SELECT fonte, ARRAY_AGG(run_id ORDER BY execucao DESC LIMIT 1)[OFFSET(0)] AS run_id
  FROM `${projeto}.${dataset}.manifesto`
  WHERE estado = 'PROMOVIDA'
  GROUP BY fonte
)
SELECT m.fonte, m.execucao, m.run_id, m.git_commit, m.url, m.arquivo, m.bytes, m.sha256, m.licenca
FROM `${projeto}.${dataset}.manifesto` AS m
JOIN ultima_promocao AS u USING (fonte, run_id)
WHERE m.estado = 'BAIXADO';
