"""Alocação global: grafo bipartido + otimização. Espec. §12.2, §13.

"A IA deve fornecer sinais semânticos, mas o algoritmo de alocação deve permanecer
determinístico" (§12). Implementação do algoritmo Hungarian (Jonker-Volgenant clássico,
O(n³)) em Python puro, com expansão de capacidade: um professor com capacidade 2 aparece
como duas colunas independentes na matriz.

O resultado global pode diferir do melhor match individual — é exatamente o ponto do §13.
"""

from __future__ import annotations

from dataclasses import dataclass

from ..models.common import AssignmentState
from ..models.match import AllocationPlan, Assignment

_INFINITY = float("inf")


@dataclass(frozen=True)
class AllocationInput:
    """Matriz de scores (0–1) do par (grupo, professor) + capacidade por professor."""

    group_ids: list[str]
    professor_ids: list[str]
    scores: dict[tuple[str, str], float]
    capacity: dict[str, int]
    min_score: float = 0.15

    def score_of(self, group_id: str, professor_id: str) -> float:
        return self.scores.get((group_id, professor_id), 0.0)


def hungarian(cost: list[list[float]]) -> list[int]:
    """Atribuição de custo mínimo. `cost` é retangular (linhas ≤ colunas).

    Retorna, para cada linha, o índice da coluna atribuída (-1 se nenhuma).
    """
    rows = len(cost)
    if rows == 0:
        return []
    cols = len(cost[0])
    if cols == 0:
        return [-1] * rows
    if cols < rows:
        raise ValueError("hungarian() requer colunas >= linhas")

    # potenciais e casamento (1-indexado internamente, padrão do algoritmo)
    u = [0.0] * (rows + 1)
    v = [0.0] * (cols + 1)
    match_col = [0] * (cols + 1)  # coluna -> linha
    way = [0] * (cols + 1)

    for row in range(1, rows + 1):
        match_col[0] = row
        free_col = 0
        min_values = [_INFINITY] * (cols + 1)
        used = [False] * (cols + 1)
        while True:
            used[free_col] = True
            current_row = match_col[free_col]
            delta = _INFINITY
            next_col = 0
            for col in range(1, cols + 1):
                if used[col]:
                    continue
                candidate = cost[current_row - 1][col - 1] - u[current_row] - v[col]
                if candidate < min_values[col]:
                    min_values[col] = candidate
                    way[col] = free_col
                if min_values[col] < delta:
                    delta = min_values[col]
                    next_col = col
            if delta == _INFINITY:
                break
            for col in range(cols + 1):
                if used[col]:
                    u[match_col[col]] += delta
                    v[col] -= delta
                else:
                    min_values[col] -= delta
            free_col = next_col
            if match_col[free_col] == 0:
                break
        while free_col:
            previous = way[free_col]
            match_col[free_col] = match_col[previous]
            free_col = previous

    assignment = [-1] * rows
    for col in range(1, cols + 1):
        row = match_col[col]
        if 1 <= row <= rows:
            assignment[row - 1] = col - 1
    return assignment


def solve_allocation(data: AllocationInput, approved_by: str | None = None) -> AllocationPlan:
    """Resolve a alocação global maximizando o score total.

    Conversão maximização → minimização: `cost = 1 - score`. Pares abaixo de `min_score`
    recebem custo proibitivo, então só são usados se não houver alternativa — e, quando
    usados, o grupo é devolvido como `unassigned` em vez de forçar um match ruim.
    """
    if not data.group_ids:
        return AllocationPlan(metrics={"groups": 0, "reason": "no_groups"})

    # Expansão de capacidade: cada vaga é uma coluna (§13).
    slots: list[str] = []
    for professor_id in data.professor_ids:
        slots.extend([professor_id] * max(0, data.capacity.get(professor_id, 0)))

    if not slots:
        return AllocationPlan(
            unassigned_groups=list(data.group_ids),
            metrics={"groups": len(data.group_ids), "slots": 0, "reason": "no_capacity"},
        )

    forbidden_cost = 10.0
    # Colunas fantasma garantem matriz com colunas >= linhas quando faltam vagas.
    padding = max(0, len(data.group_ids) - len(slots))
    columns = slots + [""] * padding

    cost: list[list[float]] = []
    for group_id in data.group_ids:
        row: list[float] = []
        for professor_id in columns:
            if not professor_id:
                row.append(forbidden_cost)
                continue
            score = data.score_of(group_id, professor_id)
            row.append(1.0 - score if score >= data.min_score else forbidden_cost)
        cost.append(row)

    assignment = hungarian(cost)

    assignments: list[Assignment] = []
    unassigned: list[str] = []
    total = 0.0
    for index, group_id in enumerate(data.group_ids):
        column = assignment[index]
        professor_id = columns[column] if 0 <= column < len(columns) else ""
        score = data.score_of(group_id, professor_id) if professor_id else 0.0
        if not professor_id or score < data.min_score:
            unassigned.append(group_id)
            continue
        total += score
        assignments.append(
            Assignment(
                group_id=group_id,
                professor_id=professor_id,
                # Plano global nunca sai aprovado: exige revisão humana (§39).
                state=AssignmentState.REVIEW_REQUIRED,
                score=round(score, 4),
                approved_by=None,
                justification=(
                    f"Alocação global (score {score:.3f}) proposta pelo otimizador "
                    f"{'hungarian-capacity-expanded'}; aguardando aprovação."
                ),
            )
        )

    used_by_professor: dict[str, int] = {}
    for item in assignments:
        used_by_professor[item.professor_id] = used_by_professor.get(item.professor_id, 0) + 1

    return AllocationPlan(
        assignments=assignments,
        unassigned_groups=unassigned,
        total_score=round(total, 4),
        metrics={
            "groups": len(data.group_ids),
            "slots": len(slots),
            "assigned": len(assignments),
            "unassigned": len(unassigned),
            "avg_score": round(total / len(assignments), 4) if assignments else 0.0,
            "load_per_professor": used_by_professor,
            "requested_by": approved_by,
        },
    )


def greedy_allocation(data: AllocationInput) -> AllocationPlan:
    """Baseline guloso para comparação com o ótimo (§58: comparar contra baseline)."""
    remaining = {pid: max(0, data.capacity.get(pid, 0)) for pid in data.professor_ids}
    pairs = sorted(
        (
            (score, group_id, professor_id)
            for (group_id, professor_id), score in data.scores.items()
            if score >= data.min_score
        ),
        reverse=True,
    )
    assigned: dict[str, Assignment] = {}
    total = 0.0
    for score, group_id, professor_id in pairs:
        if group_id in assigned or remaining.get(professor_id, 0) <= 0:
            continue
        remaining[professor_id] -= 1
        total += score
        assigned[group_id] = Assignment(
            group_id=group_id,
            professor_id=professor_id,
            state=AssignmentState.REVIEW_REQUIRED,
            score=round(score, 4),
            justification=f"Alocação gulosa (baseline), score {score:.3f}.",
        )
    return AllocationPlan(
        assignments=list(assigned.values()),
        unassigned_groups=[g for g in data.group_ids if g not in assigned],
        total_score=round(total, 4),
        algorithm="greedy-baseline",
        metrics={"assigned": len(assigned), "groups": len(data.group_ids)},
    )
