-- Pacote de auditoria (PMB-PACOTE-AUDITORIA-01). View autorizada individualmente no
-- dataset de origem; colunas de saída enumeradas. Linhagem por TABELA APROVADA: para cada
-- tabela tratada do pacote, a execução que carregou a versão atual e os arquivos baixados
-- para ESSA tabela. Sem caminhos internos do bucket e sem texto livre.
--
-- Critério do vínculo (coluna criterio_vinculo):
-- - 'promocao': última promoção aceita (evento PROMOVIDA) da tabela;
-- - 'vinculo_historico_comprovado': só o WDI, enquanto não houver promoção registrada para
--   ele. A carga atual veio da execução 49838291190-1 (16/12/2026), anterior ao registro de
--   promoções; o vínculo foi comprovado na auditoria PMB-AUDITORIA-PRIVADA-01 (11 SHA-256
--   iguais ao manifesto e 3.328 registros conferidos). O ID é fixo, não deduzido por data.
-- Downloads do WDI dessa execução não têm o campo tabela: entram pelo nome do arquivo, só
-- para os 11 indicadores aprovados (lista fechada abaixo, igual a config.yaml).
CREATE OR REPLACE VIEW `${projeto}.${dataset_auditoria}.aud_linhagem` AS
WITH promocao AS (
  SELECT tabela, ARRAY_AGG(run_id ORDER BY execucao DESC LIMIT 1)[SAFE_OFFSET(0)] AS run_id
  FROM `${projeto}.${dataset}.manifesto`
  WHERE estado = 'PROMOVIDA'
    AND tabela IN ('wdi', 'unctad_merchantfleet', 'unctad_fleetbeneficialowners',
                   'naval_poweratsea_v2_data_1865_2025')
  GROUP BY tabela
),
vinculo AS (
  SELECT tabela, run_id, 'promocao' AS criterio_vinculo FROM promocao
  UNION ALL
  SELECT 'wdi', '49838291190-1', 'vinculo_historico_comprovado'
  FROM (SELECT 1)
  WHERE NOT EXISTS (SELECT 1 FROM promocao WHERE tabela = 'wdi')
)
SELECT v.tabela, v.criterio_vinculo, m.fonte, m.execucao, m.run_id, m.git_commit, m.url, m.arquivo, m.bytes, m.sha256, m.licenca
FROM vinculo AS v
JOIN `${projeto}.${dataset}.manifesto` AS m
  ON m.run_id = v.run_id AND m.estado = 'BAIXADO'
 AND (m.tabela = v.tabela
      OR (v.tabela = 'wdi' AND m.fonte = 'wdi' AND m.tabela IS NULL
          AND m.arquivo IN ('IS.SHP.GCNW.XQ.json', 'IS.SHP.GOOD.TU.json', 'NE.TRD.GNFS.ZS.json', 'NE.EXP.GNFS.CD.json', 'NY.GDP.MKTP.CD.json', 'TM.VAL.TRAN.ZS.WT.json', 'TX.VAL.TRAN.ZS.WT.json', 'MS.MIL.XPND.GD.ZS.json', 'MS.MIL.XPND.CD.json', 'SP.POP.TOTL.json', 'AG.LND.TOTL.K2.json')))
