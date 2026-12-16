-- requer:
-- obrigatoria: sim
-- As seis condições de Mahan e o que o projeto tem para cada uma.
-- Condições sem indicador ficam explícitas como qualitativas (não recebem números improvisados).
CREATE OR REPLACE VIEW `${projeto}.${dataset}.v_mahan_cobertura` AS
SELECT * FROM UNNEST([
  STRUCT(1 AS ordem, 'I. Posição geográfica' AS elemento,
         CAST(NULL AS STRING) AS indicadores,
         'qualitativa' AS situacao),
  (2, 'II. Conformação física', NULL, 'qualitativa; dados de portos (ANTAQ) são indiretos e estão bloqueados'),
  (3, 'III. Extensão do território', 'area_terrestre_km2', 'aproximação grosseira'),
  (4, 'IV. Número da população', 'populacao', 'aproximação grosseira'),
  (5, 'V. Caráter do povo', NULL, 'qualitativa'),
  (6, 'VI. Caráter do governo', 'gasto_militar_pct_pib', 'contextual; análise institucional qualitativa')
]);
