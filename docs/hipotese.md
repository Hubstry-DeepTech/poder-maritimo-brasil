# Hipótese de trabalho: Mahan e Richmond diante do caso brasileiro

Documento de apoio ao Grupo de Estudos de Direito Aquaviário do AQUASEG/AQUALAB, vinculado ao Centro de Ciências Jurídicas (CCJ) da Universidade Federal de Santa Catarina (UFSC). Ele organiza a hipótese proposta pela coordenação e indica como os dados deste repositório podem testá-la. Não antecipa conclusões. As leituras das obras são o primeiro exercício do grupo, e este texto não as substitui.

## 1. Hipótese da coordenação

Há convergências e divergências entre as teorias clássicas do poder marítimo de Alfred Thayer Mahan (1840-1914) e de Herbert Richmond (1871-1946). O segundo exercício pergunta se essas teorias têm pretensão universal e se se aplicam hoje, inclusive ao Brasil. A coordenação parte de um diagnóstico: o poder marítimo brasileiro é fraco. Esse diagnóstico se apoia em dois fatos, a dependência de frotas estrangeiras na navegação de longo curso e a cabotagem pouco efetiva como modal de transporte.

## 2. Eixos de comparação propostos

| Eixo | Pergunta para a leitura | Onde os dados entram |
|---|---|---|
| Fundamentos | O poder marítimo nasce de condições naturais e sociais (Mahan) ou é instrumento de uma política de Estado (ênfase atribuída a Richmond)? | Comparação de trajetórias entre países com condições parecidas e políticas diferentes |
| Comércio e frota mercante | Que lugar cada autor dá à marinha mercante e ao comércio marítimo? | Frota por bandeira e por proprietário (UNCTAD), peso do frete nos serviços (WDI) |
| Poder naval | Esquadra de batalha e domínio do mar, ou uso combinado das forças e economia de meios? | Tonelagem de navios de guerra por país, 1865-2025 (Crisher-Souva) |
| Papel do governo | O "caráter do governo" de Mahan e o estadista de Richmond descrevem o mesmo agente? | Gasto militar, marcos legais brasileiros (seção 4) |
| Universalidade | A teoria vale fora do caso britânico que ambos tomam como modelo? | Japão (recepção de Mahan), Estados Unidos, China, Brasil |

As atribuições de ênfase a cada autor são pontos de partida para a leitura, não teses estabelecidas. O grupo deve confirmá-las ou corrigi-las nas obras indicadas pelo professor.

## 3. Operacionalização: dos conceitos aos indicadores

Mahan enumera seis condições gerais do poder marítimo. São elas a posição geográfica, a conformação física, a extensão do território, o número da população, o caráter do povo e o caráter do governo. Algumas admitem indicadores quantitativos; outras não. A view `v_elementos_mahan` registra cada correspondência proposta, com sua justificativa, para que o mapeamento possa ser criticado linha por linha.

Três limites precisam ficar explícitos:

- **Condições qualitativas.** O caráter do povo e o caráter do governo não se reduzem a números. Os dados servem de contexto; a análise continua sendo interpretativa.
- **Bandeira não é propriedade.** Muitos navios usam bandeiras de conveniência. Por isso o projeto separa a frota registrada sob bandeira nacional da frota de propriedade efetiva de empresas do país.
- **Séries curtas.** As bases da UNCTAD (Conferência das Nações Unidas sobre Comércio e Desenvolvimento) e da ANTAQ (Agência Nacional de Transportes Aquaviários) cobrem décadas recentes. O longo prazo histórico fica restrito ao poder naval.

## 4. Variáveis históricas brasileiras a testar

A pergunta sobre por que o Brasil ficou sem poder marítimo pede uma cronologia institucional. Os marcos abaixo são candidatos a análise, a confirmar na literatura:

- a trajetória das empresas estatais de navegação, como o Lloyd Brasileiro, até sua extinção;
- a Lei nº 9.432/1997, que ordenou o transporte aquaviário;
- o Adicional ao Frete para Renovação da Marinha Mercante (AFRMM) e o Fundo da Marinha Mercante (FMM);
- a Lei nº 14.301/2022 (BR do Mar), voltada à cabotagem.

A view `v_brasil_navegacao` mostra a fatia da cabotagem na carga brasileira desde 2010. Ela permite verificar se mudanças regulatórias recentes coincidem com mudanças no modal.

## 5. Como contestar este trabalho

Todo o código, a configuração e o mapeamento conceitual estão no repositório. Cada coleta gera um manifesto com o endereço e o hash SHA-256 (algoritmo de resumo criptográfico) de cada arquivo baixado. Quem discordar de uma escolha pode abrir uma *issue* no GitHub ou refazer a coleta e comparar os resultados.
