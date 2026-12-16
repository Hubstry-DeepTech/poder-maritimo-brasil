-- Consultas para colar em células SQL da Hex (conexão BigQuery do projeto gizmo).

-- 1. Dependência de frete estrangeiro: Brasil contra os casos de Mahan e Richmond
SELECT pais, ano, indice_dependencia
FROM `innate-gizmo-464917-m6.poder_maritimo.v_dependencia_fretes`
WHERE ano >= 2005
ORDER BY pais, ano;

-- 2. Conectividade às linhas regulares de contêineres, por país
SELECT pais, ano, conectividade_linhas_regulares
FROM `innate-gizmo-464917-m6.poder_maritimo.v_painel_paises`
WHERE conectividade_linhas_regulares IS NOT NULL
ORDER BY pais, ano;

-- 3. Brasil: fatia da cabotagem na carga total, ano a ano
SELECT ano, tipo_navegacao, ROUND(toneladas / 1e6, 1) AS milhoes_t, ROUND(100 * fatia_do_ano, 1) AS pct
FROM `innate-gizmo-464917-m6.poder_maritimo.v_brasil_navegacao`
ORDER BY ano, toneladas DESC;

-- 4. Elementos de Mahan, último ano disponível de cada indicador
SELECT pais, elemento, nome_indicador, ano, valor
FROM `innate-gizmo-464917-m6.poder_maritimo.v_elementos_mahan`
QUALIFY ROW_NUMBER() OVER (PARTITION BY pais_iso3, nome_indicador ORDER BY ano DESC) = 1
ORDER BY elemento, nome_indicador, pais;

-- 5. Auditoria: o que entrou na última coleta, com hash
SELECT fonte, arquivo, bytes, sha256, obs
FROM `innate-gizmo-464917-m6.poder_maritimo.manifesto`
WHERE execucao = (SELECT MAX(execucao) FROM `innate-gizmo-464917-m6.poder_maritimo.manifesto`);
