"use client";
import { useState } from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { DropdownMenu } from "radix-ui";
import { motion } from "framer-motion";
import {
  BookOpen,
  ChartNoAxesCombined,
  Check,
  ChevronDown,
  ChevronRight,
  CircleHelp,
  ClipboardCheck,
  GraduationCap,
  Layers,
  Menu,
  MessageCircleMore,
  Microscope,
  Presentation,
  Route,
  Shapes,
  Sparkles,
  X,
} from "lucide-react";
import { Button, ErrorMessage, Modal, Skeleton } from "@/components/ui";
import { describe } from "@/lib/api-client";
import { demo } from "@/lib/auth";
import { bootstrap, start } from "./services";
import type { Context, Plan, Screen, Report } from "./types";
import { Roadmap } from "./roadmap";
import { Tutor } from "./tutor";
import { Simulations } from "./simulations";
import { TeachBack, Reassessment } from "./checks";
import { ProgressReport } from "./progress";
import { LearningLibrary } from "./library";

const sections = {
  roadmap: ["Roadmap", Route, Roadmap],
  tutor: ["AI tutor", MessageCircleMore, Tutor],
  simulation: ["Simulations", Shapes, Simulations],
  "teach-back": ["Teach-back", Presentation, TeachBack],
  reassessment: ["Reassessment", ClipboardCheck, Reassessment],
  progress: ["My progress", ChartNoAxesCombined, ProgressReport],
} as const;
const labels = [
  "Multiple gaps",
  "Single gap",
  "Strong understanding",
  "Conflicting reasoning",
  "Insufficient evidence",
];

function Reports({ reports, id }: { reports: Report[]; id: string }) {
  if (!reports.length) return null;
  return (
    <DropdownMenu.Root>
      <DropdownMenu.Trigger className="switch" aria-label="Switch demo report">
        <Layers size={16} />
        Demo reports
        <ChevronDown size={14} />
      </DropdownMenu.Trigger>
      <DropdownMenu.Portal>
        <DropdownMenu.Content className="dropdown" align="end" sideOffset={8}>
          <DropdownMenu.Label className="eyebrow">
            Choose a diagnosis
          </DropdownMenu.Label>
          {reports.map((r, i) => (
            <DropdownMenu.Item asChild key={r.diagnosis_id}>
              <Link href={"/learn/roadmap?diagnosisId=" + r.diagnosis_id}>
                <div>
                  <b>{r.topic_name}</b>
                  <small>{labels[i]}</small>
                </div>
                {id === r.diagnosis_id && <Check size={17} />}
              </Link>
            </DropdownMenu.Item>
          ))}
        </DropdownMenu.Content>
      </DropdownMenu.Portal>
    </DropdownMenu.Root>
  );
}

function Logo() {
  return (
    <div className="brand">
      <span>
        <svg
          viewBox="0 0 36 36"
          width="32"
          height="32"
          fill="none"
          aria-hidden="true"
        >
          <path
            d="M10 11 18 7l9 6-1 11-9 5-8-6zM10 11l8 8 9-6M18 19l-1 10"
            stroke="white"
            strokeWidth="2.1"
            strokeLinejoin="round"
          />
          {[
            [10, 11],
            [18, 7],
            [27, 13],
            [26, 24],
            [17, 29],
            [9, 23],
            [18, 19],
          ].map(([x, y]) => (
            <circle
              key={x + "," + y}
              cx={x}
              cy={y}
              r="2.5"
              fill={x === 18 && y === 19 ? "#75ffe2" : "white"}
            />
          ))}
        </svg>
      </span>
      ConceptTrace <em>AI</em>
    </div>
  );
}

export function Workspace({ screen }: { screen: Screen }) {
  const params = useSearchParams(),
    router = useRouter(),
    cache = useQueryClient();
  const [open, setOpen] = useState(false);
  const boot = useQuery({
    queryKey: ["session"],
    queryFn: bootstrap,
    staleTime: Infinity,
    enabled: demo || !!params.get("diagnosisId"),
  });
  const id =
    params.get("diagnosisId") || boot.data?.reports[0]?.diagnosis_id || "";
  const key = ["plan", id];
  const query = useQuery({
    queryKey: key,
    queryFn: () => start(id),
    enabled: !!id,
    staleTime: 60000,
  });
  const plan = query.data;
  if (!demo && !id) return <LearningLibrary simulations={screen === "simulation"} />;
  if (boot.error || query.error || (boot.data && !id))
    return (
      <div className="centered stack">
        <Logo />
        <ErrorMessage>
          {boot.error || query.error
            ? describe(boot.error || query.error)
            : "Open your diagnosis report to start learning."}
        </ErrorMessage>
        <Button onClick={() => location.reload()}>Try again</Button>
        {!demo && <Link href="/diagnose">Start a new diagnosis</Link>}
        {demo && (
          <Button
            variant="outline"
            onClick={() => {
              localStorage.removeItem("ct.token");
              cache.clear();
              router.replace("/learn/roadmap");
              void boot.refetch();
            }}
          >
            Start a new guest session
          </Button>
        )}
      </div>
    );
  if (!boot.data || !plan) return <Skeleton />;
  const current = plan.lessons.find((l) => !l.done) ?? plan.lessons.at(-1)!;
  const lesson =
    plan.lessons.find((l) => l.id === params.get("lesson") && !l.locked) ??
    current;
  const href: Context["href"] = (to, l) =>
    "/learn/" +
    to +
    "?diagnosisId=" +
    encodeURIComponent(id) +
    (l ? "&lesson=" + l.id : "");
  const ctx: Context = {
    plan,
    lesson,
    provider: boot.data.provider,
    voice: boot.data.voice,
    href,
    go: (s, l) => router.push(href(s, l)),
    update: (p: Plan) => cache.setQueryData(key, p),
  };
  const [title, , Page] = sections[screen];
  return (
    <div className="shell">
      {open && (
        <button
          aria-label="Close navigation"
          className="shade"
          onClick={() => setOpen(false)}
        />
      )}
      <aside className={"sidebar " + (open ? "opened" : "")}>
        <div className="row between">
          {demo ? <Logo /> : <Link href="/"><Logo /></Link>}
          <button
            className="mobile"
            aria-label="Close menu"
            onClick={() => setOpen(false)}
          >
            <X />
          </button>
        </div>
        <nav>
          {!demo && <Link className="nav-item" href="/learn"><BookOpen size={19} />My learning</Link>}
          {(Object.keys(sections) as Screen[]).map((s) => {
            const [name, Icon] = sections[s];
            return (
              <div key={s}>
                {s === "roadmap" && (
                  <div className="eyebrow nav-group">Learning</div>
                )}
                {s === "teach-back" && (
                  <div className="eyebrow nav-group">Practice & review</div>
                )}
                <Link
                  href={href(s)}
                  aria-current={s === screen ? "page" : undefined}
                  className="nav-item"
                  onClick={() => setOpen(false)}
                >
                  <Icon size={19} />
                  {name}
                </Link>
              </div>
            );
          })}
        </nav>
        <div className="side-bottom">
          <Modal
            title="How learning works"
            trigger={
              <Button variant="ghost" className="help">
                <CircleHelp size={18} />
                Help & guidance
              </Button>
            }
          >
            <div className="stack mt-5">
              {[
                [
                  BookOpen,
                  "Follow the lessons on your roadmap. Ask the tutor or explore a simulation at any point.",
                ],
                [
                  Microscope,
                  "Explain your thinking in teach-back, then take a five-question reassessment.",
                ],
                [
                  Sparkles,
                  "Your progress is saved with this diagnosis. Reopen the roadmap from My learning in this session to continue.",
                ],
              ].map(([Icon, text], i) => {
                const Symbol = Icon as typeof BookOpen;
                return (
                  <div key={i} className="row muted">
                    <Symbol size={20} />
                    {String(text)}
                  </div>
                );
              })}
            </div>
          </Modal>
          <div className="profile row">
            <span className="avatar">
              <GraduationCap size={21} />
            </span>
            <div>
              <b>{demo ? "Guest learner" : "Learner"}</b>
              <small>
                {plan.report.level} · {plan.report.subject}
              </small>
            </div>
          </div>
        </div>
      </aside>
      <div className="workspace">
        <header>
          <div className="row">
            <button
              className="mobile"
              aria-label="Open menu"
              onClick={() => setOpen(true)}
            >
              <Menu size={22} />
            </button>
            <Link href={demo ? href("roadmap") : "/learn"} className="crumb">
              Learning space
            </Link>
            <ChevronRight className="crumb" size={15} />
            <b>{title}</b>
          </div>
          {demo ? <Reports reports={boot.data.reports} id={id} /> : (
            <Link href={"/diagnose/report?diagnosisId=" + encodeURIComponent(id)}>Diagnosis report</Link>
          )}
        </header>
        <motion.main
          key={id + screen + lesson.id}
          initial={{ opacity: 0.6, y: 4 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.18 }}
        >
          <Page {...ctx} />
        </motion.main>
      </div>
    </div>
  );
}
