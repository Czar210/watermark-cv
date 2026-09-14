# Leitura dos resultados

Escrita à mão em 14/09/2026 em cima de [f4.md](f4.md), [f5.md](f5.md) e [f6.md](f6.md). Os
números vêm desses relatórios; se eles forem gerados de novo, esta leitura precisa ser
conferida. "Acerto" é sempre o % dos pixels da máscara verdadeira com ΔE2000 < 2, medido em
marca sintética.

## Dá para adivinhar a cor embaixo da marca?

A resposta depende de duas coisas que o método não controla: a opacidade da marca e a
compressão da imagem.

Com a marca translúcida e a imagem sem perda, a inversão da mistura alfa acerta 99,0% dos
pixels, praticamente o mesmo que o oráculo com o alfa verdadeiro. Nesse caso a cor volta por
conta, sem adivinhação nenhuma. Basta um JPEG de qualidade 90 para a inversão cair para
37,8%, e qualidade 70 para 25,9%: a conta divide o erro de compressão por (1 − alfa), e o que
era ruído invisível vira mancha. Foto publicada na internet costuma ser JPEG, então a maior
parte do que a inversão precisaria já foi embora antes de ela começar.

Com a marca opaca (alfa 1) a inversão zera e só o inpainting responde. Aí sim é palpite:
Telea acerta 45,4% nas marcas opacas, e na média de todos os alfas vai de 78,9% em fundo
liso a 30,8% em fundo com textura. Difusão acerta onde o fundo é previsível e erra onde há
detalhe. A versão por exemplares, que deveria segurar textura, ficou em 24,8% na textura,
abaixo do Telea; a simplificação no termo de dados e o patch de 9 px são os suspeitos.

A curva por alfa mostra o cruzamento. Na média com JPEG, o Telea já passa a inversão em
alfa 0,4 (60,9% contra 59,0%), e a distância só cresce dali em diante.

## A escolha automática deixa pontos na mesa

O método `auto` escolheu inversão em 100% dos casos até alfa 0,6, inclusive com JPEG, onde o
Telea teria ido melhor (em alfa 0,6: 45,2% contra 53,4%). A regra olha o alfa e a razão de
energia de borda; a blocagem do JPEG, que a F5 já mede, deveria entrar na decisão. Não
ajustei a regra aqui porque ajustá-la na mesma grade que a mede seria medir com a régua
viciada. Fica como próximo passo, ajustado numa semente e medido em outra.

## Detecção é o gargalo

Com a máscara verdadeira, o `auto` acerta 42,2% em textura; com a máscara da floresta
(`ponta_a_ponta`) cai para 20,0%. Em fundo liso a queda é menor, de 66,6% para 58,1%. Na
textura os dois detectores acendem a própria textura, com precisão de 0,25 (floresta) e
0,32 (top hat).

A parte "IA" perdeu para a heurística: o top hat ganhou da floresta em todo alfa, com IoU de
0,57 a 0,76 contra 0,46 a 0,63. Ressalva honesta: a escala do top hat foi fixada depois de
medir o traço do gerador sintético (ver `decisions.md`), então ele está sintonizado nesta
grade. Nas fotos reais ele não se sustenta: marcou 17,5% da imagem do pudim e 27,2% do
Flubs, que não tem marca nenhuma.

## A marca que resiste (F6)

Com a marca fixa, juntar várias imagens acha a marca sem gabarito nenhum (IoU de 0,79 a
0,80). O alfa estimado pelo desvio entre as imagens erra de 0,01 a 0,05, e isso basta para
o acerto ficar entre 12,6% (5 imagens) e 39,1% (20 imagens). Usar a máscara achada pelas
várias imagens e estimar o alfa pela borda de cada uma sobe para 48,7% a 55,1%, ainda longe
dos 99,6% a 100% que a mesma restauração alcança com a máscara verdadeira.

Com a perturbação por imagem (até 20 px de deslocamento, escala de 0,9 a 1,1 e alfa de 0,4
a 0,6), o ataque por várias imagens desaba: IoU de 0,05 a 0,07 e acerto de no máximo 4,1%.
Só que cada imagem sozinha, com a máscara conhecida, ainda acerta de 96,0% a 99,2%. A
perturbação protege contra quem junta muitas fotos para achar a marca, e deixa exposto quem
já sabe onde a marca está.

## Quanto dá para prever sem gabarito (F5)

A floresta de regressão erra em média 13,4 pontos percentuais ao prever o acerto de uma base
que nunca viu, contra 24,2 da regressão linear e 32,1 de chutar a média. O intervalo de 90%
sai com 29,8 pontos para cada lado. A previsão separa bem "vai dar certo" de "vai dar
errado" e diz pouco além disso.

## Fotos reais

Sem gabarito, então só previsão. Estes números são sobre fotos de terceiros que ficam fora
do git, e nenhuma imagem delas ou do resultado foi publicada.

Nos cards, alinhar cada um pelo último bloco de conteúdo achou o rodapé nos cinco, e o Telea
apagou texto e logo sobre o fundo escuro quase liso. Na inspeção visual sobra um fantasma
quase invisível do JPEG em volta das letras. A F5 prevê de 94,8% a 98,0% de acerto, com
intervalo descendo até 65%. Ressalva: os cards têm 1080×1350 px e traço fino, bem fora da
grade sintética, que tem no máximo 320 px de lado, então a previsão extrapola.

No pudim, o método falhou. A floresta não achou nada na caixa da marca, o que faz sentido:
"ROLE" tem alfa abaixo do mínimo usado no treino (0,15). O top hat pegou parte de R, O e L e
acendeu a borda do pudim; com essa máscara o alfa estimado ficou em 0,05 e a marca continua
visível depois da limpeza. A F5 prevê 31,3%, com intervalo de 1,5% a 61,1%. O plano chamou
esse de caso difícil, e ele foi.

Nos controles negativos, sem marca nenhuma, o top hat marcou 16,7% da silhueta azul e 27,2%
do Flubs; a floresta, 0% e 20,0%. Num uso de verdade, cada um desses pixels seria
"restaurado" sem necessidade.

## O que eu faria a seguir

1. Regra automática com a blocagem do JPEG, ajustada numa semente e medida em outra.
2. Um detector que use a própria mistura alfa: procurar a região onde inverter com algum
   alfa apaga uma borda, em vez de features genéricas de brilho.
3. Floresta treinada com alfa abaixo de 0,15 e com marca antialiasada, como a do pudim.
