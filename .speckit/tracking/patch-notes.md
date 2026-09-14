---
dono: IA (escreve) / César (lê)
atualizado: 2026-09-14
---

# Patch notes — milestone atual

<!-- Mudanças observáveis + aprendizados, não só "o que". Teto: 1 milestone. No fechamento, compacta pra plans/done.md e arquiva o bruto em _archive/. -->

## M0: fundação documental (2026-09-14)

O repo nasceu da pasta-base 1.1 no nível N2, com o README carregando o aviso de uso
educacional em português e em inglês, um `.gitignore` que barra qualquer imagem e o plano
de estudo em `plans/current.md`.

Aprendizado da entrevista: sem gabarito sintético não existe "% de sucesso", por isso o
gerador de marca (F0) e a métrica de cor (F1) vêm antes de qualquer detector.

## M1: pipeline F0 a F6 (2026-09-14)

Entrou o pacote `src/watermark_cv/` (gerador, régua ΔE2000, três detectores, inversão alfa,
Telea, Navier-Stokes, exemplares, escolha automática, features da F5), 16 testes, os scripts
`f4_grid.py`, `f5_calibrate.py`, `f6_robust.py` e `run_real.py`, e a pasta `relatorios/`
com os números e a leitura em `relatorios/README.md`. O `requirements.txt` está fixado nas
versões instaladas.

Aprendizados que custaram alguma coisa:

1. Top hat com elemento estruturante mais estreito que o traço da marca devolve quase nada;
   o primeiro teste deu IoU 0 por isso.
2. A F4 testava alfas que caíam em cima da grade de busca, e isso a deixava otimista. Quem
   pegou foi a F6, que sorteia alfa fora da grade; o refino de 0,01 corrigiu, e a F4 foi
   rodada de novo.
3. Nos cards, a mediana dos gradientes sem alinhar marcou 60.205 px e nenhum no rodapé.
   Alinhar pelo último bloco de conteúdo resolveu.
4. A regra da escolha automática não foi ajustada na grade que a mede, de propósito; o
   ganho que ela deixa na mesa está anotado na leitura como próximo passo.
