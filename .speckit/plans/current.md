---
dono: César
atualizado: 2026-09-14
status: entregue
---

# Plano de estudo: watermark-cv

## Objetivo (1 frase)

Construir, só com visão computacional clássica, um pipeline que acha a marca d'água,
recupera o que havia embaixo dela e diz, com número medido contra gabarito, quantos por
cento da cor original ele acertou.

## A ideia central, antes das fases

Quase toda marca d'água visível é uma mistura alfa: `J = α·W + (1 − α)·I`. `I` é a imagem
original, `W` é a marca (cor sólida ou logo), `α` em [0, 1] é a opacidade por pixel e `J` é
o que você vê. Essa conta separa o problema em dois casos com matemática diferente.

Quando a marca é translúcida (`α < 1`), a informação original continua na imagem, apenas
comprimida, e `I = (J − α·W) / (1 − α)`. Se você estimar `α` e `W`, a cor volta sem
inventar nada. O erro vem da quantização de 8 bits e da compressão JPEG, e cresce quando
`α` se aproxima de 1, porque a conta divide por `1 − α`.

Quando a marca é opaca (`α ≈ 1`), a informação foi destruída e só dá para estimar pelo
entorno: inpainting, que propaga cor e estrutura da borda para dentro. Neste caso
"adivinhar a cor" é literal.

O plano inteiro gira em torno dessa divisão, e medir onde uma técnica vira a outra é o
principal resultado do estudo.

## As 8 imagens e o papel de cada uma

Copiadas do Downloads para `data/raw/` em 14/09/2026, fora do git. Dimensões lidas com PIL.

| Arquivo | Pixels | O que tem | Papel |
|---|---|---|---|
| `Player-1788796026885.jpg`, `Player-1788841959404.jpg`, `Player-1788842951419.jpg`, `Player-1788843051524.jpg`, `Player-1788915957737.jpg` | 1080×1350 cada | Cards do FC Tools Hub. Rodapé "Simulate your career on fctoolshub.com" e logo FC TOOLS HUB, opacos, sobre fundo escuro quase liso | Caso de várias imagens: a mesma marca em 5 cards, com a posição vertical mudando conforme o tamanho do card |
| `80d971288f7b417878908e514d427a58.jpg` | 736×736 | Meme do pudim. Marca "ROLE…" branca e translúcida no meio do pudim, mais a legenda "um pudão" opaca | Caso difícil: marca translúcida, imagem única, sobre textura |
| `857c6e6b53193729e477c5905a2421f2.jpg` | 736×736 | Silhueta em duas cores, azul e preto | Controle negativo e base lisa para marca sintética (caso fácil) |
| `flubs-the-fool.webp` | 745×460 | Pintura com muita textura | Controle negativo e base texturizada para marca sintética (caso difícil de inpainting) |

A variação de posição nos cards e a ausência de marca nos dois controles vêm de inspeção
visual; a F2 mede as duas coisas.

## Fases

### F0: ambiente e gabarito sintético

Criar o venv e o `requirements.txt` da stack do CLAUDE.md. Escrever `synth.py`, que aplica
uma marca sintética com semente fixa (texto ou logo, cor, `α` constante ou variando,
posição) e guarda `I`, `J`, a máscara `M` e o mapa de `α`. As bases são as imagens de
exemplo do scikit-image, que entram nos testes e rodam em qualquer máquina, e as 8 fotos,
que só rodam local.

Você aprende o modelo de mistura alfa na prática e por que semente fixa é o que torna um
número reproduzível.

Aceite: teste de ida e volta. Aplicar marca com `α ≤ 0,6` e `W` conhecidos e inverter com
os mesmos valores devolve `I` com ΔE2000 médio abaixo de 1 dentro da máscara, e a máscara
gravada é idêntica à aplicada.

### F1: a régua vem antes do método

Escrever `metrics.py`: converte para CIELAB (`skimage.color.rgb2lab`), calcula ΔE2000 por
pixel (`skimage.color.deltaE_ciede2000`) só dentro da máscara verdadeira e reporta o
percentual de pixels com ΔE2000 abaixo de 1, de 2 e de 5, o ΔE2000 mediano, e PSNR e SSIM
na máscara como referência. O "% de acerto" principal do projeto é ΔE2000 < 2.

Dois baselines obrigatórios: não fazer nada (devolver `J`) e preencher a máscara com a cor
média da borda. Método que não bate os dois não serve para nada.

Você aprende por que distância euclidiana em RGB mente sobre percepção de cor, e por que
métrica e baseline precisam existir antes do primeiro detector.

Aceite: teste unitário da métrica (imagem idêntica dá 100%; um deslocamento de cor
conhecido cai na faixa certa) e tabela dos dois baselines no conjunto sintético.

### F2: detecção

Cada detector é medido por IoU, precisão e revocação da máscara contra o gabarito
sintético, e depois rodado nas fotos reais só para inspeção.

F2a, várias imagens (os 5 cards). Alinhar os cards pelo rodapé com `cv2.matchTemplate`,
porque a posição muda entre eles. Com os cards alinhados, a mediana dos gradientes destaca
o que é constante entre as imagens (Dekel et al. 2017) e o limiar de Otsu vira máscara. A
lição é que "igual entre as imagens" também pega pedaços do layout do card, e você vai ver
esse falso positivo estrutural acontecer.

F2b, imagem única e marca translúcida (pudim). Uma marca clara misturada por alfa puxa os
pixels na direção de `W` e achata o contraste local. Features: top hat e black hat
morfológicos, magnitude de gradiente (Sobel), bordas de Canny e componentes conexos
filtrados por forma, com MSER para regiões de texto. A lição é que a legenda "um pudão"
também é texto sobreposto e vai acender; achar texto e achar marca d'água são problemas
diferentes.

F2c, opcional, a parte "IA" do projeto. Classificador clássico por pixel ou por patch
(random forest do scikit-learn) sobre as features da F2b, treinado só em marca sintética.
A lição é a distância entre sintético e real, e o overfitting na fonte e na cor da marca
usadas no treino.

Aceite: detector rodando nos controles negativos com o resultado registrado, e IoU medido
no conjunto sintético. A meta numérica de IoU só é fixada depois dos baselines da F1.

### F3: limpeza

F3a, inversão alfa para marca translúcida. Estimar `W` (assumida uniforme; mediana dos
pixels mais claros da máscara) e `α`. Na imagem única, busca em grade de `α` entre 0,05 e
0,95, escolhendo o valor que minimiza a energia de gradiente na borda da máscara depois de
restaurar: marca bem removida não deixa contorno. Nos cards, estimativa conjunta de `α` e
`W` usando as várias imagens.

F3b, inpainting para marca opaca. `cv2.inpaint` com `INPAINT_TELEA` (Telea 2004) e
`INPAINT_NS` (Bertalmio et al. 2001). Extra: implementar à mão uma versão simples do
inpainting por exemplares de Criminisi et al. (2004), que copia patches do entorno e segura
textura melhor do que a difusão.

F3c, escolha automática: `α` estimado alto vai para inpainting, baixo vai para inversão.
Opcional: híbrido que inverte e depois faz inpainting só onde `1/(1 − α)` amplifica demais
o ruído.

Você aprende que difusão borra textura, e que a inversão recupera detalhe mas explode com
JPEG e com `α` alto.

Aceite: no sintético, cada método bate os dois baselines da F1 na faixa de `α` em que ele
se aplica, com tabela por `α` e por tipo de fundo.

### F4: o palpite da cor, com % de sucesso

Rodar a grade completa: `α` em {0,2; 0,4; 0,6; 0,8; 1,0} × marca de texto ou logo × fundo
liso ou texturizado × JPEG sem perda, qualidade 90 e qualidade 70. Para cada caso: % de
acerto, ΔE2000 mediano e mapa de calor do ΔE2000. O resultado principal é a curva de %
de acerto contra `α`, por método, que mostra onde a cor ainda é recuperável e onde vira
chute.

Na foto real não existe gabarito, e o sistema não inventa acerto: devolve a imagem
restaurada e o `α` estimado. Transformar isso em previsão é trabalho da F5.

Aceite: relatório gerado por um comando, com a mesma semente dando os mesmos números.

### F5, opcional: % previsto na foto real

Com os resultados da F4, ajustar uma regressão simples que prevê o % de acerto a partir do
que dá para medir numa foto real: `α` estimado, variância de textura no entorno da máscara
e qualidade JPEG estimada. Na foto real o sistema passa a dizer "espero acertar cerca de X%
da cor", com intervalo. Validação: prever num pedaço separado do sintético e comparar com o
medido.

Você aprende calibração, e a diferença entre acerto medido e acerto previsto.

### F6, opcional: a marca que resiste

Repetir F2 e F3 contra marcas com perturbação aleatória por imagem (posição, escala, `α` e
uma pequena deformação), como Dekel et al. propõem, e medir quanto o acerto cai. Fecha o
estudo pelo lado de quem protege a imagem.

## Estrutura prevista (nasce na F0)

```
src/watermark_cv/  synth.py  metrics.py  detect.py  restore.py  report.py
tests/
scripts/
data/      fora do git
outputs/   fora do git
```

## Critérios de aceite do estudo

1. `pytest` verde, cobrindo a ida e volta da mistura alfa, a métrica e os detectores num
   caso sintético trivial.
2. Tabela da F4 gerada por um comando, com semente fixa.
3. `git ls-files` sem nenhuma extensão de imagem, conferido antes de cada push.
4. Nenhum pacote de modelo generativo no `requirements.txt`.

## Resultado (14/09/2026)

Leitura completa em `relatorios/README.md`. Desvios do plano registrados em
`tracking/decisions.md`.

| Fase | Aceite | Evidência |
|---|---|---|
| F0 | cumprido: ida e volta com ΔE2000 médio < 1 para alfa ≤ 0,6; máscara idêntica | `tests/test_synth.py` |
| F1 | cumprido: métrica testada; baselines medidos (nada 0,1 a 0,9%, média da borda 8,9 a 11,7%) | `tests/test_metrics.py`, `relatorios/f4.md` |
| F2 | cumprido: IoU medido (top hat 0,57 a 0,76, floresta 0,46 a 0,63) e controles negativos registrados | `relatorios/f4.md`, `relatorios/README.md` |
| F3 | cumprido: cada método bate os dois baselines na faixa de alfa em que se aplica | `relatorios/f4.md` |
| F4 | cumprido: um comando; duas rodadas com semente 0 deram o mesmo SHA-256 nos dois CSVs | `relatorios/f4.md` |
| F5 | cumprido com ressalva: erro médio de 13,4 pontos contra 32,1 da constante, mas intervalo de 90% de ± 29,8 | `relatorios/f5.md` |
| F6 | cumprido | `relatorios/f6.md` |

Critérios do estudo: 16 testes verdes; tabela da F4 reproduzível; `git ls-files` sem imagem,
conferido antes do commit; nenhum pacote generativo no `requirements.txt`.

## Bloqueadores conhecidos

Nenhum. O risco do JPEG se confirmou: com qualidade 90 a inversão cai de 99,0% para 37,8%
de acerto, e no pudim real a marca continuou visível.

## Perguntas abertas

1. Licença do código. Até decidir, todos os direitos reservados.
2. Limiares de ΔE2000 (1, 2 e 5) seguem uso comum; conferir a referência antes de citar em
   texto formal.
3. Pôr `*.egg-info/` no `.gitignore` (o `pip install -e` gera essa pasta). Mudar o
   `.gitignore` é A2; até lá ela fica fora dos commits por `git add` explícito.

## Referências

Citadas de memória, sem busca nesta sessão. Conferir antes de usar em texto formal.

1. Dekel, Rubinstein, Liu, Freeman. On the Effectiveness of Visible Watermarks. CVPR 2017.
2. Telea. An Image Inpainting Technique Based on the Fast Marching Method. Journal of
   Graphics Tools, 2004.
3. Bertalmio, Bertozzi, Sapiro. Navier-Stokes, Fluid Dynamics, and Image and Video
   Inpainting. CVPR 2001.
4. Criminisi, Pérez, Toyama. Region Filling and Object Removal by Exemplar-Based Image
   Inpainting. IEEE Transactions on Image Processing, 2004.
5. Sharma, Wu, Dalal. The CIEDE2000 Color-Difference Formula: Implementation Notes,
   Supplementary Test Data, and Mathematical Observations. Color Research & Application,
   2005.
6. Otsu. A Threshold Selection Method from Gray-Level Histograms. IEEE Transactions on
   Systems, Man, and Cybernetics, 1979.
7. Matas, Chum, Urban, Pajdla. Robust Wide Baseline Stereo from Maximally Stable Extremal
   Regions. BMVC 2002.
