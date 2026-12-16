-- Indicadores agrupados pelos elementos do poder marítimo (ver docs/hipotese.md).
-- O mapeamento é uma operacionalização proposta pelo projeto, aberta à crítica:
-- cada linha diz qual indicador representa qual elemento, e por quê.
CREATE OR REPLACE VIEW `${projeto}.${dataset}.v_elementos_mahan` AS
WITH mapa AS (
  SELECT * FROM UNNEST([
    STRUCT('area_terrestre_km2' AS nome_indicador, 'Extensão do território' AS elemento,
           'Mahan, condição III: território em relação à população e ao litoral' AS justificativa),
    ('populacao', 'Número da população',
     'Mahan, condição IV: população disponível para atividades marítimas'),
    ('comercio_pct_pib', 'Produção e comércio',
     'Mahan e Richmond: o comércio marítimo como base do poder marítimo'),
    ('exportacoes_usd', 'Produção e comércio',
     'Escala da produção que precisa do mar para chegar aos mercados'),
    ('conectividade_linhas_regulares', 'Transporte marítimo',
     'Inserção do país nas rotas regulares de contêineres (índice UNCTAD)'),
    ('trafego_conteineres_teu', 'Portos e bases',
     'Movimento portuário como proxy da infraestrutura costeira'),
    ('transporte_pct_importacoes_servicos', 'Transporte marítimo',
     'Peso do frete pago ao exterior: proxy da dependência de frotas estrangeiras'),
    ('transporte_pct_exportacoes_servicos', 'Transporte marítimo',
     'Frete vendido ao exterior: proxy de marinha mercante própria competitiva'),
    ('gasto_militar_pct_pib', 'Caráter do governo',
     'Mahan, condição VI, e Richmond: escolha política de investir em defesa'),
    ('gasto_militar_usd', 'Poder naval',
     'Recurso total de defesa; a fração naval vem da base Crisher-Souva')
  ])
)
SELECT w.pais_iso3, w.pais, w.ano, m.elemento, w.nome_indicador, w.valor, m.justificativa
FROM `${projeto}.${dataset}.wdi` AS w
JOIN mapa AS m USING (nome_indicador);
