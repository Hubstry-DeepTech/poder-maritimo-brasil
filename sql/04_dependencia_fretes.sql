-- requer: wdi
-- obrigatoria: sim
-- Proxy de dependência de transporte estrangeiro, por país e ano.
-- Diferença entre o peso do transporte nas importações e nas exportações de serviços.
-- Valor positivo e alto: o país compra mais transporte do que vende.
-- Limite: são fatias percentuais de cestas diferentes, não valores absolutos;
-- servem para comparar trajetórias, não para medir o déficit em dólares.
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
