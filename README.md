# Gerador de números da Mega da Virada

Programa em Python que gera jogos de 6 a 20 dezenas de dois modos: com pesos calculados a partir dos sorteios anteriores da Mega da Virada (2009 a 2025) ou de forma totalmente aleatória. Os jogos ficam salvos para você conferir depois do sorteio.

> **Aviso:** o gerador não aumenta a chance de ganhar. Todo jogo de 6 dezenas tem a mesma chance, 1 em 50.063.860. A aba **Matemática** explica por quê.

## Baixar para Windows

1. Abra a [versão mais recente](https://github.com/LucasDebortoli/Gerador-de-numeros-mega-sena/releases/latest).
2. Baixe o `GeradorMegaDaVirada.exe` e abra com dois cliques. Não precisa instalar o Python.

O executável não tem assinatura digital, então o Windows pode mostrar o aviso "O Windows protegeu o computador". Para abrir mesmo assim, clique em **Mais informações** e em **Executar assim mesmo**.

## Como usar

**Gerar com estatística:** escolha a quantidade de jogos (1 a 50) e de dezenas por jogo (6 a 20) e clique em **Gerar e salvar**. O programa mostra o custo da aposta e a chance da sena. Usa o histórico e descarta jogos que contenham uma combinação já sorteada na Mega da Virada.

![Aba Gerar com estatística](capturas/gerar.png)

**Aleatório puro:** não usa o histórico; as 60 dezenas têm a mesma chance. Para cada jogo, mostra a discrepância: a porcentagem das 6 dezenas do sorteio mais parecido que não estão no jogo (0% = contém um jogo já sorteado, 100% = nenhuma dezena em comum).

![Aba Aleatório puro](capturas/aleatorio.png)

**Testar números:** marque de 6 a 20 números no volante, ou clique em **Sortear 6 números**, para ver se eles batem com algum jogo que você gerou. "Bater" é ter pelo menos 6 números iguais aos do jogo. A lista mostra todos os jogos, do mais parecido para o menos.

O botão **Repetir até um jogo sair** simula sorteios de 6 números, um atrás do outro, até sair algum dos seus jogos salvos. Ele mostra quantos sorteios foram feitos, a chance por sorteio e a chance de um jogo já ter saído nessa quantidade de sorteios. Com poucos jogos de 6 dezenas são milhões de sorteios, o que pode levar de segundos a cerca de um minuto; dá para parar quando quiser.

![Aba Testar números](capturas/testar.png)

**Analisar jogo:** marque um jogo escolhido por você para ver se ele foge do padrão. O programa compara 7 critérios (números pares, mesma coluna, mesma linha, seguidos, datas, soma e distância igual) com o que ocorre em jogos ao acaso, e dá uma avaliação geral. Fugir do padrão não muda a chance de ganhar, mas jogos com datas ou desenhos no volante costumam ser escolhidos por mais gente.

![Aba Analisar jogo](capturas/analisar.png)

**Jogos salvos:** depois do sorteio, digite as 6 dezenas e clique em **Conferir**. Os jogos com quadra, quina ou sena ficam destacados. Apostas com mais de 6 dezenas podem ganhar vários prêmios de uma vez, e a coluna **Prêmio** mostra todos.

![Aba Jogos salvos](capturas/salvos.png)

**Matemática:** mostra a conta do jogo selecionado, passo a passo.

![Aba Matemática](capturas/matematica.png)

**Copiar e Exportar:** copie ou exporte os números marcados no volante, ou os jogos selecionados em **Jogos salvos** (use Ctrl ou Shift para escolher vários). A exportação gera uma planilha `.csv` ou um texto `.txt`.

Os jogos são gravados em `MegaDaVirada/jogos_salvos.json`, na sua pasta de usuário.

## A lógica

1. Conta quantas vezes cada dezena saiu nas edições do histórico.
2. O peso de cada dezena é `frequência + 1`. O `+1` mantém no jogo as que nunca saíram.
3. Sorteia as dezenas do jogo, uma por vez e sem repetir, com chance proporcional ao peso, usando o gerador aleatório do sistema operacional.
4. Se o jogo contiver uma combinação já sorteada, descarta e gera outro.

Na aba **Aleatório puro**, os passos 1, 2 e 4 não se aplicam: todas as dezenas têm a mesma chance.

O custo usa R$ 6,00 por combinação de 6 dezenas. Se a Caixa mudar o preço, altere `PRECO_SIMPLES` em `nucleo.py`.

Os pesos mudam o que o programa escolhe, não o que o globo sorteia: os sorteios são independentes.

## Rodar pelo código

Precisa do Python 3.10 ou mais novo, com Tkinter (no Ubuntu: `sudo apt install python3-tk`). Não há outras dependências.

No Linux:

```bash
python3 app.py
python3 -m unittest
```

No Windows, use `python` no lugar de `python3`.

Para gerar o executável, no Windows:

```bash
pip install pyinstaller
pyinstaller --onefile --windowed --name GeradorMegaDaVirada --add-data "mega_da_virada.json;." app.py
```

O GitHub Actions faz esse build a cada envio, e publica uma release quando uma tag `v*` é criada.

## Arquivos

| Arquivo | Conteúdo |
|---|---|
| `app.py` | Interface gráfica |
| `nucleo.py` | Estatística, sorteio e gravação dos jogos |
| `analise.py` | Análise de padrão de um jogo |
| `mega_da_virada.json` | Resultados de 2009 a 2025 |
| `test_nucleo.py`, `test_analise.py` | Testes |
| `capturas.py` | Gera as imagens deste README |

Os resultados vêm da [loteriascaixa-api](https://github.com/guto-alves/loterias-api), que replica os dados da Caixa. Projeto sem vínculo com a Caixa. Para incluir uma nova edição, acrescente o concurso ao JSON no mesmo formato.
