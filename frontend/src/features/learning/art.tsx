function sector(start: number, end: number) {
  const point = (v: number) => [105 * Math.cos(v), 105 * Math.sin(v)].join(" ");
  return (
    "M0 0 L" +
    point(start) +
    " A105 105 0 " +
    (end - start > Math.PI ? 1 : 0) +
    " 1 " +
    point(end) +
    "Z"
  );
}
function Pie({
  x,
  y,
  colors,
  cut,
}: {
  x: number;
  y: number;
  colors: string[];
  cut: boolean;
}) {
  const a = -2.8,
    b = -1.23;
  return (
    <g transform={"translate(" + x + " " + y + ") scale(1 .57)"}>
      {Array.from({ length: 31 }, (_, i) => (
        <path
          key={i}
          transform={"translate(0 " + (30 - i) + ")"}
          d={cut ? sector(a, b) : sector(b, a + Math.PI * 2)}
          fill={colors[0]}
        />
      ))}
      <path
        d={cut ? sector(a, b) : sector(b, a + Math.PI * 2)}
        fill={colors[1]}
        stroke={colors[2]}
        strokeWidth="2"
      />
      {!cut &&
        [b + Math.PI / 2, b + Math.PI].map((t) => (
          <path
            key={t}
            d={"M0 0L" + 105 * Math.cos(t) + " " + 105 * Math.sin(t)}
            stroke={colors[2]}
            strokeWidth="3"
          />
        ))}
    </g>
  );
}
export function Illustration({ topic }: { topic: string }) {
  return (
    <svg className="art" viewBox="0 0 410 215" aria-hidden="true">
      <defs>
        <linearGradient id="face" x2="1" y2="1">
          <stop stopColor="#aca1ff" />
          <stop offset="1" stopColor="#7260f1" />
        </linearGradient>
        <linearGradient id="edge">
          <stop stopColor="#7365ec" />
          <stop offset=".48" stopColor="#4435b9" />
          <stop offset="1" stopColor="#6651de" />
        </linearGradient>
        <linearGradient id="mint" x2="1" y2="1">
          <stop stopColor="#aef7e4" />
          <stop offset="1" stopColor="#3fcab7" />
        </linearGradient>
        <filter id="blur" x="-50%" y="-100%" width="200%" height="300%">
          <feGaussianBlur stdDeviation="9" />
        </filter>
        <pattern id="dots" width="17" height="17" patternUnits="userSpaceOnUse">
          <circle cx="1.5" cy="1.5" r="1.2" fill="#9a8be8" opacity=".29" />
        </pattern>
      </defs>
      <rect width="410" height="215" fill="url(#dots)" />
      <ellipse
        cx="229"
        cy="177"
        rx="106"
        ry="16"
        fill="#6752cf"
        opacity=".22"
        filter="url(#blur)"
      />
      <ellipse
        cx="218"
        cy="115"
        rx="176"
        ry="58"
        transform="rotate(-15 218 115)"
        fill="none"
        stroke="#9280f0"
        strokeDasharray="5 6"
        strokeWidth="1.5"
      />
      {topic === "fraction_comparison" ? (
        <>
          <Pie
            x={232}
            y={110}
            cut={false}
            colors={["url(#edge)", "url(#face)", "#dcd6ff"]}
          />
          <Pie
            x={211}
            y={79}
            cut
            colors={["#15998d", "url(#mint)", "#bdffed"]}
          />
          <g
            transform="translate(83 54) rotate(-12)"
            fill="#6354c9"
            textAnchor="middle"
            fontSize="24"
            fontWeight="600"
            fontFamily="Georgia"
            fontStyle="italic"
          >
            <text>1</text>
            <path d="M-12 6H12" stroke="#6354c9" strokeWidth="2" />
            <text y="29">4</text>
          </g>
          <g
            transform="translate(364 141) rotate(12)"
            fill="#6354c9"
            textAnchor="middle"
            fontSize="24"
            fontWeight="600"
            fontFamily="Georgia"
            fontStyle="italic"
          >
            <text>3</text>
            <path d="M-12 6H12" stroke="#6354c9" strokeWidth="2" />
            <text y="29">4</text>
          </g>
        </>
      ) : topic === "slope" ? (
        <g strokeWidth="6" strokeLinecap="round">
          <path d="M118 45V165H330" stroke="#9382f6" fill="none" />
          <path d="M130 154L317 43" stroke="#5444ca" />
          <path
            d="M156 139H290V60"
            stroke="#15998d"
            strokeDasharray="6 7"
            fill="none"
          />
          {[
            [156, 139],
            [290, 60],
          ].map(([x, y]) => (
            <circle
              key={x}
              cx={x}
              cy={y}
              r={11}
              fill="#6451de"
              stroke="white"
            />
          ))}
        </g>
      ) : (
        <g transform="rotate(-8 215 100)">
          <rect
            x="84"
            y="52"
            width="262"
            height="110"
            rx="18"
            fill="url(#edge)"
          />
          <rect
            x="84"
            y="42"
            width="262"
            height="110"
            rx="18"
            fill="url(#face)"
          />
          <text
            x="215"
            y="110"
            textAnchor="middle"
            fill="white"
            fontSize="39"
            fontWeight="600"
          >
            {topic === "linear_equations" ? "2x + 4 = 10" : "● → ● → ★"}
          </text>
        </g>
      )}
      {[
        [105, 150, 10],
        [314, 34, 12],
        [53, 109, 5],
        [353, 75, 6],
        [163, 189, 5],
      ].map(([x, y, s], i) => (
        <path
          key={x}
          transform={"translate(" + x + " " + y + ") scale(" + s / 10 + ")"}
          d="M0 -12Q1 -1 10 0Q1 1 0 12Q-1 1 -10 0Q-1 -1 0 -12"
          fill={i % 2 ? "#5e4edc" : "#18b8a6"}
        />
      ))}
    </svg>
  );
}
