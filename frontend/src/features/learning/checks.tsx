import { useState } from "react";
import { useMutation } from "@tanstack/react-query";
import {
  ArrowRight,
  CheckCircle2,
  GraduationCap,
  LockKeyhole,
} from "lucide-react";
import {
  Badge,
  Button,
  Card,
  ErrorMessage,
  MathText,
  PromptText,
  Progress,
  Textarea,
} from "@/components/ui";
import { describe } from "@/lib/api-client";
import { post } from "./services";
import { Dictate, Listen } from "./voice";
import type { Context, Plan } from "./types";
function Locked({ ctx }: { ctx: Context }) {
  const { plan, go } = ctx;
  return (
    <Card className="narrow stack">
      <LockKeyhole />
      <h2>One step at a time</h2>
      <p>
        {plan.stage === "tutor"
          ? "Complete the lessons on your roadmap to unlock teach-back."
          : "Teach the concept back to unlock reassessment."}
      </p>
      <Button onClick={() => go(plan.stage)}>
        Continue learning
        <ArrowRight size={17} />
      </Button>
    </Card>
  );
}
export function TeachBack(ctx: Context) {
  const { plan, provider, voice, update, go } = ctx;
  const [text, set] = useState("");
  const { evaluation: ev, prompt, challenge } = plan.teach;
  const submit = useMutation({
    mutationFn: async (ai: boolean) => {
      await post("teachback/start", { plan_id: plan.id });
      return post<Plan>("teachback/evaluate", {
        plan_id: plan.id,
        stage: challenge ? "challenge" : "explain",
        text,
        use_ai: ai,
      });
    },
    onSuccess: (p) => {
      set("");
      update(p);
    },
  });
  if (plan.stage === "tutor") return <Locked ctx={ctx} />;
  const question = challenge ?? prompt;
  return (
    <div className="narrow stack">
      <h1>Teach-back</h1>
      {ev ? (
        <Card className="stack">
          {ev.provider === "checklist" || ev.score == null ? (
            <>
              <h2>Compare your explanation</h2>
              <small>{ev.ai_unavailable && "AI review was unavailable. "}This self-review is ungraded. Compare your reasoning with the lesson before you practice.</small>
              {ev.reference && <div className="bubble"><b>Key idea</b><MathText>{ev.reference}</MathText></div>}
              {ev.responses?.map((answer, i) => (
                <div key={i}><h4>{i ? "Your response to the claim" : "Your explanation"}</h4><p>{answer}</p></div>
              ))}
              {ev.criteria?.map(item => (
                <label className="row" key={item}><input type="checkbox" />{item}</label>
              ))}
            </>
          ) : (
          <>
          <div className="row between">
            <h2>AI estimate</h2>
            <Badge>{ev.score}/100</Badge>
          </div>
          <Progress value={ev.score} />
          <small>Estimated from correctness (40%), completeness (25%), correcting a misconception (20%) and transfer (15%). {ev.provider}</small>
          <h3>What you explained</h3>
          {ev.explained.length ? (
            ev.explained.map((s) => (
              <p className="row" key={s}>
                <CheckCircle2 size={17} color="#12927d" />
                {s}
              </p>
            ))
          ) : (
            <p>More detail would help.</p>
          )}
          {!!ev.missing.length && (
            <>
              <h3>What to add</h3>
              {ev.missing.map((s) => (
                <p key={s}>{s}</p>
              ))}
            </>
          )}
          {ev.misconception && (
            <div className="bubble">
              <h4>Check this idea</h4>
              {ev.misconception}
            </div>
          )}
          </>
          )}
          <h3>Try this next</h3>
          <MathText>{ev.suggestion}</MathText>
          <Button onClick={() => go(plan.result ? "progress" : "reassessment")}>
            {plan.result ? "View report" : "Continue to reassessment"}
            <ArrowRight size={17} />
          </Button>
        </Card>
      ) : (
        <Card className="stack">
          <div className="row between">
            <Badge>
              {challenge
                ? "2 of 2 · Correct a mistake"
                : "1 of 2 · Explain the idea"}
            </Badge>
            <Listen text={question} />
          </div>
          <h2 className="row">
            <GraduationCap />
            You’re the teacher
          </h2>
          <div className="bubble">
            <MathText>{question}</MathText>
          </div>
          <Textarea
            rows={6}
            aria-label="Your explanation"
            maxLength={1600}
            placeholder="Explain it in your own words…"
            value={text}
            onChange={(e) => set(e.target.value)}
          />
          <div className="row between">
            {challenge && provider !== "off" && (
              <small>AI review shares both explanations. Leave out personal details.</small>
            )}
            <Dictate
              key={question}
              available={voice}
              value={text}
              change={set}
            />
          </div>
          {submit.error && (
            <ErrorMessage>{describe(submit.error)}</ErrorMessage>
          )}
          {challenge && provider !== "off" && (
            <Button
              disabled={text.trim().length < 3 || submit.isPending}
              onClick={() => submit.mutate(true)}
            >
              Review with AI
              <ArrowRight size={17} />
            </Button>
          )}
          {challenge && <small>The checklist lets you compare your answers with the lesson without a score.</small>}
          <Button
            variant={challenge && provider !== "off" ? "outline" : "primary"}
            disabled={text.trim().length < 3 || submit.isPending}
            onClick={() => submit.mutate(false)}
          >
            {submit.isPending
              ? "Checking…"
              : challenge
                ? "Review with checklist"
                : "Send explanation"}
            <ArrowRight size={17} />
          </Button>
        </Card>
      )}
    </div>
  );
}
export function Reassessment(ctx: Context) {
  const { plan, go, update } = ctx;
  const q = plan.question;
  const [choice, set] = useState<number | null>(null);
  const submit = useMutation({
    mutationFn: () =>
      q
        ? post<Plan>("assessment/answer", {
            plan_id: plan.id,
            question_id: q.id,
            choice,
          })
        : post<Plan>("assessment/start", { plan_id: plan.id }),
    onSuccess: (p) => {
      set(null);
      update(p);
      if (p.result) go("progress");
    },
  });
  if (!plan.teach.evaluation) return <Locked ctx={ctx} />;
  if (plan.result)
    return (
      <Card className="narrow stack">
        <h2>Reassessment complete</h2>
        <Button onClick={() => go("progress")}>View report</Button>
      </Card>
    );
  return (
    <div className="narrow stack">
      <h1>Reassessment</h1>
      <Card className="stack">
        {q ? (
          <>
            <div className="row between">
              <Badge>{q.retry ? "Hinted retry" : "Independent attempt"}</Badge>
              <b>
                Question {q.number} of {q.total}
              </b>
            </div>
            <Progress value={(plan.answered * 100) / q.total} />
            <h2><PromptText>{q.prompt}</PromptText></h2>
            {q.hint && (
              <div className="bubble">
                <b>Hint</b>
                <MathText>{q.hint}</MathText>
                <small>Your first score is already recorded.</small>
              </div>
            )}
            {q.options.map((option, i) => (
              <button
                key={option}
                aria-pressed={choice === i}
                className="answer row"
                onClick={() => set(i)}
              >
                <span>{String.fromCharCode(65 + i)}</span>
                <PromptText>{option}</PromptText>
              </button>
            ))}
          </>
        ) : (
          <>
            <h2>{plan.practice ? "Review five practice questions" : "Try five fresh questions"}</h2>
            {plan.practice && <p>These checks revisit ideas and questions from your diagnosis.</p>}
            <p className="muted">
              Work independently first. Then revisit missed questions once with
              a hint. Your report will keep the two results separate.
            </p>
          </>
        )}
        {submit.error && <ErrorMessage>{describe(submit.error)}</ErrorMessage>}
        <Button
          disabled={submit.isPending || (!!q && choice === null)}
          onClick={() => submit.mutate()}
        >
          {q ? "Submit answer" : "Start reassessment"}
          <ArrowRight size={17} />
        </Button>
        <Button variant="ghost" onClick={() => go("progress")}>
          Save and view progress
        </Button>
      </Card>
    </div>
  );
}
