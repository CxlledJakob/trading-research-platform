export function asMoney(value: string | null): string {
  if (value === null) {
    return "–";
  }
  const number = Number(value);
  return Number.isFinite(number) ? number.toFixed(2) : value;
}

export function asScore(value: string | null): string {
  if (value === null) {
    return "–";
  }
  const number = Number(value);
  return Number.isFinite(number) ? number.toFixed(4) : value;
}

export function asPercent(value: string | null): string {
  if (value === null) {
    return "–";
  }
  const number = Number(value);
  return Number.isFinite(number) ? `${(number * 100).toFixed(2)} %` : value;
}

export function day(value: string): string {
  return new Date(value).toLocaleDateString("de-DE", { timeZone: "UTC" });
}
