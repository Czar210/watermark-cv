> metodo: 1.1 | nivel: N2 | vault: C:\Users\cesar\Documents\GitHub\vault (caminho canônico em ~/.claude/metodo-config.md)

# CLAUDE.md — watermark-cv

> Leia antes de qualquer ação. O modelo completo do método está em `COMO-FUNCIONA.md` (nesta pasta) e detalhado em `vault/geral/metodo/`. **Teto deste arquivo: ~200 linhas** — o que é transversal migra pro vault e vira link.

## 1. O que é

Projeto de estudo do César em visão computacional clássica: detectar marca d'água visível,
removê-la por inversão da mistura alfa ou por inpainting, e medir contra gabarito sintético
quantos por cento da cor original embaixo da marca foram recuperados. Sem modelo generativo.
Não mexe com dinheiro, PII nem produção; o dano possível é jurídico e de reputação, porque o
repo é público e o tema é remoção de marca, e as regras da seção 4 existem por isso.

## 2. Stack canônica (source of truth)

| Camada | Tecnologia | Observação |
|---|---|---|
| Linguagem | Python 3.12 | instalado na máquina: 3.12.10 |
| Visão | OpenCV (`opencv-python-headless`), NumPy | inpaint, morfologia, template matching |
| Cor e métrica | scikit-image | `rgb2lab`, `deltaE_ciede2000`, SSIM |
| ML clássico (opcional) | scikit-learn | só nas fases F2c e F5 |
| Gráfico | matplotlib | |
| Teste | pytest | |

Mudança de stack = ADR + Aval total (A2).

## 3. Como rodar

```
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
pytest
python scripts/f4_grid.py        # grade sintética: relatorios/f4.md
python scripts/f5_calibrate.py   # depois da F4: relatorios/f5.md
python scripts/f6_robust.py      # relatorios/f6.md
python scripts/run_real.py       # fotos de data/raw/, saída só em outputs/real/
```

Fotos de estudo moram em `data/raw/`, que fica fora do git. A grade da F4 roda duas vezes
com a mesma semente e dá o mesmo hash nos CSVs; toda mudança em `restore.py` ou `detect.py`
invalida os relatórios e pede rodar F4, F5 e F6 de novo.

## 4. Regras duras do projeto

1. Nenhuma imagem entra no git. O `.gitignore` barra `data/`, `outputs/` e toda extensão
   de imagem. Antes de todo push, `git ls-files` não pode listar imagem.
2. Notebook só entra no git sem saída, porque a saída embute a imagem em base64.
3. Nenhum modelo generativo: nada de difusão, GAN, autoencoder, LaMa ou peso pré-treinado
   que gere pixel. ML clássico só entra depois do baseline heurístico.
4. Todo % de acerto publicado vem de gabarito sintético com semente fixa. Em foto real não
   se reporta acerto medido; o número previsto da F5 sai rotulado como previsto.
5. Nenhuma saída limpa de imagem de terceiros sai da máquina: nem no README, nem em issue,
   nem em artefato.

## 5. Autonomia neste projeto

Padrão do método (`vault/geral/metodo/autonomia.md`), com ajustes:
- **A2 adicional neste projeto:** mudar o `.gitignore`; adicionar arquivo binário ao git; escolher licença; push.
- **A0 liberado neste projeto:** rodar experimento e gravar em `outputs/`; ajustar parâmetro de experimento.

## 6. Ponteiros pro vault

- Contexto: `vault/projetos/watermark-cv/`
- APIs externas usadas: nenhuma
- Padrões aplicados: nenhum ainda

## 7. Fluxo obrigatório

1. Ler `.speckit/plans/current.md` (no N2 não existe `bugfixes.md`; bloqueador fica na seção de bloqueadores do `current.md`).
2. Implementation Plan com `[NEW]/[MODIFY]/[DELETE]` + critérios de aceite. Classificar A0/A1/A2.
3. A2 → aguardar **"Aval total"**. Ambiguidade = bloqueador.
4. Executar atômico; confirmar tudo contra o disco.
5. Testar conforme o nível.
6. Atualizar `.speckit/` + `tracking/diario.md`.

### NUNCA
- Declarar "concluído" sem evidência de teste rodando.
- Referenciar arquivo hipotético — ler o disco.
- Adicionar feature/refactor não solicitado.
- `git push` sem autorização explícita.
- Duplicar no repo o que já existe no vault.
