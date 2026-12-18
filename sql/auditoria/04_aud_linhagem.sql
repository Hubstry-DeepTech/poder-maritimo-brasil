-- Pacote de auditoria (PMB-PACOTE-AUDITORIA-01). View autorizada individualmente no
-- dataset de origem; colunas de saída enumeradas. Linhagem por TABELA APROVADA: para cada
-- tabela tratada do pacote, a execução que carregou a versão atual e os arquivos baixados
-- para ESSA tabela. Sem caminhos internos do bucket e sem texto livre.
--
-- Critério do vínculo (coluna criterio_vinculo):
-- - 'promocao': última promoção aceita (evento PROMOVIDA) da tabela;
-- - 'carga_anterior_aos_eventos_de_promocao': tabela sem nenhum evento de promoção (caso
--   do WDI, carregado em 16/12/2026 antes de o registro de promoções existir). Usa a última
--   execução com SUCESSO da fonte anterior ao primeiro evento PROMOVIDA/REJEITADA do
--   manifesto; uma carga posterior sempre gera evento de promoção.
-- Downloads do WDI dessa época não têm o campo tabela: entram pelo nome do arquivo, só para
-- os 11 indicadores aprovados (lista fechada abaixo, igual a config.yaml).
CREATE OR REPLACE VIEW `${projeto}.${dataset_auditoria}.aud_linhagem` AS
WITH promocao AS (
  SELECT tabela, ARRAY_AGG(run_id ORDER BY execucao DESC LIMIT 1)[SAFE_OFFSET(0)] AS run_id
  FROM `${projeto}.${dataset}.manifesto`
  WHERE estado = 'PROMOVIDA'
    AND tabela IN ('wdi', 'unctad_merchantfleet', 'unctad_fleetbeneficialowners',
                   'naval_poweratsea_v2_data_1865_2025')
  GROUP BY tabela
),
inicio_eventos AS (
  SELECT MIN(execucao) AS execucao
  FROM `${projeto}.${dataset}.manifesto`
  WHERE estado IN ('PROMOVIDA', 'REJEITADA')
),
legado_wdi AS (
  SELECT tabela, run_id FROM (
    SELECT 'wdi' AS tabela,
           ARRAY_AGG(m.run_id ORDER BY m.execucao DESC LIMIT 1)[SAFE_OFFSET(0)] AS run_id
    FROM `${projeto}.${dataset}.manifesto` AS m, inicio_eventos AS i
    WHERE m.fonte = 'wdi' AND m.estado = 'SUCESSO'
      AND (i.execucao IS NULL OR m.execucao < i.execucao)
  )
  WHERE run_id IS NOT NULL
),
vinculo AS (
  SELECT tabela, run_id, 'promocao' AS criterio_vinculo FROM promocao
  UNION ALL
  SELECT tabela, run_id, 'carga_anterior_aos_eventos_de_promocao'
  FROM legado_wdi
  WHERE NOT EXISTS (SELECT 1 FROM promocao WHERE tabela = 'wdi')
)
SELECT v.tabela, v.criterio_vinculo, m.fonte, m.execucao, m.run_id, m.git_commit, m.url, m.arquivo, m.bytes, m.sha256, m.licenca
FROM vinculo AS v
JOIN `${projeto}.${dataset}.manifesto` AS m
  ON m.run_id = v.run_id AND m.estado = 'BAIXADO'
 AND (m.tabela = v.tabela
      OR (v.tabela = 'wdi' AND m.fonte = 'wdi' AND m.tabela IS NULL
          AND m.arquivo IN ('IS.SHP.GCNW.XQ.json', 'IS.SHP.GOOD.TU.json', 'NE.TRD.GNFS.ZS.json', 'NE.EXP.GNFS.CD.json', 'NY.GDP.MKTP.CD.json', 'TM.VAL.TRAN.ZS.WT.json', 'TX.VAL.TRAN.ZS.WT.json', 'MS.MIL.XPND.GD.ZS.json', 'MS.MIL.XPND.CD.json', 'SP.POP.TOTL.json', 'AG.LND.TOTL.K2.json')))
