import {
  BarChart,
  Bar,
  CartesianGrid,
  ResponsiveContainer,
  XAxis,
  YAxis,
  Tooltip,
} from "recharts";
import { ArrowRight, CheckCircle2 } from "lucide-react";
import { Badge, Button, Card, PromptText } from "@/components/ui";
import type { Context } from "./types";

export function ProgressReport({ plan, go }: Context) {
  const { result: r, report, teach, lessons } = plan;
  const gaps = plan.review.filter((q) => !q.correct && !q.corrected);
  const revisit =
    lessons.find((l) => gaps.some((q) => q.concept === l.concept)) ??
    lessons.find((l) => plan.remaining.includes(l.name)) ??
    lessons.find((l) => l.concept === plan.focus);
  const hasBase = !!report.total_questions;
  const change = r?.improvement;
  const chart = [
    ...(hasBase
      ? [{ name: "Initial", score: report.initial_score, fill: "#afa6fe" }]
      : []),
    ...(r
      ? [
          { name: "Independent", score: r.final, fill: "#5946dc" },
          { name: "With retries", score: r.assisted, fill: "#14a998" },
        ]
      : []),
  ];
  return (
    <div className="stack">
      <div className="row wrap between">
        <h1>{r && !plan.practice ? "Improvement report" : "My progress"}</h1>
        <Badge>{report.topic_name}</Badge>
      </div>
      <div className="metrics">
        {[
          ["Initial score", hasBase ? report.initial_score + "%" : "Unscored"],
          ["Independent score", r ? r.final + "%" : "In progress"],
          [
            plan.practice ? "Lessons" : "Change",
            plan.practice ? plan.completed + "/" + lessons.length : change == null ? "—" : (change > 0 ? "+" : "") + change + " pp",
          ],
          ["With retries", r ? r.assisted + "%" : "—"],
        ].map(([name, v]) => (
          <Card key={name}>
            <small>{name}</small>
            <strong>{v}</strong>
          </Card>
        ))}
      </div>
      <div className="road-grid">
        <div className="stack min-w-0">
          <Card className="stack">
            <h3>Assessment accuracy</h3>
            {!!chart.length && (
              <div className="chart">
                <ResponsiveContainer width="100%" height={235}>
                  <BarChart
                    data={chart}
                    margin={{ top: 8, right: 5, left: -17, bottom: 0 }}
                  >
                    <CartesianGrid vertical={false} strokeDasharray="3 5" />
                    <XAxis
                      dataKey="name"
                      axisLine={false}
                      tickLine={false}
                      fontSize={12}
                    />
                    <YAxis
                      domain={[0, 100]}
                      axisLine={false}
                      tickLine={false}
                      fontSize={12}
                    />
                    <Tooltip />
                    <Bar
                      dataKey="score"
                      radius={[8, 8, 0, 0]}
                      maxBarSize={70}
                    />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            )}
            <p className="muted">
              {hasBase
                ? report.correct_answers +
                  "/" +
                  report.total_questions +
                  " initial answers correct. "
                : "No initial evidence. "}
              {plan.correct}/{plan.answered} independent answers correct.{" "}
              {plan.practice && "Practice reuses diagnosis material. Scores are shown separately."}
              {r && !plan.practice &&
                hasBase &&
                "Change is measured in percentage points (pp), before retries."}
            </p>
          </Card>
          <Card className="stack">
            <h3>Concepts reviewed</h3>
            {lessons
              .filter((l) => l.done)
              .map((l) => (
                <div key={l.id} className="row">
                  <CheckCircle2 size={16} color="#12927d" />
                  {l.name}
                </div>
              ))}
            {!plan.completed && <small>No lessons completed yet.</small>}
            <h4>Misconceptions addressed</h4>
            {report.misconceptions.map((m) => (
              <p key={m.misconception}>
                {lessons.some((l) => l.done && l.concept === m.concept_id)
                  ? "Reviewed · "
                  : "To review · "}
                {m.misconception}
              </p>
            ))}
            {!report.misconceptions.length && (
              <small>No misconceptions flagged in the diagnosis.</small>
            )}
            <h4>Review after independent attempts</h4>
            <p>
              {plan.remaining.join(", ") ||
                (r ? "No missed questions." : "No missed questions so far.")}
            </p>
            {r && (
              <>
                <h4>Still difficult after hints</h4>
                <p>
                  {[...new Set(gaps.map((q) => q.name))].join(", ") ||
                    "No remaining missed items."}
                </p>
              </>
            )}
            {teach.evaluation && (
              <>
                <h4>{teach.evaluation.provider === "checklist" || teach.evaluation.score == null
                  ? "Teach-back · Ungraded self-review"
                  : "Teach-back estimate · " + teach.evaluation.score + "/100"}</h4>
                <p>{teach.evaluation.suggestion}</p>
              </>
            )}
          </Card>
          {r && (
            <Card className="stack">
              <h3>Review your answers</h3>
              {plan.review.map((q, i) => (
                <details className="review-row" key={i}>
                  <summary>
                    {i + 1}. {q.name} ·{" "}
                    {q.correct
                      ? "Correct"
                      : q.corrected
                        ? "Corrected with a hint"
                        : "Needs review"}
                  </summary>
                  <p><PromptText>{q.prompt}</PromptText></p>
                  <small>Your first answer</small>
                  <p><PromptText>{q.answer}</PromptText></p>
                  {!q.correct && (
                    <>
                      <small>Correct answer</small>
                      <p><PromptText>{q.correct_answer}</PromptText></p>
                    </>
                  )}
                  <div className="bubble">{q.explanation}</div>
                </details>
              ))}
            </Card>
          )}
        </div>
        <aside className="stack">
          <Card className="stack">
            <h3>Up next</h3>
            <p className="muted">
              {r?.recommendation ??
                "Continue where you left off. Your answers have been saved."}
            </p>
            <Button
              onClick={() =>
                r && plan.remaining.length
                  ? go("tutor", revisit)
                  : go(r ? "roadmap" : plan.stage)
              }
            >
              {r ? "Review lessons" : "Continue learning"}
              <ArrowRight size={16} />
            </Button>
          </Card>
          <Card className="stack">
            <h3>Learning activity</h3>
            {plan.timeline.map(({ title, time }, i) => (
              <div className="activity" key={i}>
                {title}
                <small>{new Date(time).toLocaleString()}</small>
              </div>
            ))}
          </Card>
        </aside>
      </div>
    </div>
  );
}
