-- Consultas para colar em células SQL da Hex (conexão BigQuery do projeto gizmo).
-- Comparações entre países usam o MESMO ano para todos; o agregado mundial (WLD)
-- é referência, não observação nacional.

-- 1. Brasil x comparação: bandeira x propriedade efetiva (2014 em diante)
--    pct_propria_sob_bandeira_estrangeira = estrangeira / total; a tonelagem de bandeira
--    desconhecida fica à parte e entra só no total.
SELECT pais, ano, bandeira_mil_tpb, propria_mil_tpb, razao_bandeira_propriedade,
       propria_bandeira_nacional_mil_tpb, propria_bandeira_estrangeira_mil_tpb,
       propria_bandeira_desconhecida_mil_tpb, pct_propria_sob_bandeira_estrangeira
FROM `innate-gizmo-464917-m6.poder_maritimo.v_bandeira_vs_propriedade`
ORDER BY pais, ano;

-- 2. Frota mercante sob bandeira nacional, total, 1980 em diante
SELECT pais, ano, mil_tpb, navios, pct_mundo, nota
FROM `innate-gizmo-464917-m6.poder_maritimo.v_frota_bandeira`
WHERE total_frota
ORDER BY pais, ano;

-- 3. Indicador indireto de dependência de serviços de transporte
SELECT pais, ano, indice_dependencia
FROM `innate-gizmo-464917-m6.poder_maritimo.v_dependencia_fretes`
WHERE ano >= 2005
ORDER BY pais, ano;

-- 4. Indicadores classificados em relação a Mahan, no último ano COMUM a todos os países
WITH ano_comum AS (
  SELECT nome_indicador, MIN(ultimo) AS ano
  FROM (SELECT nome_indicador, pais_iso3, MAX(ano) AS ultimo
        FROM `innate-gizmo-464917-m6.poder_maritimo.v_elementos_mahan`
        WHERE pais_iso3 != 'WLD' GROUP BY 1, 2)
  GROUP BY 1
)
SELECT e.pais, e.elemento_mahan, e.categoria_complementar, e.natureza, e.nome_indicador, e.ano, e.valor
FROM `innate-gizmo-464917-m6.poder_maritimo.v_elementos_mahan` AS e
JOIN ano_comum AS c ON c.nome_indicador = e.nome_indicador AND c.ano = e.ano
ORDER BY e.nome_indicador, e.pais;

-- 5. O que existe para cada condição de Mahan
SELECT * FROM `innate-gizmo-464917-m6.poder_maritimo.v_mahan_cobertura` ORDER BY ordem;

-- 6. Auditoria: estado de cada fonte, view e controle na última execução
SELECT fonte, estado, SUBSTR(obs, 1, 160) AS obs
FROM `innate-gizmo-464917-m6.poder_maritimo.manifesto`
WHERE execucao = (SELECT MAX(execucao) FROM `innate-gizmo-464917-m6.poder_maritimo.manifesto`)
  AND (sha256 IS NULL);
