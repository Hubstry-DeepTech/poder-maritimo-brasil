-- requer:
-- obrigatoria: sim
-- Dimensão de países: une as chaves das fontes.
-- WDI usa ISO 3166-1 alfa-3; UNCTAD usa o código M49 da ONU como texto (ex.: '076');
-- Crisher & Souva usa o código do Correlates of War (COW).
-- O agregado mundial (WLD / UNCTAD '0000') é referência, não observação nacional.
CREATE OR REPLACE VIEW `${projeto}.${dataset}.dim_paises` AS
SELECT * FROM UNNEST([
  STRUCT('BRA' AS iso3, 'Brasil' AS nome, '076' AS unctad, 140 AS cow, TRUE AS nacional),
  ('GBR', 'Reino Unido', '826', 200, TRUE),
  ('USA', 'Estados Unidos', '840', 2, TRUE),
  ('JPN', 'Japão', '392', 740, TRUE),
  ('CHN', 'China', '156', 710, TRUE),
  ('WLD', 'Mundo', '0000', NULL, FALSE)
]);
