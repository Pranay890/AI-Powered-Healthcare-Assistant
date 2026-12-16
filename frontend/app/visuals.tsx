import { useId } from "react";
export function Doctor() {
  return (
    <svg
      className="doctor"
      viewBox="0 0 100 100"
      aria-label="Illustrated male clinician"
      role="img"
    >
      <rect width="100" height="100" fill="#b4e5df" />
      <path d="M10 102Q13 76 39 72H61Q87 76 90 102" fill="white" />
      <path d="M34 76L50 110L66 76" fill="#0b877e" />
      <path d="M39 61V77Q50 88 61 77V61" fill="#bc734f" />
      <g className="head">
        <path fill="#182c39" d="M23 44Q16 17 33 15Q45 -1 72 14Q84 21 77 46Z" />
        <path
          fill="#edac79"
          d="M26 43Q17 37 21 51Q22 56 28 55Q34 74 50 74Q66 74 72 55Q78 56 79 47Q79 38 74 43L69 27Q50 34 36 26Q28 31 26 43"
        />
        <path
          fill="#26313b"
          d="M26 42L30 49Q33 61 43 58Q50 55 57 58Q67 61 70 49L74 42Q73 74 50 75Q26 74 26 42"
        />
        <path d="M42 61Q50 69 58 61" fill="white" />
        <path
          d="M34 38Q38 35 44 38M56 38Q61 35 66 38"
          stroke="#26313b"
          strokeWidth="3"
          strokeLinecap="round"
          fill="none"
        />
        <g className="eyes" fill="#222b31">
          <ellipse cx="39" cy="45" rx="2.4" ry="3.7" />
          <ellipse cx="61" cy="45" rx="2.4" ry="3.7" />
        </g>
        <path
          d="M49 45L47 52L51 53"
          stroke="#cb8256"
          strokeWidth="2"
          fill="none"
        />
      </g>
      <path
        d="M37 72Q25 74 28 98M64 72Q76 74 72 92"
        fill="none"
        stroke="#304d5d"
        strokeWidth="3"
      />
      <circle cx="72" cy="92" r="5" fill="#355c6f" />
    </svg>
  );
}
export function Spark({ data }: { data: number[] }) {
  const id = useId();
  const max = Math.max(1, ...data),
    step = 144 / (data.length - 1);
  const points = data.map((n, i) => [i * step, 48 - (42 * n) / max]);
  const line = points
    .map(([x, y], i) =>
      i
        ? "C" +
          (x - step / 2) +
          "," +
          points[i - 1][1] +
          " " +
          (x - step / 2) +
          "," +
          y +
          " " +
          x +
          "," +
          y
        : "M0," + y,
    )
    .join(" ");
  return (
    <svg className="spark" aria-hidden="true" viewBox="-1 0 149 60">
      <defs>
        <linearGradient id={id} x1="0" y1="0" x2="0" y2="1">
          <stop stopColor="currentColor" stopOpacity=".25" />
          <stop offset="1" stopColor="currentColor" stopOpacity="0" />
        </linearGradient>
      </defs>
      <path d={line + " V60H0Z"} fill={"url(#" + id + ")"} />
      <path
        className="line"
        d={line}
        fill="none"
        stroke="currentColor"
        strokeWidth="2.4"
        strokeLinecap="round"
      />
    </svg>
  );
}
