# Controle Estatístico de Processos

**Engenharia com Dados · Curso 1**

[![Testes e publicação](https://github.com/guilherme-b-azevedo/controle-estatistico-de-processos/actions/workflows/publish.yml/badge.svg)](https://github.com/guilherme-b-azevedo/controle-estatistico-de-processos/actions/workflows/publish.yml)

Curso gratuito e aberto sobre controle estatístico de processos (CEP): como separar a variação normal de um processo daquela que pede uma ação, com gráficos de controle e índices de capacidade. Tudo se passa em uma fábrica fictícia que usina eixos de aço, com simulações no navegador, planilhas prontas e, para quem programa, o mesmo cálculo em Python.

- **Leia o curso:** <https://guilherme-b-azevedo.github.io/controle-estatistico-de-processos/>
- **Baixe o PDF:** <https://guilherme-b-azevedo.github.io/controle-estatistico-de-processos/controle-estatistico-de-processos.pdf>

> **Primeira edição completa.** As quatro unidades estão publicadas. Os números do texto são calculados por código e conferidos por testes automáticos; o conteúdo ainda não passou pela revisão de um especialista externo. Correções e sugestões são bem-vindas: veja [Erros e sugestões](#erros-e-sugestões).

## Unidades

1. Variação e por que ela importa
2. Gráficos de controle para variáveis (X̄-R e I-MR)
3. Gráficos de controle para atributos (p e c)
4. Capacidade do processo (Cp e Cpk)

Cada unidade traz objetivos de aprendizagem, texto com exemplos resolvidos, uma simulação interativa, uma planilha para baixar, uma caixa opcional "Para quem programa", três questões de autoestudo, cinco questões objetivas (incluindo asserção e razão) com gabarito comentado e um resumo.

## Para quem é

Estudantes de engenharia e de cursos técnicos da área industrial, e profissionais de produção e de qualidade que querem entender, ou rever, o que está por trás dos gráficos de controle.

Carga horária estimada: 16 horas (4 por unidade).

## Os dados

Os dados são simulados, com sementes fixas, e ficam na pasta [`dados/`](dados/) em formato CSV (separador vírgula, ponto decimal). O gerador é o arquivo [`cep/datasets.py`](cep/datasets.py); os testes conferem que os arquivos da pasta são exatamente os que o gerador produz e que cada situação da história aparece onde deve.

## Como rodar o projeto

Você vai precisar do [uv](https://docs.astral.sh/uv/) e do [Quarto](https://quarto.org/) (versão 1.11.9, a usada na Action; para gerar o PDF, também do TinyTeX: `quarto install tinytex`).

```bash
uv sync --group site       # instala as dependências
uv run pytest              # roda os testes
uv run gerar-dados         # gera de novo os arquivos de dados/
uv run gerar-planilhas     # gera de novo as planilhas de planilhas/
uv run quarto preview      # abre o site no navegador, com atualização automática
uv run quarto render       # gera o site e o PDF em _book/
uv run verificar-links     # confere os links do site e do PDF gerados (--online: acessa cada URL)
```

A cada envio para a branch `main`, uma GitHub Action roda os testes (inclusive o recálculo das planilhas no LibreOffice Calc), gera o site e o PDF, confere os links e publica tudo no GitHub Pages; depois da publicação, acessa cada link do site e do PDF publicados. Nos *pull requests*, a mesma Action roda os testes, gera o site e o PDF e confere os links, sem publicar nada.

## Estrutura

| Caminho | O que é |
|---|---|
| `_quarto.yml` | Configuração do livro (capítulos, site e PDF) |
| `_extensions/online/` | Extensão do Quarto (atalho `online`) que gera, no PDF, links para o site publicado |
| `index.qmd` | Página inicial do curso |
| `historia.qmd` | A fábrica, as pessoas e os dados |
| `unidades/` | Uma página por unidade |
| `dados/` | Arquivos CSV usados nas unidades |
| `planilhas/` | Planilhas das unidades (.xlsx), geradas por `cep/planilhas.py` |
| `cep/` | Código Python: gerador de dados, planilhas, cálculos das unidades e formatação de números |
| `tests/` | Testes do código e dos dados |
| `LICENCA-TEXTO.md` | Licença do texto e sugestão de crédito |
| `.github/workflows/publish.yml` | GitHub Action: testes, geração do site e do PDF, conferência de links e publicação |

## Créditos

Curadoria e revisão técnica: **Guilherme B. Azevedo** · conteúdo produzido com apoio de IA.

O texto, os dados simulados, as planilhas, as simulações e o código foram produzidos com apoio de ferramentas de inteligência artificial, com curadoria e revisão técnica de Guilherme B. Azevedo. Os números do texto são calculados por código a cada nova versão, e os testes automáticos conferem os dados, as planilhas e os cálculos de cada unidade.

## Como citar

Formato ABNT (NBR 6023):

> CONTROLE estatístico de processos. Curadoria e revisão técnica: Guilherme B. Azevedo · conteúdo produzido com apoio de IA. 1. ed. [*S. l.*: *s. n.*], 2026. (Engenharia com Dados, 1). Disponível em: https://guilherme-b-azevedo.github.io/controle-estatistico-de-processos/. Acesso em: (data do seu acesso).

Para reutilizar ou adaptar o material, use a sugestão de crédito de [`LICENCA-TEXTO.md`](LICENCA-TEXTO.md).

## Erros e sugestões

Encontrou um erro, um número estranho ou um trecho confuso? Abra uma [*issue*](https://github.com/guilherme-b-azevedo/controle-estatistico-de-processos/issues) indicando a unidade e a seção. Como os números do texto vêm do código, correções de cálculo são feitas no código Python (`cep/` e as células dos arquivos `.qmd`) e conferidas com `uv run pytest`; propostas de mudança também podem chegar como *pull request*.

## Licenças

- **Texto** (arquivos `.qmd` e o conteúdo do site e do PDF) e **dados** (pasta `dados/`): [Creative Commons Atribuição 4.0 Internacional (CC BY 4.0)](https://creativecommons.org/licenses/by/4.0/deed.pt-br). Veja [`LICENCA-TEXTO.md`](LICENCA-TEXTO.md).
- **Código** (pasta `cep/` e testes): [MIT](LICENSE).
