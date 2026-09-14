---
dono: César
atualizado: 2026-09-14
---

# Log de decisões (cronológico)

<!-- Decisão tática = linha aqui. Decisão estrutural = ADR + linha aqui apontando. Mudança de NÍVEL do projeto = registrada aqui obrigatoriamente. -->

| Data | Decisão | Por quê | Ref |
|---|---|---|---|
| 2026-09-14 | Projeto criado no nível N2 | Estudo pessoal sério, sem dinheiro, PII ou produção; o plano por fases precisa de `plans/current.md` | — |
| 2026-09-14 | Repo público no GitHub, sem nenhuma imagem versionada | Escolha do César; as fotos de estudo têm direitos de terceiros | `.gitignore` |
| 2026-09-14 | "Adivinhar a cor" = cor original sob a marca, medida por ΔE2000 contra gabarito sintético | Escolha do César; sem gabarito não existe % de acerto | `plans/current.md` |
| 2026-09-14 | Mantido `tracking/decisions.md` mesmo no N2 | A skill novo-projeto exige registrar o nível aqui | — |
| 2026-09-14 | Aval total do plano; F0 a F6 implementadas | "aval completo dado pode seguir" | `plans/current.md` |
| 2026-09-14 | Elemento do top hat escala com a imagem (lado menor / 8) | Com 13 px contra um traço de 19 px, a resposta dentro da marca foi 2,7 níveis e o teste deu IoU 0 | `detect.py` |
| 2026-09-14 | Cor W candidata: branco, preto e mediana dos 10% mais claros | O plano previa só a última, que subestima W quando o alfa é baixo | `restore.py` |
| 2026-09-14 | Escolha automática olha também a razão de energia de borda | Marca branca opaca é invariante à inversão (pixel igual a W volta igual a W para qualquer alfa), então o alfa sozinho não denuncia opacidade | `restore.py` |
| 2026-09-14 | Busca de alfa refinada de 0,01 em 0,01 depois da grade de 0,05 | Na F6, alfa entre dois pontos da grade derrubava o acerto de 100% para 71 a 82%; e a F4 testava alfas em cima da grade, o que a deixava otimista | `restore.py`, `relatorios/f6.md` |
| 2026-09-14 | Alfa por várias imagens virou uniforme (mediana sobre a máscara) | O desvio de cada pixel em 5 a 20 imagens é ruidoso demais para valer sozinho | `restore.py` |
| 2026-09-14 | Cards alinhados pelo último bloco de conteúdo antes da mediana | Mediana sem alinhar marcou 60.205 px e 0% deles no rodapé | `detect.py` |
| 2026-09-14 | Floresta avaliada em dobras por foto | Cada foto com textura só é medida pela floresta que nunca a viu no treino | `scripts/f4_grid.py` |
| 2026-09-14 | Criminisi simplificado: termo de dados com gradiente de um Telea prévio, calculado uma vez | Custo; está documentado no código | `restore.py` |
| 2026-09-14 | Pasta `relatorios/` criada fora da estrutura prevista | Relatório com número entra no git; imagem e CSV bruto ficam em `outputs/` | — |
