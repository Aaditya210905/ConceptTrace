import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  ArrowRight,
  Check,
  ChevronLeft,
  Lightbulb,
  LockKeyhole,
  Send,
  Sparkles,
} from "lucide-react";
import Link from "next/link";
import {
  Badge,
  Button,
  Card,
  ErrorMessage,
  MathText,
  Skeleton,
  Textarea,
} from "@/components/ui";
import { describe } from "@/lib/api-client";
import { ask, lessonContent, post } from "./services";
import { useLearning } from "./store";
import { AiToggle, Dictate, Listen } from "./voice";
import { SimulationPanel } from "./simulations";
import type { Context, LessonContent, Plan } from "./types";
const modes = {
  simple: "Explain simply",
  analogy: "Give an analogy",
  example: "Worked example",
  visual: "Show visualization",
  steps: "Step by step",
  question: "Ask me a question",
  hint: "Give me a hint",
  check: "Check my understanding",
};
function Chat({ ctx, content }: { ctx: Context; content: LessonContent }) {
  const { lesson, voice, provider } = ctx;
  const [text, set] = useState("");
  const ai = useLearning((s) => s.ai);
  const cache = useQueryClient();
  const send = useMutation({
    mutationFn: ({ message, mode }: { message: string; mode: string }) =>
      ask(lesson.id, message, mode, ai),
    onSuccess: (reply) => {
      set("");
      cache.setQueryData(["lesson", lesson.id], {
        ...content,
        messages: [...content.messages, reply],
      });
    },
  });
  const [expanded, expand] = useState(false);
  return (
    <Card className="chat stack">
      <h3 className="row">
        <Sparkles size={18} />
        AI tutor
      </h3>
      <AiToggle provider={provider} />
      {!content.messages.length && (
        <div className="bubble">
          Let’s explore {lesson.name.toLowerCase()} together. What would you
          like to try?
        </div>
      )}
      {content.messages.length > 1 && (
        <Button variant="ghost" size="sm" onClick={() => expand(!expanded)}>
          {expanded ? "Hide earlier messages" : "Show earlier messages"}
        </Button>
      )}
      {(expanded ? content.messages : content.messages.slice(-1)).map(
        (m, i) => (
          <div key={i} className="stack">
            <div className="question-bubble">{m.question}</div>
            <div className="bubble">
              <MathText>{m.reply}</MathText>
              <div className="row between">
                <small>
                  {m.provider === "notes" ? "Lesson notes" : m.provider}
                </small>
                <Listen text={m.reply} />
              </div>
              <small>{m.sources.join(" · ")}</small>
              {m.next_action === "visual" && (
                <Button
                  size="sm"
                  variant="soft"
                  onClick={() =>
                    document
                      .getElementById("model")
                      ?.scrollIntoView({ behavior: "smooth" })
                  }
                >
                  Explore the model
                </Button>
              )}
            </div>
          </div>
        ),
      )}
      {send.isPending && (
        <small role="status">Checking the lesson notes…</small>
      )}
      {send.error && <ErrorMessage>{describe(send.error)}</ErrorMessage>}
      <div className="row wrap chips">
        {Object.entries(modes).map(([mode, label]) => (
          <button
            key={mode}
            disabled={send.isPending}
            onClick={() => {
              send.mutate({ message: text.trim() || label, mode });
              if (mode === "visual")
                document
                  .getElementById("model")
                  ?.scrollIntoView({ behavior: "smooth" });
            }}
          >
            {label}
          </button>
        ))}
      </div>
      <form
        className="composer"
        onSubmit={(e) => {
          e.preventDefault();
          if (text.trim() && !send.isPending)
            send.mutate({ message: text.trim(), mode: "auto" });
        }}
      >
        <Textarea
          rows={3}
          maxLength={1000}
          placeholder="Ask about this lesson…"
          aria-label="Ask the tutor"
          value={text}
          onChange={(e) => set(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter" && !e.shiftKey) {
              e.preventDefault();
              e.currentTarget.form?.requestSubmit();
            }
          }}
        />
        <div className="row between">
          <Dictate
            key={content.messages.length}
            value={text}
            change={set}
            available={voice}
          />
          <Button
            size="icon"
            disabled={!text.trim() || send.isPending}
            aria-label="Send question"
          >
            <Send size={16} />
          </Button>
        </div>
      </form>
      {!ai && (
        <small>
          Using the lesson notes. Enable AI for personalized replies.
        </small>
      )}
    </Card>
  );
}
export function Tutor(ctx: Context) {
  const { plan, lesson, go, href, update } = ctx;
  const q = useQuery({
    queryKey: ["lesson", lesson.id],
    queryFn: () => lessonContent(lesson.id),
  });
  const finish = useMutation({
    mutationFn: () => post<Plan>("lesson/" + lesson.id + "/complete"),
    onSuccess: (p) => {
      update(p);
      go(
        p.stage,
        p.lessons.find((l) => !l.done),
      );
    },
  });
  if (q.error) return <ErrorMessage>{describe(q.error)}</ErrorMessage>;
  if (!q.data) return <Skeleton />;
  const content = q.data;
  return (
    <div className="stack">
      <Link className="back row" href={href("roadmap")}>
        <ChevronLeft size={16} />
        {plan.report.topic_name}
      </Link>
      <div className="row wrap chips">
        {plan.lessons.map((l, i) => (
          <button
            key={l.id}
            className={l.id === lesson.id ? "selected" : ""}
            disabled={l.locked}
            onClick={() => go("tutor", l)}
          >
            {l.done ? (
              <Check size={13} />
            ) : l.locked ? (
              <LockKeyhole size={13} />
            ) : (
              i + 1
            )}
            {l.name}
          </button>
        ))}
      </div>
      <div className="tutor-grid">
        <div className="stack min-w-0">
          <Card className="stack content">
            <div className="row between">
              <Badge>Lesson {plan.lessons.indexOf(lesson) + 1}</Badge>
              <Listen text={content.rule + " " + content.example} />
            </div>
            <h2>{lesson.name}</h2>
            <MathText>{content.rule}</MathText>
            <div className="bubble">
              <h4 className="row">
                <Lightbulb size={16} />
                Worked example
              </h4>
              <MathText>{content.example}</MathText>
            </div>
          </Card>
          <Card id="model">
            <SimulationPanel concept={lesson.concept} />
          </Card>
          {finish.error && (
            <ErrorMessage>{describe(finish.error)}</ErrorMessage>
          )}
          <Button disabled={finish.isPending} onClick={() => finish.mutate()}>
            {lesson.done ? "Continue learning" : "Complete lesson"}
            <ArrowRight size={17} />
          </Button>
        </div>
        <Chat ctx={ctx} content={content} />
      </div>
    </div>
  );
}
