# Hipótese de trabalho e operacionalização

Este documento expõe a hipótese que orienta o repositório, os eixos de comparação e a forma como os conceitos teóricos foram traduzidos em indicadores. As referências teóricas são os estudos clássicos sobre poder marítimo de Alfred Thayer Mahan (1840-1914) e de Herbert Richmond (1871-1946). O documento não antecipa conclusões: organiza o que os dados podem testar e o que fica fora do seu alcance.

## 1. Hipótese

A hipótese de trabalho é que o Brasil apresenta fragilidades relativas em determinadas dimensões do poder marítimo. Elas serão examinadas por indicadores absolutos e relativos, consideradas as diferenças econômicas, geográficas e institucionais entre os países. Duas manifestações potenciais dessa fragilidade são examinadas: a dependência de frotas estrangeiras na navegação de longo curso e o peso limitado da cabotagem no transporte aquaviário de cargas. A hipótese é tratada como proposição a testar, não como premissa.

## 2. Eixos de comparação

| Eixo | Pergunta orientadora | Onde os dados entram |
|---|---|---|
| Fundamentos | Como as condições geográficas, econômicas e sociais interagem com as escolhas políticas e estratégicas na formação do poder marítimo? | Comparação de trajetórias nacionais, consideradas suas diferenças estruturais e institucionais |
| Comércio e frota mercante | Qual o lugar da marinha mercante e do comércio marítimo em cada caso? | Frota por bandeira e por proprietário, da Conferência das Nações Unidas sobre Comércio e Desenvolvimento (UNCTAD); transporte nos serviços (Banco Mundial) |
| Poder naval | Como evoluiu a dimensão material das frotas militares de cada país, observada parcialmente por sua tonelagem? | Tonelagem das frotas militares (Crisher & Souva) |
| Papel do Estado | Que instituições e políticas acompanham a ascensão ou o declínio marítimo? | Gasto militar agregado, como variável contextual; legislação, instituições e políticas públicas do setor marítimo (seção 4) |
| Alcance das teorias | As categorias clássicas descrevem casos fora do modelo britânico? | Estados Unidos, Japão, China e Brasil |

As perguntas acima orientam a seleção dos indicadores e não pressupõem a confirmação prévia de nenhuma hipótese.

## 3. Operacionalização

Mahan enumera seis condições gerais do poder marítimo: a posição geográfica, a conformação física, a extensão do território, o número da população, o caráter do povo e o caráter do governo. Algumas admitem indicadores quantitativos; outras não. A view `v_elementos_mahan` registra cada correspondência proposta, com sua justificativa, para que o mapeamento possa ser criticado linha por linha. O mapeamento atual cobre parte dessas condições e inclui categorias analíticas complementares, identificadas como tais.

A operacionalização inicial segue as condições de Mahan. As categorias de Richmond serão incorporadas numa etapa posterior, depois de fundamentadas na leitura de suas obras, sem indicadores improvisados.

Limites que precisam ficar explícitos:

- **Condições qualitativas.** O caráter do povo e o caráter do governo não se reduzem a números. Os dados servem de contexto; a análise continua interpretativa.
- **Território e população.** Para Mahan, importam a extensão do litoral e a população voltada às atividades marítimas, não a área ou a população totais. Os indicadores totais são aproximações grosseiras.
- **Bandeira não é propriedade.** Muitos navios usam bandeiras de conveniência. Por isso o projeto separa a frota registrada sob bandeira nacional da frota de propriedade efetiva de empresas do país.
- **Indicadores indiretos.** O peso do transporte nos serviços importados não demonstra, sozinho, dependência de embarcações estrangeiras. Ele não isola o transporte marítimo, e bandeira, propriedade, controle empresarial e residência do prestador são coisas distintas. Exportações e comércio sobre o produto interno bruto (PIB) são indicadores macroeconômicos contextuais, não medidas de comércio marítimo.
- **Tonelagem é indicador parcial.** Ela não mede prontidão, tecnologia, logística, pessoal nem eficácia estratégica.
- **Valores monetários.** Séries em dólares correntes não são comparáveis ao longo de décadas sem correção. A análise privilegia indicadores relativos.
- **Extensão temporal.** As bases da UNCTAD e da Agência Nacional de Transportes Aquaviários (ANTAQ) cobrem décadas recentes. Entre as bases especificamente marítimas, a série de poder naval tem a maior extensão temporal prevista.

## 4. Variáveis institucionais brasileiras

A trajetória marítima brasileira pede uma cronologia institucional. Os marcos abaixo são candidatos a análise, a confirmar na literatura:

- a trajetória das empresas estatais de navegação, como o Lloyd Brasileiro, até sua extinção;
- a Lei nº 9.432/1997, que ordenou o transporte aquaviário;
- o Adicional ao Frete para Renovação da Marinha Mercante (AFRMM) e o Fundo da Marinha Mercante (FMM);
- a Lei nº 14.301/2022 (BR do Mar), voltada à cabotagem.

A view `v_brasil_navegacao` foi concebida para examinar a participação da cabotagem na movimentação aquaviária registrada pela ANTAQ desde 2010. Ela permite verificar se mudanças regulatórias recentes coincidem com mudanças na participação relativa entre os tipos de navegação aquaviária. A participação da cabotagem na matriz nacional de transportes, frente aos modais rodoviário e ferroviário, exige dados complementares desses modais.

## 5. Referências

- MAHAN, Alfred Thayer. *The Influence of Sea Power upon History, 1660-1783*. Boston: Little, Brown and Company, 1890.
- RICHMOND, Herbert. *Statesmen and Sea Power*. Oxford: Clarendon Press, 1946. Reimpressão com correções, 1947. Os metadados do exemplar digitalizado na Digital Library of India (archive.org, in.ernet.dli.2015.84290) indicam 1927, mas prevalece a folha de rosto do exemplar consultado.
- CRISHER, Brian Benjamin; SOUVA, Mark. Power at Sea 2.0: Naval Power Data 1865-2025. *International Interactions*, v. 52, n. 4, p. 707-724, 2026. Dados disponíveis em: <https://doi.org/10.7910/DVN/CW50N0>. A versão coletada fica registrada no manifesto de cada execução.
- CRISHER, Brian Benjamin; SOUVA, Mark. Power at Sea: A Naval Power Dataset, 1865-2011. *International Interactions*, v. 40, n. 4, p. 602-629, 2014.

## 6. Como contestar este trabalho

O código, a configuração e o mapeamento conceitual estão no repositório. Cada coleta gera um manifesto com o endereço e o hash SHA-256 (Secure Hash Algorithm de 256 bits) de cada arquivo baixado. Os manifestos documentam a obtenção e a integridade dos arquivos, mas não substituem os controles de qualidade, cobertura e validação das transformações analíticas. Quem discordar de uma escolha pode abrir uma *issue* no GitHub ou refazer a coleta e comparar os resultados.
