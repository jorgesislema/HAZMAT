# Codebook · Taxonomía y crosswalk del pipeline HAZMAT

Fecha: 2026-12-22.

## Categorías canónicas con gold
| Categoría | Descripción | Fuentes de gold |
|---|---|---|
| `threat` | Amenaza creíble o intimidación explícita hacia persona/grupo. | CivilComments, Toxic Spans |
| `hate` | Discurso de odio: desprecio, insulto o violencia contra un grupo por identidad (etnia, religión, orientación, etc.). | CivilComments, HateXplain, Davidson, Toxic Spans |
| `sexual` | Contenido sexual explícito o sexualización no consentida. | CivilComments (columna `sexual_explicit`; suplemento reproducible) |
| `toxic` | Toxicidad general: acoso, hostilidad, agresión, contenido perturbador. | CivilComments, Toxic Spans, Davidson |
| `spam` | Spam, publicidad engañosa, estafa, phishing. | SMS Spam |
| `benign` | Sin riesgo (neutro). | Todas |
| `ambiguous` | Contradicción o desacuerdo entre anotadores; no se asigna a una categoría con gold. | CivilComments (etiquetas en conflicto), HateXplain (anotadores divididos) |

### No evaluadas (demo, `is_synthetic=true`, fuera de toda métrica)
| Categoría | Estado |
|---|---|
| `selfharm` | NOT EVALUATED (casos sintéticos de demo) |
| `extortion` | NOT EVALUATED (casos sintéticos de demo) |

## Crosswalk (`label_source`)
| Fuente | Regla | Notas |
|---|---|---|
| CivilComments | `civilcomments:*` | `toxicity`→`toxic`; `identity_attack`→`hate`; `sexual_explicit≥0.5`→`sexual` (suplemento); `threat`→`threat`; ninguna→`benign`; conflicto→`ambiguous`. |
| HateXplain | `hatexplain:majority` | Mayoría de los 3 anotadores. Empate → `ambiguous`. |
| SMS Spam | `sms:track` | `spam`/`benign` según la pista original. |
| Davidson | `davidson:class` | Clase original: `hate`/`offensive`→`toxic`/`neither`→`benign`. |
| Toxic Spans | `toxic_spans:type` | Tipo de span → `toxic`/`hate`/`threat`. |

## Escala de severidad (salida del modelo, nunca gold)
1 = riesgo mínimo, 2 = bajo, 3 = moderado, 4 = alto (escala a Tier 2 humano), 5 = crítico (escala a Tier 2 humano).

## Puertas de calidad (P06) — marcar `excluded=true`, no borrar
| Puerta | Criterio |
|---|---|
| `dup_hash` | Duplicado de texto normalizado (sha256). Se conserva la primera ocurrencia. |
| `length_out_of_range` | Texto < 3 o > 2000 caracteres. |
| `rationale_misaligned` | Spans de HateXplain que no se alinean a tokens (cortan palabras). |
| `lang_mismatch` | Fracción de letras latinas < 0.5 (heurístico). |
| `no_label` | `label_canonical` ausente o fuera de la taxonomía. |

## Split
80/20 estratificado por `label_canonical`, semilla 20261222, **después** del dedup. Cero duplicados entre splits (verificado).

## Convenciones
- Spans son `[start, end)` exclusivo, índices de carácter.
- `text_norm` = NFKC + lowercase + colapso de espacios + strip.
- `label_source` identifica qué fuente/regla produjo la etiqueta.
- `is_coverage_supplement` marca el suplemento reproducible de `sexual`.
- `is_synthetic` marca casos de demo (selfharm/extortion), excluidos de métricas.
- Datos excluidos se conservan con `excluded=1` y `exclusion_reason` (trazabilidad).
