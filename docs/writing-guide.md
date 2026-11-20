# Guia de escrita acadêmica (NLP/ML, formato ACL)

Destilado das fontes no fim. Regras práticas; exemplos em inglês porque o artigo é em inglês.

## 1. Narrativa antes de prosa

- O artigo é **1 a 3 afirmações concretas** com um tema comum. Todo o resto existe para sustentá-las; o que não sustenta vai para o apêndice ou sai.
- Antes de escrever, preencha: contexto → problema → por que importa → o que mostramos → por que acreditar → qual o aprendizado.
- **A força da afirmação acompanha a evidência.** Prova de existência, resultado sistemático, resultado restrito: diga qual é. Não exagere.
- Ineditismo = o leitor muda de opinião sobre algo que importa. Resultado negativo bem medido conta.
- Diga explicitamente o que **é** e o que **não é** novo, citando os trabalhos mais próximos.

## 2. Evidência

- Tente quebrar a própria história: "se isso for um bug, onde estaria?". Reimplemente o resultado principal por outro caminho.
- Registre **antes** quais hipóteses e análises são pré-especificadas; marque o resto como exploratório.
- Relate ruído: n, número de execuções, IC. Em agentes, uma única execução por tarefa pode variar 2–6 pontos (arXiv 2602.07150): use várias execuções e pass^k.
- Compare diferenças **pareadas** (mesmas tarefas); IC da diferença é melhor que olhar se os ICs se sobrepõem.
- Prefira um experimento difícil de contestar a vários medianos. Ablação: tire uma mudança de cada vez.
- Mostre exemplos aleatórios junto com os bons; nada de escolher a dedo.
- Baselines afinadas com o mesmo cuidado do seu método.

## 3. Resumo (abstract), frase por frase

1. Fato incontroverso que situa a área. *"LLM agents increasingly execute actions for customers over messaging channels."*
2. A lacuna. *"Yet their robustness to informal, non-English user language remains unmeasured."*
3. A contribuição central. *"We introduce …, a controlled perturbation layer that …"*
4. (Opcional) Como a evidência é produzida.
5. 1–2 frases com o resultado principal, **com número**.
6. Por que importa e qual o grau de evidência (*"provides evidence that…"*, *"a first step toward…"*).

Uma ideia por frase. Sem jargão desnecessário.

## 4. Introdução (resumo estendido)

- P1 Contexto e por que importa (cite generosamente).
- P2 O que existe e por que não basta.
- P3 Contribuição principal; P3.5 a evidência mais forte.
- P4 Impacto: quem deve agir e por quê.
- Termine com a **lista de contribuições** em tópicos, cada uma apontando para a seção ou figura.
- Defina termos não óbvios (pass^k, registro, operador de perturbação); não defina "LLM".

## 5. Corpo

- Ordem típica: Background → Método → Configuração experimental → Resultados → Análise → Trabalhos relacionados → Limitações.
- A maior parte das palavras é **detalhe experimental preciso**: o que foi feito, por quê, e as escolhas que mudam a interpretação.
- Uma subseção por experimento; cada uma abre dizendo qual afirmação ela sustenta.

## 6. Figuras e tabelas

- Pergunte antes: qual é a **uma** mensagem desta figura?
- Destaque a linha principal (escura, grossa); o resto claro.
- Eixos com título, fonte legível, sem depender de vermelho/verde.
- A legenda explica como ler e o que concluir; figura + legenda devem bastar sozinhas.
- Figura 1 = o resultado principal num olhar.

## 7. Trabalhos relacionados, limitações, ética

- Relacionados: para cada trabalho próximo, **em que difere**. Sem citações de enfeite. Tom neutro.
- **A seção "Limitations" é obrigatória** no template ACL (`\section*{Limitations}`, depois da conclusão). Se ela conta no limite de páginas, confirmar na chamada do evento. Escreva de boa-fé: aumenta a credibilidade.
- Checklist de NLP Responsável do ARR: licenças dos dados, dados pessoais, anotadores (pagamento/consentimento), uso de assistentes de IA na escrita, custo computacional.
- Para recursos (dataset/benchmark): documente com *data card* / *datasheet*; siga o checklist do BetterBench (uso no mundo real, reprodutibilidade, manutenção).

## 8. Estilo de frase

- Preciso e simples. "Pontos vêm de insight técnico, não de soar sofisticado."
- Primeira e última frase de cada parágrafo planejadas: o que ele mostra e onde se encaixa.
- Presente para o que o artigo faz (*"We show"*); passado para o que foi executado (*"We ran"*).
- Evite: "novel", "significantly" sem teste estatístico, "clearly", "to the best of our knowledge" sem busca feita.
- Números com unidade e incerteza: *"−7.4 pp (95% CI −10.1 to −4.6)"*.

## 9. Processo

1. Narrativa em tópicos → 2. resumo → 3. introdução em tópicos → 4. esqueleto completo em tópicos → 5. figuras de resultado → 6. prosa → 7. revisões.
- Peça feedback em cada etapa (tópicos são rápidos de revisar).
- Para cada seção: "o que dá errado se eu cortar?" Sem resposta, corte.
- LLM pode gerar primeiro rascunho a partir dos tópicos; nunca colar sem reescrever. Declare o uso no checklist.
- Um mês antes do prazo: parar de explorar, só destilar e escrever.

## 10. Formato ACL (template oficial `acl-org/acl-style-files`)

- `\usepackage[review]{acl}` para submissão anônima; `\usepackage[final]{acl}` na versão final/arXiv.
- Segundo o `formatting.md` oficial: artigo longo tem até 8 páginas de conteúdo na revisão (9 na versão final); curto, 4 (5 na final). Referências ilimitadas. Figuras e tabelas do texto principal contam no limite; apêndices não, mas a versão de revisão precisa se sustentar sem eles.
- O template pede DOI em todas as referências quando houver; senão, link do ACL Anthology.
- Citações: `\citet{}` no texto ("Yao et al. (2024) show"), `\citep{}` entre parênteses.
- Use as entradas do ACL Anthology / arXiv para o .bib; confira autores e ano de cada uma.

## Fontes

- Neel Nanda, *Highly opinionated advice on how to write ML papers* (2025): https://www.alignmentforum.org/posts/eJGptPbbFPZGLpjsp/highly-opinionated-advice-on-how-to-write-ml-papers
- *How to ML Paper — A brief guide*: https://docs.google.com/document/d/16R1E2ExKUCP5SlXWHr-KzbVDx9DBUclra-EbU8IB-iE/mobilebasic
- BetterBench (Reuel et al., 2024): https://arxiv.org/abs/2411.12990
- Confiabilidade de avaliação de agentes, várias execuções e pass^k: https://arxiv.org/html/2602.07150v2
- Template ACL: https://github.com/acl-org/acl-style-files
- Checklists do ARR publicados no ACL Anthology (ex.): https://aclanthology.org/attachments/2026.acl-long.635.checklist.pdf
