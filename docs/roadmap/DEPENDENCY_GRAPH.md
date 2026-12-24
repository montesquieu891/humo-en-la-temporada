# Grafo de Dependencias — HUMO (`DEPENDENCY_GRAPH.md`)

```mermaid
flowchart TD
    P11["Phase 1.1: v1.1.0 Hardening (CONDITIONAL GO)"] --> P12["Phase 1.2: Independent Verification"]
    P12 --> P13["Phase 1.3: External Scientific Validation"]
    P13 --> P2["Phase 2: Atmospheric Intelligence"]
    P13 --> P3["Phase 3: Burn Assessment"]
    P13 --> P4["Phase 4: Territorial Intelligence"]

    P4 -. "Cobertura suelo / estáticos (feedback)" .-> P13
    P2 --> P5A["Phase 5A: Descriptive Risk & Recurrence"]
    P3 --> P5A
    P4 --> P5A
    P5A --> P5B["Phase 5B: Calibrated Predictive Risk"]

    P3 --> P6A["Phase 6A: Physical & Ecological Impact"]
    P4 --> P6A
    P2 -. "Exposición humo" .-> P6B["Phase 6B: Socioeconomic & Admin Impact"]
    P6A --> P6B

    P13 --> P7A["Phase 7A: Public Evidence Explorer (MVP)"]
    P2 --> P7B["Phase 7B: Full Multi-Domain Platform"]
    P3 --> P7B
    P4 --> P7B
    P5A --> P7B
    P6A --> P7B

    P7A --> P8["Phase 8: Professional Intelligence (B2B/Inst.)"]
    P4 --> P8
    P7B --> P9["Phase 9: Operational Readiness & Pilot"]
    P8 --> P9
```

---

## Matriz de Dependencias Críticas

| Fase | Dependencias bloqueantes (Hard) | Dependencias enriquecedoras (Soft) | Qué habilita aguas abajo |
|---|---|---|---|
| **Phase 1.2** | Phase 1.1 (`v1.1.0`) | — | Phase 1.3 |
| **Phase 1.3** | Phase 1.2 (Engineering + Scientific Gate) | Capas básicas de volcanes | Phases 2, 3, 4 y 7A |
| **Phase 2** | Phase 1.3 | Phase 4 (localidades/rutas) | Phases 5A, 6B, 7B |
| **Phase 3** | Phase 1.3 | Phase 4 (cobertura suelo/APN) | Phases 5A, 6A, 7B |
| **Phase 4** | Phase 1.3 | — | Phases 5A, 6A, 7B, 8 (y retroalimenta 1.x) |
| **Phase 5A / 5B** | Phases 2, 3, 4 (`5B` depende de `5A`) | Phase 6A | Phase 7B |
| **Phase 6A / 6B** | Phases 3, 4 (`6B` depende de `6A` + datos admin.) | Phase 2 | Phase 7B |
| **Phase 7A / 7B** | Phase 1.3 (`7A`); Phases 2, 3, 4, 5A, 6A (`7B`) | Phases 5B, 6B | Phases 8 y 9 |
| **Phase 8** | Phase 7A + Phase 4 + **Product Gate `C1/C2`** | Phases 2, 3, 5A | Phase 9 |
| **Phase 9** | Phase 7B (y Phase 8 si aplica) | — | Operación productiva |
