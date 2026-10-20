/** Charts over one finished search. The score is already oriented: higher is better. */

export type VisualPoint = {
  candidate: number;
  values: Record<string, number | string | boolean>;
  score: number;
  valid: boolean;
  error: string | null;
};

export type HeatCell = {
  score: number | null;
  valid: boolean;
  candidate: number | null;
  count: number;
};

export type RankRow = {
  value: string;
  label: string;
  score: number | null;
  valid: boolean;
  candidate: number | null;
};

export const PAGE_SIZE = 25;

export function variedNames(points: readonly VisualPoint[]): string[] {
  const names = new Set<string>();
  for (const point of points) {
    for (const name of Object.keys(point.values)) {
      names.add(name);
    }
  }
  return [...names].filter((name) => {
    const seen = new Set(points.map((point) => valueKey(point.values[name])));
    return seen.size > 1;
  });
}

export function ranking(points: readonly VisualPoint[], name: string): RankRow[] {
  const groups = groupBy(points, (point) => valueKey(point.values[name]));
  return [...groups.keys()].sort(compareValues).map((value) => {
    const cell = best(groups.get(value) ?? []);
    return {
      value,
      label: valueLabel(value),
      score: cell.score,
      valid: cell.valid,
      candidate: cell.candidate,
    };
  });
}

export function heatmap(
  points: readonly VisualPoint[],
  xName: string,
  yName: string,
): { xValues: string[]; yValues: string[]; cells: HeatCell[][] } {
  const xValues = unique(points, xName).sort(compareValues);
  const yValues = unique(points, yName).sort(compareValues);
  const cells = yValues.map((y) =>
    xValues.map((x) =>
      best(
        points.filter(
          (point) => valueKey(point.values[xName]) === x && valueKey(point.values[yName]) === y,
        ),
      ),
    ),
  );
  return { xValues, yValues, cells };
}

export function pageCount(count: number): number {
  return Math.max(1, Math.ceil(count / PAGE_SIZE));
}

export function pageOf(points: readonly VisualPoint[], page: number): VisualPoint[] {
  const start = (Math.min(Math.max(page, 1), pageCount(points.length)) - 1) * PAGE_SIZE;
  return points.slice(start, start + PAGE_SIZE);
}

export function valueLabel(value: string): string {
  if (value === "true") {
    return "Ja";
  }
  if (value === "false") {
    return "Nein";
  }
  return value;
}

function unique(points: readonly VisualPoint[], name: string): string[] {
  return [...new Set(points.map((point) => valueKey(point.values[name])))];
}

function groupBy<T>(items: readonly T[], key: (item: T) => string): Map<string, T[]> {
  const groups = new Map<string, T[]>();
  for (const item of items) {
    const name = key(item);
    const group = groups.get(name);
    if (group) {
      group.push(item);
    } else {
      groups.set(name, [item]);
    }
  }
  return groups;
}

function best(group: readonly VisualPoint[]): Omit<RankRow, "value" | "label"> & { count: number } {
  if (group.length === 0) {
    return { score: null, valid: false, candidate: null, count: 0 };
  }
  const valid = group.filter((point) => point.valid).sort(byScore);
  const chosen = (valid[0] ?? [...group].sort(byScore)[0]) as VisualPoint;
  return {
    score: chosen.score,
    valid: chosen.valid,
    candidate: chosen.candidate,
    count: group.length,
  };
}

function byScore(left: VisualPoint, right: VisualPoint): number {
  return right.score - left.score || left.candidate - right.candidate;
}

function valueKey(value: number | string | boolean | undefined): string {
  if (typeof value === "boolean") {
    return value ? "true" : "false";
  }
  return String(value);
}

function compareValues(left: string, right: string): number {
  const leftNumber = Number(left);
  const rightNumber = Number(right);
  if (Number.isFinite(leftNumber) && Number.isFinite(rightNumber) && left !== "" && right !== "") {
    return leftNumber - rightNumber;
  }
  return left.localeCompare(right, "de");
}
