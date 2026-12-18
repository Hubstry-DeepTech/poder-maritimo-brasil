-- requer: wdi
-- obrigatoria: sim
-- Diferença, em pontos percentuais, entre a participação dos serviços de transporte nas
-- importações de serviços e nas exportações de serviços, por país e ano.
-- Não é medida de dependência de transporte estrangeiro: as duas participações têm
-- denominadores diferentes (cestas de importação e de exportação), incluem todos os modais
-- e não identificam bandeira nem propriedade dos navios. Valor positivo significa apenas
-- que o transporte pesa mais na cesta importada do que na exportada; não significa que o
-- país compra mais transporte do que vende, nem mede déficit em dólares.
-- A coluna indice_dependencia mantém o nome por compatibilidade.
CREATE OR REPLACE VIEW `${projeto}.${dataset}.v_dependencia_fretes` AS
SELECT
  pais_iso3,
  pais,
  ano,
  transporte_pct_importacoes_servicos,
  transporte_pct_exportacoes_servicos,
  transporte_pct_importacoes_servicos - transporte_pct_exportacoes_servicos AS indice_dependencia
FROM `${projeto}.${dataset}.v_painel_paises`
WHERE transporte_pct_importacoes_servicos IS NOT NULL
  AND transporte_pct_exportacoes_servicos IS NOT NULL;
