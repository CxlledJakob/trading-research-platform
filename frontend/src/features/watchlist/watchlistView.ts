const DASH = "—";

export function formatAmount(value: string | null): string {
  return formatDecimal(value, null);
}

export function formatRounded(value: string | null, digits: number): string {
  return formatDecimal(value, digits);
}

export function formatMoney(value: string | null, currency: string, digits = 2): string {
  const shown = formatRounded(value, digits);
  if (shown === DASH) {
    return shown;
  }
  return `${shown}\u00a0${currencyMark(currency)}`;
}

function currencyMark(code: string): string {
  if (code === "EUR") {
    return "€";
  }
  if (code === "USD") {
    return "$";
  }
  if (code === "GBP") {
    return "£";
  }
  return code;
}

export function formatChange(value: string | null): string {
  const percent = value === null ? null : percentWithTwoDigits(value);
  if (percent === null) {
    return DASH;
  }
  const negative = percent.startsWith("-");
  const body = negative ? percent.slice(1) : percent;
  const [whole, fraction] = body.split(".");
  const grouped = whole.replace(/\B(?=(\d{3})+(?!\d))/g, ".");
  const text = `${grouped},${fraction}`;
  if (negative) {
    return `-${text} %`;
  }
  if (whole === "0" && fraction === "00") {
    return `${text} %`;
  }
  return `+${text} %`;
}

export function formatMove(value: string | null): string {
  const text = formatChange(value);
  if (text === DASH) {
    return text;
  }
  return text.replace(/^[+-]/, "");
}

export function changeDirection(value: string | null): "up" | "down" | "flat" {
  if (value === null || value === "0" || Number(value) === 0) {
    return "flat";
  }
  return value.startsWith("-") ? "down" : "up";
}

export function sideDirection(value: string | null): "up" | "down" | "flat" | null {
  if (value === "1") {
    return "up";
  }
  if (value === "-1") {
    return "down";
  }
  if (value === "0") {
    return "flat";
  }
  return null;
}

export function trendDirection(value: string | null): "up" | "down" | "flat" | null {
  if (value === "up") {
    return "up";
  }
  if (value === "down") {
    return "down";
  }
  if (value === "sideways") {
    return "flat";
  }
  return null;
}

export function rsiPosition(value: string | null): number | null {
  if (value === null || !/^\d+(\.\d+)?$/.test(value)) {
    return null;
  }
  const number = Number(value);
  if (!Number.isFinite(number)) {
    return null;
  }
  return Math.min(100, Math.max(0, number));
}

export function formatSide(value: string | null): string {
  if (value === "1") {
    return "darüber";
  }
  if (value === "-1") {
    return "darunter";
  }
  if (value === "0") {
    return "gleich";
  }
  return DASH;
}

export function formatTrend(value: string | null): string {
  if (value === "up") {
    return "Aufwärts";
  }
  if (value === "down") {
    return "Abwärts";
  }
  if (value === "sideways") {
    return "Seitwärts";
  }
  return DASH;
}

function formatDecimal(value: string | null, digits: number | null): string {
  if (value === null) {
    return DASH;
  }
  const negative = value.startsWith("-");
  const body = negative ? value.slice(1) : value;
  if (!/^\d+(\.\d+)?$/.test(body)) {
    return DASH;
  }
  const [whole, fraction = ""] = body.split(".");
  const rounded = digits === null ? null : roundToDigits(whole, fraction, digits);
  const shownWhole = rounded === null ? whole : rounded.whole;
  const shownFraction = rounded === null ? fraction : rounded.fraction;
  const grouped = shownWhole.replace(/\B(?=(\d{3})+(?!\d))/g, ".");
  const shown = shownFraction ? `${grouped},${shownFraction}` : grouped;
  return negative && shown !== "0" && !/^0(,0+)?$/.test(shown) ? `-${shown}` : shown;
}

function roundToDigits(
  whole: string,
  fraction: string,
  digits: number,
): { whole: string; fraction: string } {
  const combined = `${whole}${fraction}`.replace(/^0+(?=\d)/, "") || "0";
  const shift = digits - fraction.length;
  const rounded = shift >= 0 ? multiply(combined, shift) : roundOff(combined, -shift);
  const text = rounded.toString().padStart(digits + 1, "0");
  return {
    whole: digits === 0 ? text : text.slice(0, -digits),
    fraction: digits === 0 ? "" : text.slice(-digits),
  };
}

function percentWithTwoDigits(ratio: string): string | null {
  const negative = ratio.startsWith("-");
  const body = negative ? ratio.slice(1) : ratio;
  if (!/^\d+(\.\d+)?$/.test(body)) {
    return null;
  }
  const [whole, fraction = ""] = body.split(".");
  const digits = `${whole}${fraction}`.replace(/^0+(?=\d)/, "") || "0";
  const shift = 4 - fraction.length;
  const rounded = shift >= 0 ? multiply(digits, shift) : roundOff(digits, -shift);
  const text = rounded.toString().padStart(3, "0");
  const shown = `${text.slice(0, -2)}.${text.slice(-2)}`;
  return negative && rounded !== 0n ? `-${shown}` : shown;
}

function multiply(digits: string, places: number): bigint {
  return BigInt(digits) * 10n ** BigInt(places);
}

function roundOff(digits: string, places: number): bigint {
  if (digits.length <= places) {
    const first = digits[0] ?? "0";
    return first >= "5" && digits.length === places ? 1n : 0n;
  }
  const head = digits.slice(0, digits.length - places);
  const next = digits[digits.length - places] ?? "0";
  const value = BigInt(head);
  return next >= "5" ? value + 1n : value;
}
