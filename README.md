# watermark-cv

Projeto de estudo: detectar e remover marca d'água visível com visão computacional
clássica, sem nenhum modelo generativo, e medir quanto da cor original embaixo da marca
o método consegue adivinhar.

## Aviso: finalidade exclusivamente educacional

Este repositório existe para aprender visão computacional. Ele não deve ser usado para
remover marca d'água de conteúdo de terceiros, para se apropriar de obra alheia nem para
contornar qualquer proteção de direito autoral.

Remover ou alterar informação de gestão de direitos sem autorização pode ser ilícito. No
Brasil, a Lei 9.610/98 trata disso no art. 107; nos Estados Unidos, o DMCA, em
17 U.S.C. §1202. Este aviso não constitui aconselhamento jurídico.

Por construção, o projeto segue três regras:

1. Nenhuma imagem de terceiros é versionada. As fotos de estudo ficam em `data/`, fora
   do git, e o `.gitignore` bloqueia qualquer arquivo de imagem em qualquer pasta.
2. Todo número de acerto publicado aqui vem de marcas d'água sintéticas, aplicadas pelo
   próprio projeto sobre imagens de exemplo que o scikit-image carrega em tempo de
   execução. Numa foto real não existe gabarito, então nela não se reporta acerto.
3. Nenhuma saída limpa de imagem de terceiros é publicada, nem aqui nem em issue.

Por que estudar isso: Dekel et al. (CVPR 2017) mostraram que a marca d'água visível
aplicada sempre do mesmo jeito é frágil, e usaram a remoção justamente para propor marcas
mais robustas. Entender como a marca cai é o caminho para desenhar uma que resista.

### Notice (English)

This repository is for educational purposes only. It must not be used to remove
watermarks from third party content or to infringe copyright in any way. Removing
copyright management information without authorization may be unlawful (for example,
17 U.S.C. §1202 in the United States and Lei 9.610/98, art. 107, in Brazil). No third
party images are committed to this repository, and every accuracy figure reported here
comes from synthetic watermarks applied by the project itself. This is not legal advice.

## O que o projeto faz

Três perguntas, nesta ordem:

1. **Onde está a marca?** Detecção, que devolve uma máscara binária.
2. **O que tinha embaixo?** Limpeza: inversão da mistura alfa quando a marca é
   translúcida, inpainting quando ela é opaca.
3. **Quanto acertou?** A cor de cada pixel recuperado é comparada com o original
   guardado pela diferença de cor CIEDE2000, e o acerto é a fração de pixels abaixo do
   limiar de percepção.

Ferramentas: OpenCV, NumPy e scikit-image. Uma fase opcional usa aprendizado de máquina
clássico com scikit-learn. Nada de difusão, GAN ou rede que gera pixel.

## Estado

Fundação documental (M0). Ainda não há código. O plano completo, com fases, critérios de
aceite e referências, está em [.speckit/plans/current.md](.speckit/plans/current.md).

## Licença

Ainda sem licença definida. Até lá, todos os direitos ficam reservados ao autor.
