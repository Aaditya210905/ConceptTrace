import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { scaleLinear } from "d3";
import { Minus, Plus, RotateCcw } from "lucide-react";
import { Badge, Button, Card, ErrorMessage, MathText, Skeleton } from "@/components/ui";
import { config } from "./services";
import type { Context, Simulation } from "./types";

function Step({
  label,
  n,
  min,
  max,
  set,
}: {
  label: string;
  n: number;
  min: number;
  max: number;
  set: (n: number) => void;
}) {
  return (
    <div className="stepper">
      <span>{label}</span>
      <div className="row">
        <button
          disabled={n <= min}
          aria-label={"Decrease " + label}
          onClick={() => set(n - 1)}
        >
          <Minus size={13} />
        </button>
        <b>{n}</b>
        <button
          disabled={n >= max}
          aria-label={"Increase " + label}
          onClick={() => set(n + 1)}
        >
          <Plus size={13} />
        </button>
      </div>
    </div>
  );
}
function Fractions({ initial }: { initial: number[] }) {
  const [[a, b, c, d], set] = useState(initial);
  const symbol = a * d === c * b ? "=" : a * d > c * b ? ">" : "<";
  return (
    <div className="stack">
      <div className="fraction-result">
        <span>
          {a}/{b}
        </span>
        {symbol}
        <span>
          {c}/{d}
        </span>
      </div>
      {[
        [a, b],
        [c, d],
      ].map(([n, m], i) => {
        function change(num: number, den: number) {
          set(
            i
              ? [a, b, Math.min(num, den), den]
              : [Math.min(num, den), den, c, d],
          );
        }
        return (
          <div key={i}>
            <svg
              viewBox="0 0 400 50"
              role="img"
              aria-label={n + " shaded out of " + m + " equal parts"}
              className="bar"
            >
              {Array.from({ length: m }, (_, j) => (
                <rect
                  key={j}
                  x={(400 * j) / m + 1}
                  y="2"
                  width={400 / m - 2}
                  height="46"
                  rx="4"
                  fill={j < n ? (i ? "#13ac9b" : "#6251e5") : "#e8e9f4"}
                />
              ))}
            </svg>
            <div className="controls">
              <Step
                label="Numerator"
                n={n}
                min={0}
                max={m}
                set={(x) => change(x, m)}
              />
              <Step
                label="Denominator"
                n={m}
                min={1}
                max={24}
                set={(x) => change(n, x)}
              />
            </div>
          </div>
        );
      })}
      <div className="row wrap">
        <Button
          variant="soft"
          size="sm"
          disabled={b > 12}
          onClick={() => set([a, b, a * 2, b * 2])}
        >
          Show equivalent fractions
        </Button>
        <small>
          {symbol === "="
            ? "Both bars cover the same amount."
            : (symbol === ">" ? "Purple" : "Teal") +
              " covers more of the whole."}
        </small>
      </div>
    </div>
  );
}
function Balance({ initial }: { initial: number[] }) {
  const [[a, b, c], set] = useState(initial);
  const [wrong, setWrong] = useState(false);
  const [steps, history] = useState<string[]>([]);
  const left = (a === 1 ? "" : a) + "x" + (b ? " + " + b : "");
  const solved = a === 1 && !b && !wrong;
  function act(kind: string) {
    if (kind === "one") {
      setWrong(true);
      return;
    }
    const subtract = kind === "subtract";
    history([
      ...steps,
      left +
        " = " +
        c +
        " → " +
        (subtract ? "Subtract " + b : "Divide by " + a) +
        " on both sides",
    ]);
    set(subtract ? [a, 0, c - b] : [1, b / a, c / a]);
  }
  return (
    <div className="stack">
      <div className="fraction-result">
        <span>{wrong ? a + "x" : left}</span>
        {wrong ? "≠" : "="}
        <span>{c}</span>
      </div>
      <svg
        viewBox="0 0 400 145"
        className="bar"
        aria-label="Equation balance scale"
        role="img"
      >
        <path d="M175 139L200 71L225 139Z" fill="#b6b1ed" />
        <g transform={wrong ? "rotate(9 200 73)" : undefined}>
          <path
            stroke="#4438a8"
            strokeWidth="6"
            strokeLinecap="round"
            d="M65 73H335"
          />
          {[90, 310].map((x, i) => (
            <g key={x}>
              <path
                d={"M" + (x - 63) + " 65h126l-16 18h-94Z"}
                fill={i ? "#13ac9b" : "#6251e5"}
              />
              <rect
                x={x - 53}
                y="12"
                rx="8"
                width="106"
                height="50"
                fill={i ? "#cbf5ed" : "#dfdbff"}
              />
              <text
                x={x}
                y="45"
                textAnchor="middle"
                fill="#283056"
                fontWeight="600"
                fontSize="21"
              >
                {i ? c : wrong ? a + "x" : left}
              </text>
            </g>
          ))}
        </g>
        <circle cx="200" cy="73" r="9" fill="#4438a8" />
      </svg>
      {steps.map((s) => (
        <small key={s}>{s}</small>
      ))}
      {wrong ? (
        <>
          <ErrorMessage>
            Only the left side changed. The original solution no longer balances
            the scale.
          </ErrorMessage>
          <Button onClick={() => setWrong(false)}>Undo change</Button>
        </>
      ) : solved ? (
        <Badge>Balanced! x = {c}</Badge>
      ) : (
        <div className="row wrap">
          {!!b && (
            <Button size="sm" onClick={() => act("subtract")}>
              Subtract {b} from both sides
            </Button>
          )}
          {a !== 1 && (
            <Button size="sm" variant="soft" onClick={() => act("divide")}>
              Divide both sides by {a}
            </Button>
          )}
          {!!b && (
            <Button size="sm" variant="outline" onClick={() => act("one")}>
              Subtract {b} on left only
            </Button>
          )}
        </div>
      )}
    </div>
  );
}
const x = scaleLinear().domain([-5, 5]).range([60, 340]).clamp(true);
const y = scaleLinear().domain([-5, 5]).range([296, 16]).clamp(true);
function Slope({ initial }: { initial: number[] }) {
  const [coords, set] = useState(initial);
  const [a, b, c, d] = coords,
    run = c - a,
    rise = d - b;
  const slope =
    run === 0 ? "Undefined" : String(Number((rise / run).toFixed(3)));
  function update(i: number, u: number, v: number) {
    const next = coords.slice();
    next[i] = u;
    next[i + 1] = v;
    if (next[0] !== next[2] || next[1] !== next[3]) set(next);
  }
  return (
    <div className="stack">
      <div className="row wrap between">
        <Badge>Rise {rise}</Badge>
        <Badge>Run {run}</Badge>
        <b>Slope {slope}</b>
      </div>
      <svg
        viewBox="0 0 400 312"
        className="plane"
        aria-label="Drag the two points to change slope"
      >
        {x.ticks(10).map((t) => (
          <g key={t}>
            <path
              d={"M" + x(t) + " 16V296M60 " + y(t) + "H340"}
              stroke={t ? "#e1e1f0" : "#989bb7"}
            />
            {!!t && (
              <>
                <text x={x(t) - 3} y="170">
                  {t}
                </text>
                <text x="185" y={y(t) - 3}>
                  {t}
                </text>
              </>
            )}
          </g>
        ))}
        <path
          d={"M" + x(a) + " " + y(b) + "H" + x(c) + "V" + y(d)}
          fill="none"
          stroke="#13998c"
          strokeWidth="2"
          strokeDasharray="5 4"
        />
        <line
          x1={x(a)}
          y1={y(b)}
          x2={x(c)}
          y2={y(d)}
          stroke="#5a49e0"
          strokeWidth="3"
        />
        {[0, 2].map((i) => (
          <circle
            key={i}
            cx={x(coords[i])}
            cy={y(coords[i + 1])}
            r={10}
            fill={i ? "#0ca596" : "#5040d5"}
            stroke="white"
            strokeWidth="3"
            style={{ cursor: "grab", touchAction: "none" }}
            onPointerDown={(e) =>
              e.currentTarget.setPointerCapture(e.pointerId)
            }
            onPointerMove={(e) => {
              if (!e.currentTarget.hasPointerCapture(e.pointerId)) return;
              const p = new DOMPoint(e.clientX, e.clientY).matrixTransform(
                e.currentTarget.getScreenCTM()!.inverse(),
              );
              update(i, Math.round(x.invert(p.x)), Math.round(y.invert(p.y)));
            }}
          />
        ))}
      </svg>
      <small>
        Drag either point or adjust the coordinates. Slope = rise ÷ run.
      </small>
      <div className="controls">
        {coords.map((n, i) => (
          <Step
            key={i}
            label={["A · x", "A · y", "B · x", "B · y"][i]}
            n={n}
            min={-5}
            max={5}
            set={(v) =>
              i % 2
                ? update(i - 1, coords[i - 1], v)
                : update(i, v, coords[i + 1])
            }
          />
        ))}
      </div>
    </div>
  );
}
function Model({ data }: { data: Simulation }) {
  const [reset, refresh] = useState(0);
  if (data.template === "concept") {
    return (
      <div className="stack">
        {data.model && <Model data={data.model} />}
        <h3>Spot the misconception</h3>
        <p>How would you correct this claim?</p>
        <blockquote className="bubble">{data.trap}</blockquote>
        {reset >= 1 && <p><b>Hint</b> {data.hint}</p>}
        {reset >= 2 && <p><b>Key idea</b> {data.rule}</p>}
        {reset >= 3 && <MathText>{data.example}</MathText>}
        <Button variant="outline" onClick={() => refresh((reset + 1) % 4)}>
          {["Show hint", "Check my reasoning", "Show example", "Try again"][reset]}
        </Button>
      </div>
    );
  }
  const Component = { fractions: Fractions, algebra: Balance, slope: Slope }[
    data.template
  ];
  return (
    <div className="stack">
      <div className="row between">
        <h3>
          {
            {
              fractions: "Fraction visualizer",
              algebra: "Algebra balance",
              slope: "Slope explorer",
            }[data.template]
          }
        </h3>
        <Button size="sm" variant="ghost" onClick={() => refresh(reset + 1)}>
          <RotateCcw size={15} />
          Reset
        </Button>
      </div>
      <p className="muted">{data.hint}</p>
      <Component initial={data.values} key={reset} />
    </div>
  );
}
export function SimulationPanel({ concept }: { concept: string }) {
  const query = useQuery({
    queryKey: ["simulation", concept],
    queryFn: () => config(concept),
    staleTime: Infinity,
  });
  return query.data ? (
    <Model key={concept} data={query.data} />
  ) : query.error ? (
    <ErrorMessage>Simulation unavailable.</ErrorMessage>
  ) : (
    <Skeleton />
  );
}
// The public lab has no learner data. Keep it usable while the API starts up.
const models = [
  {
    id: "unit_fractions",
    name: "Fractions",
    data: {
      template: "fractions",
      values: [1, 6, 1, 8],
      hint: "Keep both bars the same length. Which one has larger pieces?",
    },
  },
  {
    id: "linear_equations",
    name: "Algebra",
    data: {
      template: "algebra",
      values: [2, 4, 10],
      hint: "Keep the scale balanced as you isolate x.",
    },
  },
  {
    id: "slope",
    name: "Slope",
    data: {
      template: "slope",
      values: [-2, -2, 1, 4],
      hint: "What happens when the two points have the same x-coordinate?",
    },
  },
] satisfies { id: string; name: string; data: Simulation }[];

export function SimulationLab({ context }: { context?: Context }) {
  const lessons = context?.plan.practice ? context.plan.lessons.filter(l => !l.locked) : [];
  const tabs = [...lessons.map(l => ({ id: l.concept, name: l.name })), ...models];
  const [selected, select] = useState(context?.lesson.concept ?? models[0].id);
  const preview = !context && models.find(model => model.id === selected);
  const active = tabs.some(({id}) => id === selected) ? selected
    : ["graphs", "rate_of_change"].includes(selected) ? "slope"
    : selected === "inverse_operations" ? "linear_equations" : "unit_fractions";
  const back = lessons.find(l => l.concept === selected) ?? context?.lesson;
  return (
    <div className="narrow stack">
      <h1>Simulation lab</h1>
      <div className="row wrap">
        {tabs.map(({ id, name }) => (
          <Button
            key={id}
            aria-pressed={id === active}
            variant={id === active ? "primary" : "outline"}
            onClick={() => select(id)}
          >
            {name}
          </Button>
        ))}
      </div>
      <Card>
        {preview ? <Model key={selected} data={preview.data} /> : <SimulationPanel concept={selected} />}
      </Card>
      {context && back && <Button variant="outline" onClick={() => context.go("tutor", back)}>
        Back to {back.name}
      </Button>}
    </div>
  );
}

export function Simulations(ctx: Context) {
  return <SimulationLab context={ctx} />;
}
