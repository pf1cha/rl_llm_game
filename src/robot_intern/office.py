import json
from collections import deque
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OFFICE = json.loads((ROOT / "configs" / "office.json").read_text(encoding="utf-8"))


def footprint(item):
    x, y = item["position"]
    width, depth = item.get("size", [1, 1])
    if (
        any(type(value) is not int for value in (x, y, width, depth))
        or width < 1
        or depth < 1
    ):
        raise ValueError(f"Invalid furniture footprint: {item}")
    return {(x + dx, y + dy) for dx in range(width) for dy in range(depth)}


BLOCKED = set()
for item in OFFICE["furniture"]:
    cells = footprint(item)
    if any(not (0 <= x < OFFICE["size"] and 0 <= y < OFFICE["size"]) for x, y in cells):
        raise ValueError(f"Furniture extends outside the office: {item['label']}")
    if BLOCKED & cells:
        raise ValueError(f"Overlapping furniture: {item['label']}")
    BLOCKED.update(cells)
MOVES = ((0, -1), (1, 0), (0, 1), (-1, 0))


def walkable(point):
    return (
        0 <= point[0] < OFFICE["size"]
        and 0 <= point[1] < OFFICE["size"]
        and tuple(point) not in BLOCKED
    )


def route(start, goal):
    start, goal = tuple(start), tuple(goal)
    queue = deque([(start, [])])
    visited = {start}
    while queue:
        point, actions = queue.popleft()
        if point == goal:
            return actions
        for action, (dx, dy) in enumerate(MOVES):
            nxt = (point[0] + dx, point[1] + dy)
            if walkable(nxt) and nxt not in visited:
                visited.add(nxt)
                queue.append((nxt, actions + [action]))
    return None


def distance(start, goal):
    result = route(start, goal)
    return len(result) if result is not None else 10_000


for point in [
    OFFICE["start"],
    OFFICE["charger"],
    *OFFICE["services"].values(),
    *OFFICE["desks"],
    *OFFICE["spill_sites"],
]:
    if not walkable(point) or route(OFFICE["start"], point) is None:
        raise ValueError(f"Unreachable office service point: {point}")
