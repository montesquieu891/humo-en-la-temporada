# Laboratorio de recuperación del motor

> **Sin validación científica independiente.** Son resultados de desarrollo, obtenidos por quien construyó el prototipo, con datos de 2012 a 2022. La auditoría independiente de Phase 1.3 sigue en **FAIL** y la de esta investigación no se hizo. No usar estas cifras como desempeño de HUMO.

Investigación aislada: no importa ni modifica producción más que para **medirla**. Empezar por [FINAL_RECOMMENDATION.md](FINAL_RECOMMENDATION.md).

| Documento | Contenido |
|---|---|
| [CURRENT_STATE_AUDIT.md](CURRENT_STATE_AUDIT.md) | Qué hay y qué falla |
| [PROBLEM_REFRAMING.md](PROBLEM_REFRAMING.md) | Qué pregunta conviene contestar |
| [RESEARCH_AND_BENCHMARKS.md](RESEARCH_AND_BENCHMARKS.md) · [DATA_SOURCE_ASSESSMENT.md](DATA_SOURCE_ASSESSMENT.md) | Antecedentes y fuentes |
| [EXPERIMENT_DESIGN.md](EXPERIMENT_DESIGN.md) · [EXPERIMENT_RESULTS.md](EXPERIMENT_RESULTS.md) | Diseño sellado y resultados |
| [ALGORITHM_COMPARISON.md](ALGORITHM_COMPARISON.md) | Algoritmos |
| [PROPOSED_ARCHITECTURE.md](PROPOSED_ARCHITECTURE.md) · [MIGRATION_PROPOSAL.md](MIGRATION_PROPOSAL.md) | Diseño y pasos |
| [SCIENTIFIC_VALIDATION_STRATEGY.md](SCIENTIFIC_VALIDATION_STRATEGY.md) | Validación y protocolo para la auditoría |

## Barrera de datos reservados

`lab/guard.py` corta la ejecución si entra algo posterior al 01/07/2023. **No correr estos scripts sobre el catálogo de HUMO:** la evaluación de los 64 eventos reservados corresponde a una instancia independiente.

## Reproducir

Desde esta carpeta, con las dependencias del proyecto más `scikit-learn` y `openpyxl`:

```bash
python lab/fetch.py                       # datos públicos, sin clave; reescribe data/MANIFEST.json (comparar con git diff)
python experiments/e1_detectability.py
python experiments/run_a0.py              # motor de producción, sin cambios
for f in A1_components A2_stdbscan A3_hdbscan A4_tracker A5_growing; do python experiments/e2_dev.py $f; done
python experiments/e2_test.py
python experiments/e3_recurrence.py
python experiments/e4_signal_meaning.py
python experiments/e5_area.py
python experiments/e6_s2_specificity.py   # unos 15 min, lee imágenes por red; se puede retomar
python experiments/e6_summary.py
python experiments/e8_s2_unreferenced.py  # muestra sin referencia, unos 15 min
#   (correr experiments/e8_summary.py después de freeze_and_replay.py)
python experiments/e7_mcd64a1.py          # se puede retomar
python experiments/e7_summary.py
python experiments/freeze_and_replay.py   # congela parámetros
python experiments/diag_missed.py         # posterior, no planificado
python experiments/posthoc_online_and_power.py
python experiments/e8_summary.py
python experiments/check_doc_numbers.py
python -m pytest tests -q
```

`data/` no se versiona (solo su manifiesto): los perímetros de Barberá et al. no tienen licencia explícita y no se redistribuyen. Por lo mismo, `results/e1_fires.csv` y `results/e5_pairs.csv` quedan solo en local.
