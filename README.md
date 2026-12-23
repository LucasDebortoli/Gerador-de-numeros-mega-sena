# Gerador de números da Mega da Virada

Programa em Python que gera jogos aleatórios de 6 dezenas, com pesos calculados a partir dos sorteios anteriores da Mega da Virada (2009 a 2025). Os jogos ficam salvos para você conferir depois do sorteio.

> **Aviso:** o gerador não aumenta a chance de ganhar. Todo jogo de 6 dezenas tem a mesma chance, 1 em 50.063.860. A aba **Matemática** explica por quê.

## Baixar para Windows

1. Abra a [versão mais recente](https://github.com/LucasDebortoli/Gerador-de-numeros-mega-sena/releases/latest).
2. Baixe o `GeradorMegaDaVirada.exe` e abra com dois cliques. Não precisa instalar o Python.

O executável não tem assinatura digital, então o Windows pode mostrar o aviso "O Windows protegeu o computador". Para abrir mesmo assim, clique em **Mais informações** e em **Executar assim mesmo**.

## Como usar

**Gerar:** escolha a quantidade (1 a 50) e clique em **Gerar e salvar**.

![Aba Gerar](capturas/gerar.png)

**Jogos salvos:** depois do sorteio, digite as 6 dezenas e clique em **Conferir**. Os jogos com quadra, quina ou sena ficam destacados.

![Aba Jogos salvos](capturas/salvos.png)

**Matemática:** mostra a conta do jogo selecionado, passo a passo.

![Aba Matemática](capturas/matematica.png)

Os jogos são gravados em `MegaDaVirada/jogos_salvos.json`, na sua pasta de usuário.

## A lógica

1. Conta quantas vezes cada dezena saiu nas edições do histórico.
2. O peso de cada dezena é `frequência + 1`. O `+1` mantém no jogo as que nunca saíram.
3. Sorteia 6 dezenas, uma por vez e sem repetir, com chance proporcional ao peso, usando o gerador aleatório do sistema operacional.

Os pesos mudam o que o programa escolhe, não o que o globo sorteia: os sorteios são independentes.

## Rodar pelo código

Precisa do Python 3.10 ou mais novo, com Tkinter (no Ubuntu: `sudo apt install python3-tk`). Não há outras dependências.

```bash
python app.py
python -m unittest
```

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
| `mega_da_virada.json` | Resultados de 2009 a 2025 |
| `test_nucleo.py` | Testes |
| `capturas.py` | Gera as imagens deste README |

Os resultados vêm da [loteriascaixa-api](https://github.com/guto-alves/loterias-api), que replica os dados da Caixa. Projeto sem vínculo com a Caixa. Para incluir uma nova edição, acrescente o concurso ao JSON no mesmo formato.
