import Link from "next/link";
import {
  ArrowRight,
  BookOpen,
  Check,
  ChevronRight,
  Clock3,
  Flag,
  Lightbulb,
  LockKeyhole,
  Play,
  Sparkles,
  Target,
} from "lucide-react";
import { Badge, Button, Card, Progress } from "@/components/ui";
import type { Context, Report } from "./types";
import { Illustration } from "./art";

function focus(r: Report) {
  if (!r.total_questions)
    return "Let’s establish your starting point and explore how a line changes.";
  if (!r.weak_concepts.length)
    return "You’re ready to put your skills to work on a new challenge.";
  if (r.topic_id === "linear_equations")
    return "Use a balance to understand why every operation needs to happen on both sides.";
  if (r.weak_concepts.length === 1)
    return "Explore why a smaller denominator can mean a larger share.";
  return "Learn how the size of each part helps you compare fractions with confidence.";
}
export function Roadmap({ plan, href }: Context) {
  const { report: r, lessons, completed } = plan;
  const percent = Math.round((100 * completed) / lessons.length);
  const total = lessons.reduce((sum, l) => sum + l.minutes, 0);
  return (
    <div className="stack page">
      <section className="hero">
        <div className="hero-copy">
          <div className="hero-kicker row">
            <span>
              <Sparkles size={15} />
              Personalized roadmap
            </span>
          </div>
          <h1>{r.topic_name}</h1>
          <p>{focus(r)}</p>
          <div className="row stats">
            <span>
              <BookOpen />
              {lessons.length} lesson{lessons.length === 1 ? "" : "s"}
            </span>
            <span>
              <Clock3 />~{total} min
            </span>
            <span>
              <Flag />
              {r.level}
            </span>
          </div>
        </div>
        <Illustration topic={r.topic_id} />
      </section>
      <div className="road-grid">
        <section>
          <div className="row between path-title">
            <h2>Learning path</h2>
            <span className="muted">
              {completed} of {lessons.length} complete
            </span>
          </div>
          <div className="path">
            {lessons.map((l, i) => {
              const active = !l.locked && !l.done;
              return (
                <div
                  key={l.id}
                  className={
                    "node " + (active ? "active" : l.done ? "done" : "")
                  }
                >
                  <div className="dot">
                    {l.done ? <Check size={17} /> : i + 1}
                  </div>
                  <Card className="lesson-row">
                    <div className="lesson-text">
                      <div className="row meta">
                        <span>Lesson {i + 1}</span>
                        <span>·</span>
                        <span>
                          <Clock3 size={13} />
                          {l.minutes} min
                        </span>
                      </div>
                      <h3>{l.name}</h3>
                      <p>{l.goal}</p>
                      {active && (
                        <Button asChild>
                          <Link href={href("tutor", l)}>
                            <Play size={15} fill="currentColor" />
                            Start lesson
                          </Link>
                        </Button>
                      )}
                    </div>
                    {l.locked ? (
                      <LockKeyhole
                        aria-label="Locked"
                        size={18}
                        className="locked"
                      />
                    ) : l.done ? (
                      <Button variant="ghost" asChild>
                        <Link href={href("tutor", l)}>
                          Review
                          <ChevronRight size={15} />
                        </Link>
                      </Button>
                    ) : (
                      <Badge>Up next</Badge>
                    )}
                  </Card>
                </div>
              );
            })}
          </div>
          {completed === lessons.length && (
            <Button asChild className="mt-5">
              <Link href={href(plan.stage)}>
                {plan.result
                  ? "View report"
                  : plan.teach.evaluation
                    ? "Continue to reassessment"
                    : "Continue to teach-back"}
                <ArrowRight size={17} />
              </Link>
            </Button>
          )}
        </section>
        <aside className="stack insight">
          <Card>
            <h3 className="row">
              <Target size={19} />
              Your progress
            </h3>
            <div className="row between progress-num">
              <strong>{percent}%</strong>
              <span className="muted">Lessons complete</span>
            </div>
            <Progress value={percent} />
            <div className="row mt-4 muted">
              <Clock3 size={15} />
              {completed === lessons.length
                ? "All lessons reviewed"
                : "~" +
                  lessons
                    .filter((l) => !l.done)
                    .reduce((sum, l) => sum + l.minutes, 0) +
                  " min remaining"}
            </div>
          </Card>
          <Card>
            <h3 className="row">
              <Lightbulb size={19} />
              Diagnosis insights
            </h3>
            <div className="row between score">
              <span>Initial score</span>
              <b>{r.total_questions ? r.initial_score + "%" : "Unscored"}</b>
            </div>
            <p className="muted">
              {r.misconceptions[0]?.recommended_intervention || focus(r)}
            </p>
            {!!r.weak_concepts.length && (
              <>
                <h4>Focus areas</h4>
                <ul className="focus-list">
                  {r.weak_concepts.map((w) => (
                    <li key={w.concept_id}>{w.concept_name}</li>
                  ))}
                </ul>
              </>
            )}
          </Card>
        </aside>
      </div>
    </div>
  );
}
