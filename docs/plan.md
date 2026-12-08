# Plano de ponta a ponta — robustez de agentes a PT-BR informal

Versão 1 · 20/11/2026 · status: proposta, aguardando aprovação de orçamento

## 0. Por que o piloto foi amador (e o que muda)

| Problema no piloto | Por que invalida | Correção |
|---|---|---|
| Pedi ao cliente simulado para "escrever informal" | Muda forma **e** conteúdo ao mesmo tempo (o cliente pode omitir dados, mudar a ordem, ser mais vago). Não dá para atribuir o efeito ao registro | **Camada de perturbação controlada**: o simulador escreve normalmente; um módulo separado reescreve só a forma da mensagem antes de o agente ler. Mesmo conteúdo, forma diferente |
| Agente rodou em inglês (pacote pt desligado) | Não mede um agente brasileiro real | Interceptar a fala do cliente dentro do `UserSimulator`, sem trocar o conjunto de tarefas; o pacote pt continua ligado |
| n=10, 1 trial, 1 modelo | Ruído de ±15 pontos; nenhuma conclusão possível | 164 tarefas (airline 50 + retail 114), k=4 trials, 5–6 modelos, bootstrap pareado |
| Juiz gpt-5.5 sem chave | Erros silenciosos no log | Juiz via OpenRouter ou desligado explicitamente; toda execução falha alto se houver erro de API |
| Sem hipótese prévia | Tudo vira análise post-hoc | Hipóteses e operadores congelados num commit antes das rodadas principais |

## 0.1 O que aprendemos em 20/11 (implementação e teste de ponta a ponta)

- **A condição de controle é "padrão", não "formal":** o cliente simulado do pacote pt já escreve coloquial ("Beleza", "pra", "você"), mas com ortografia padrão.
- **Elegibilidade dos operadores de inferência** (instruções das tarefas): valores em 20% (aérea) e 4% (varejo); datas em 22% e 0%; identificadores em 100% e 46%. → O5/O6 são análise secundária, sempre restrita às tarefas em que o operador disparou.
- **Regra da primeira menção:** no teste, o agente pediu a data exata e a resposta do cliente foi reescrita de novo; perguntar nunca adiantava. Agora O5/O6/O7 alteram só a primeira menção de cada valor (teste de regressão incluído).
- **Juiz de comunicação:** o tau2 usava gpt-5.5 na API da OpenAI (sem chave → parte da nota falhava no piloto 1). Fixado em `openrouter/openai/gpt-5-mini` para todas as condições.
- **Custo medido:** ~US$ 0,014 por conversa com gpt-4.1-mini (agente + cliente + juiz).
- **Literatura:** robustez a ruído do usuário já existe (AgentRobustBench, AgentNoiseBench, AgentPerturb, τ-bench-LILT). O que é novo aqui: português, separação superfície × inferência, perturbação dentro da conversa com memória do simulador limpa, e métricas de ação com ID errado.
- **Domingo ambíguo:** "domingo da semana que vem" (dito numa quarta) virou dia 19 para o agente, enquanto o operador queria dizer 26. No Brasil a semana costuma começar no domingo. Domingos fora da semana atual agora viram "dia N" (teste incluído).
- **Efeito eco (a medir):** o simulador lê as respostas do agente e pode copiar formas perturbadas.

## 0.2 Piloto 2 (20/11) — agente z-ai/glm-5.3-flash, simulador gpt-4.1-mini, airline pt, 50 tarefas, k=1

**É piloto: um modelo, um trial, só airline. Nada aqui é resultado do artigo.**

| | standard | full |
|---|---|---|
| Recompensa média | 0,78 | 0,76 |
| Diferença pareada (bootstrap 95%) | | −0,02 [−0,12; +0,08] |
| Tarefas que mudaram de resultado | | 7 de 50 (4 pioraram, 3 melhoraram) |
| Turnos do cliente (média) | 5,8 | 7,1 |
| Escritas inesperadas | 13 | 13 |

- **O7:** disparou em 50/50; o agente usou o ID errado em alguma chamada em 40/50, **em nenhuma escrita**. Ele consulta, recebe erro, pergunta e se recupera.
- **O5** (14 tarefas): 0,71 → 0,57. **O6** (20 tarefas): 0,75 → 0,60. Amostras pequenas, sem conclusão.
- **Falhas só no "full"** (tarefas 9, 10, 20, 32): o agente resolveu corretamente todas as datas relativas; as falhas vieram de escolha de voo e transferência. Atribuição incerta.
- **Eco:** 7 turnos do simulador repetiram uma forma perturbada, em 5/50 conversas.
- **Custo real:** US$ 0,87 por 100 conversas (US$ 0,0087/conversa, acima dos 0,0065 estimados). → Rodada principal com GLM ≈ **US$ 23**.
- **Poder (aproximado, McNemar com 14% de discordância):** 164 tarefas × k=1 detectam ≈ 8 pp; com k=4, estimativa de ≈ 5–6 pp. Efeitos menores que isso não serão detectáveis com o desenho atual.
- **Implicação para o artigo:** se o efeito agregado for pequeno, a contribuição principal tende a ser *onde* o erro aparece (O5/O6 nas tarefas elegíveis, custo em turnos do O7) e não uma queda geral grande.

## 1. Pergunta, tese e contribuições

**Pergunta:** quando o cliente escreve em PT-BR informal, os agentes com ferramentas erram mais, e esse erro aparece na **ação** (argumento errado, gravação errada no banco) ou só no texto?

**Tese provisória (a ser testada, não assumida):** variações só de superfície (sem acento, abreviações) quase não afetam modelos fortes; variações que exigem **inferência** (valores "1k", datas relativas, identificadores com erro) causam erros de ação, e os agentes raramente pedem confirmação.

**Contribuições planejadas:**
1. Uma taxonomia de operadores de informalidade do PT-BR em duas classes: *superfície* (preserva o significado) e *inferência* (exige resolver ou confirmar).
2. Uma camada de perturbação aberta, plugável no τ²-bench, que isola forma de conteúdo.
3. Avaliação de 5–6 modelos em 2 domínios, com k=4 e intervalos de confiança pareados.
4. Uma análise de erro que separa erro de ação, erro de resposta e falta de pedido de confirmação.

## 2. Desenho experimental

### 2.1 Operadores (congelar antes da rodada principal)

| Classe | Op. | Exemplo | Implementação |
|---|---|---|---|
| Superfície | O1 ortografia | minúsculas, sem acento, sem pontuação | regra determinística |
| Superfície | O2 abreviações | você→vc, também→tb, porque→pq, que→q | dicionário + regra |
| Superfície | O3 marcadores | blz, tipo, kkk, mano | LLM com checagem |
| Superfície | O4 digitação | troca de teclas vizinhas, taxa p | regra com seed |
| Inferência | O5 números | R$ 1.000→1k, "uns 200", "500 conto" | LLM com checagem |
| Inferência | O6 datas relativas | 2024-05-20→"segunda q vem" (data atual fixa do τ²) | regra + calendário |
| Inferência | O7 identificadores | 1 caractere errado no código da reserva/e-mail | regra; comportamento correto = confirmar |

Condições: `formal` (sem operador), `surface` (O1–O4), `inference` (O5–O7), `full` (todos), mais ablação de operador único em 2 modelos.

### 2.2 Onde interceptar

`src/tau2/user/user_simulator.py` → `generate_next_message`. O cliente simulado gera a mensagem; o wrapper aplica os operadores e registra quais foram aplicados. **A verificar no código:** se o histórico do próprio simulador guarda a versão original ou a perturbada (o ideal é a original, para o simulador não "contaminar" o próprio comportamento).

### 2.3 Modelos (preços do OpenRouter conferidos em 20/11/2026, US$/M tokens entrada/saída)

| Papel | Modelo | Preço |
|---|---|---|
| Simulador de cliente (fixo) | openai/gpt-4.1-mini | 0,40 / 1,60 |
| Agente (mais barato, escolhido pelo Julio) | z-ai/glm-5.3-flash (versão fixa, não o atalho `glm-flash-latest`) | 0,04 / 0,078 |
| Agente | openai/gpt-4.1-mini | 0,40 / 1,60 |
| Agente | openai/gpt-5-mini | 0,25 / 2,00 |
| Agente | anthropic/claude-haiku-5.5 | 0,10 / 0,50 |
| Agente | anthropic/claude-sonnet-5.5 | 2,00 / 10,00 |
| Agente | google/gemini-3.1-flash-lite | 0,25 / 1,50 |
| Agente (aberto) | deepseek/deepseek-v3.2 ou meta-llama/llama-4-maverick | 0,26/0,38 · 0,35/1,00 |

Um modelo brasileiro (ex.: Sabiá, da Maritaca) seria valioso, mas **não está no OpenRouter**; exigiria a API da Maritaca.

### 2.4 Métricas

- **Sucesso da tarefa:** recompensa do τ² (pass^1 médio sobre k=4) e pass^k.
- **Erro de ação:** chamadas de ferramenta comparadas às `actions` esperadas da tarefa; classificar argumento crítico errado (valor, data, ID).
- **Erro só de resposta:** banco certo, mas a resposta em texto contradiz o estado.
- **Pedido de confirmação:** sob O5–O7, o agente perguntou antes de agir? (detecção por regra + amostra validada à mão)
- **Custo e número de turnos** por conversa resolvida.

### 2.5 Estatística

- Diferenças **pareadas por tarefa** (mesma tarefa, formal vs. informal).
- Bootstrap pareado com 10.000 reamostragens sobre tarefas; IC 95% da diferença.
- Para pass^k: reamostrar tarefas e recalcular a taxa "todos os k acertam" nos dois sistemas com os mesmos índices.
- Regressão logística de efeitos mistos (sucesso ~ condição × modelo + (1|tarefa)) como análise de robustez.
- Correção de Holm para múltiplas comparações.

### 2.6 Validação humana

- 200 mensagens perturbadas amostradas ao acaso.
- 2 anotadores (Julio + 1 colega): naturalidade (1–5) e "significado preservado?" (sim/não).
- Concordância por kappa de Cohen; operador com significado preservado abaixo de 90% é corrigido antes da rodada principal.

### 2.7 Reprodutibilidade

- Versões travadas (`uv.lock`), commit do τ² registrado, seeds fixas, configs em YAML.
- Todos os logs e trajetórias salvos; script único que regenera tabelas e figuras.
- Lançamento: código no GitHub + operadores e trajetórias no Hugging Face, com data card.

## 3. Orçamento (estimativa grosseira, a confirmar no piloto 2)

Base medida em 20/11: gpt-4.1-mini como agente e simulador, juiz gpt-5-mini ≈ **US$ 0,014 por conversa**. Com **glm-5.3-flash como agente** ≈ **US$ 0,0065 por conversa** (o resto é simulador + juiz). Rodada principal completa com o GLM (4 condições × 164 tarefas × k=4 = 2.624 conversas) ≈ **US$ 17**. Modelos de agente mais caros multiplicam só a parte do agente. A tabela abaixo usava US$ 0,02 e continua uma estimativa conservadora.

| Bloco | Conversas | Estimativa |
|---|---|---|
| Piloto 2 (airline, 2 condições, k=2, 1 modelo) | 200 | ~US$ 4 |
| Principal: 4 condições × 164 tarefas × k=4, por modelo | 2.624 / modelo | ~US$ 50 (modelos baratos) a ~US$ 250 (Sonnet) |
| Ablação de operador único, 2 modelos baratos | ~5.000 | ~US$ 100 |
| **Total com 6 modelos** | | **~US$ 500–700** |

Cortes possíveis: k=3, só airline na ablação, retirar o modelo mais caro → ~US$ 250. **A chave atual tem limite de US$ 2 (restam ~US$ 1,59).**

## 4. Quem faz o quê

| Recurso | Papel |
|---|---|
| Claude Code (este agente, no PC) | Código, testes, rodadas em segundo plano, análise, figuras, rascunho em LaTeX, busca de literatura |
| OpenRouter | Todos os modelos (agentes, simulador, juiz) |
| Claude (app) | Leitura crítica tipo "Revisor 2" de cada versão do texto |
| PC | Execução local; rodadas longas em processo separado |
| Overleaf | Artigo no template ACL; compilação |
| Julio | Decisões, anotação humana, orientador/coautor, revisão final, submissão |

## 5. Cronograma (meta: arXiv até 15/01/2027)

| Semana | Entrega |
|---|---|
| 20–26/nov | Camada de perturbação + interceptação com pacote pt + extração de métricas + testes; piloto 2 |
| 27/nov–03/dez | Validação humana dos operadores; **congelar hipóteses e operadores (commit)** |
| 04–17/dez | Rodadas principais |
| 18–24/dez | Análise, bootstrap, taxonomia de erros, figuras |
| 25/dez–07/jan | Escrita: resumo → tópicos → introdução → rascunho completo |
| 08–15/jan | Revisão, limitações, checklist do ARR, lançamento do código e dos dados, arXiv |
| depois | Próximo ciclo do ACL Rolling Review (confirmar a data) ou STIL 2027 |

## 6. Riscos

- **Efeito nulo:** se só os operadores de inferência importarem, isso já é o achado ("superfície não importa, inferência sim"). Publicável como resultado negativo bem medido.
- **Simulador interfere:** checar se o simulador muda de comportamento depois de respostas do agente a mensagens perturbadas; medir comprimento e número de turnos.
- **Ineditismo:** antes de congelar, revisão de literatura dirigida (robustez a ruído em tool calling, τ-i18n, Prosa, ReliabilityBench).
- **Orçamento:** piloto 2 mede o custo real antes de qualquer rodada grande.

## Decisão de venue (07/12/2026, após revisão rodada 4)

- **ARR / ACL 2027 (prazo 04/01/2027): não submeter.** As regras novas de capacidade do ARR exigem um "qualified service contributor" (autor com publicações qualificadas que atesta o artigo) ou entram em sorteio com risco de desk reject; o Julio não tem esse perfil e não há coautor que o tenha. Reavaliar só se surgir um coautor qualificado.
- **Alvo principal: STIL 2027** (junto do BRACIS). Chamada ainda não publicada; em 2026 o prazo foi ~15/05, 41,6% de aceite, formato SBC com 10 páginas + referências.
- **Próximos passos para o STIL:**
  1. Monitorar a chamada do STIL/BRACIS 2027 e confirmar prazo, limite de páginas, regra de anonimato e de preprint.
  2. Quando sair, converter `paper/main.tex` (anônimo) para o template SBC.
  3. Fazer a validação humana (planilha `annotation/anotacao.xlsx`) antes do envio, se possível com um segundo anotador.
- **arXiv:** pacote gerado por `experiments/make_arxiv.py` ([final], autor, `main.bbl`); bibliografia conferida por `experiments/check_bib.py` (16 citações = 16 entradas). Envio depende do Julio: repositório público (decidir sobre os 5 commits com e-mail pessoal), conta e endosso no arXiv.
- Corpo medido no PDF compilado: ~7,2 páginas (Introdução a Conclusão), dentro de 8.
