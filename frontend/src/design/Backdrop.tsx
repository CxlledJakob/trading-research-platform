const PERIOD = 1440;
const HEIGHT = 900;
const STEP = 12;
const LINES = 9;

function contour(index: number): string {
  const base = 120 + index * 52;
  const shift = index * 0.55;
  const points: string[] = [];
  for (let x = 0; x <= PERIOD * 2; x += STEP) {
    const phase = (x / PERIOD) * Math.PI * 2;
    const y =
      base +
      Math.sin(phase + shift) * 46 +
      Math.sin(phase * 2 + shift * 1.7) * 22 +
      Math.sin(phase * 3 - shift) * 9;
    points.push(`${x === 0 ? "M" : "L"}${x} ${y.toFixed(1)}`);
  }
  return points.join(" ");
}

const PATHS = Array.from({ length: LINES }, (_, index) => contour(index));

export function Backdrop() {
  return (
    <div className="backdrop" aria-hidden="true">
      <svg
        className="backdrop-lines"
        viewBox={`0 0 ${PERIOD * 2} ${HEIGHT}`}
        preserveAspectRatio="none"
      >
        <defs>
          <linearGradient
            id="backdrop-stroke"
            gradientUnits="userSpaceOnUse"
            x1="0"
            x2={PERIOD}
            y1="0"
            y2="0"
            spreadMethod="repeat"
          >
            <stop offset="0" stopColor="var(--primary)" />
            <stop offset="0.5" stopColor="var(--secondary)" />
            <stop offset="1" stopColor="var(--primary)" />
          </linearGradient>
        </defs>
        {PATHS.map((d, index) => (
          <path
            key={index}
            d={d}
            fill="none"
            stroke="url(#backdrop-stroke)"
            strokeWidth={index === 3 ? 1.6 : 1}
            strokeOpacity={1 - index * 0.08}
            vectorEffect="non-scaling-stroke"
          />
        ))}
      </svg>
    </div>
  );
}
