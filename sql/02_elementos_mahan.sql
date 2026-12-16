-- requer: wdi
-- obrigatoria: sim
-- Indicadores do WDI classificados em relação às seis condições de Mahan.
-- `elemento_mahan` só é preenchido quando o indicador é uma aproximação (declarada)
-- de uma das seis condições. Os demais são contextuais ou complementares.
-- Nenhuma condição recebe indicador improvisado: as sem indicador estão em v_mahan_cobertura.
CREATE OR REPLACE VIEW `${projeto}.${dataset}.v_elementos_mahan` AS
WITH mapa AS (
  SELECT * FROM UNNEST([
    STRUCT('area_terrestre_km2' AS nome_indicador,
           'III. Extensão do território' AS elemento_mahan,
           CAST(NULL AS STRING) AS categoria_complementar,
           'aproximação grosseira' AS natureza,
           'Mahan valoriza a extensão do litoral e dos portos, não a área total; uso só como contexto da condição III' AS justificativa),
    ('populacao', 'IV. Número da população', NULL, 'aproximação grosseira',
     'Mahan se refere à população voltada às atividades marítimas, não à população total'),
    ('gasto_militar_pct_pib', 'VI. Caráter do governo', NULL, 'contextual',
     'Escolha orçamentária agregada de defesa; não identifica a parcela naval nem uma política marítima'),
    ('gasto_militar_usd', NULL, 'Recursos de defesa', 'contextual',
     'Despesa militar total em dólares correntes; sem parcela naval; não comparável entre décadas sem correção'),
    ('comercio_pct_pib', NULL, 'Inserção econômica internacional', 'contextual',
     'Comércio total sobre o PIB; não isola o comércio marítimo'),
    ('exportacoes_usd', NULL, 'Inserção econômica internacional', 'contextual',
     'Exportações totais de bens e serviços; não isola o modal marítimo'),
    ('pib_usd', NULL, 'Escala econômica', 'contextual',
     'Denominador e escala de comparação; dólares correntes'),
    ('conectividade_linhas_regulares', NULL, 'Transporte marítimo', 'indireto',
     'Inserção nas rotas regulares de contêineres (índice da UNCTAD); série até 2021'),
    ('trafego_conteineres_teu', NULL, 'Portos', 'indireto',
     'Movimento portuário de contêineres; não mede a conformação física da costa'),
    ('transporte_pct_importacoes_servicos', NULL, 'Dependência de serviços de transporte', 'indireto',
     'Inclui todos os modais e não identifica bandeira nem propriedade dos navios'),
    ('transporte_pct_exportacoes_servicos', NULL, 'Dependência de serviços de transporte', 'indireto',
     'Inclui todos os modais; sensível à composição da cesta de serviços exportados')
  ])
)
SELECT w.pais_iso3, w.pais, w.ano, m.elemento_mahan, m.categoria_complementar, m.natureza,
       w.nome_indicador, w.valor, m.justificativa
FROM `${projeto}.${dataset}.wdi` AS w
JOIN mapa AS m USING (nome_indicador);
