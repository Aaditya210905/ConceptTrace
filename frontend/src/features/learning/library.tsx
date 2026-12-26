"use client";

import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { ArrowRight, BookOpen, Shapes } from "lucide-react";
import { Button, Card, ErrorMessage, Skeleton } from "@/components/ui";
import { request } from "@/features/diagnosis/services/diagnosis";
import { SimulationLab } from "./simulations";

type Summary = { diagnosis_id: string; topic_name: string; created_at: string };

function RecentReports() {
  const recent = useQuery({
    queryKey: ["recent-reports"],
    queryFn: () => request<Summary[]>("reports"),
    staleTime: 0,
  });
  if (recent.error) return (
    <ErrorMessage>
      Could not load your reports. <button onClick={() => recent.refetch()}>Try again</button>
    </ErrorMessage>
  );
  if (!recent.data) return <Skeleton />;
  if (recent.data.length === 0) return (
    <Card className="stack">
      <BookOpen className="text-violet-600" />
      <h2>Start your first learning path</h2>
      <p>A short diagnosis unlocks a personal roadmap, tutor, teach-back and reassessment. Your reports will appear here in this browser session.</p>
      <Link className="library-action row" href="/diagnose">Start diagnosis <ArrowRight size={16}/></Link>
    </Card>
  );
  return (
    <section className="stack">
      <h2>Recent diagnoses</h2>
      {recent.data.map(({ diagnosis_id, topic_name, created_at }) => (
        <Card key={diagnosis_id}>
          <div className="row between">
            <div className="report-name">
              <h3>{topic_name}</h3>
              <small>{new Date(created_at).toLocaleString()}</small>
            </div>
            <Link className="library-action" href={"/diagnose/report?diagnosisId=" + diagnosis_id}>View report</Link>
            <Button asChild><Link href={"/learn/roadmap?diagnosisId=" + diagnosis_id}>Open roadmap <ArrowRight size={16} /></Link></Button>
          </div>
        </Card>
      ))}
    </section>
  );
}

export function LearningLibrary({ simulations = false }: { simulations?: boolean }) {
  return (
    <>
      <header>
        <Link href="/" className="row"><BookOpen size={20} className="text-violet-600" /><b>ConceptTrace AI</b></Link>
        {simulations ? <Link href="/learn">My learning</Link> : <Link href="/diagnose">New diagnosis</Link>}
      </header>
      <main className="library stack">
        {simulations ? <SimulationLab /> : (
          <>
            <h1>My learning</h1>
            <p className="muted">Open a roadmap to resume your lessons, practice or review your progress.</p>
            <RecentReports />
            <Card className="stack">
              <h2 className="row"><Shapes size={23} className="text-violet-600" />Simulation lab</h2>
              <p>Compare fractions, balance an equation or change the slope of a line. You can explore these activities before starting a diagnosis.</p>
              <Link className="library-action row" href="/learn/simulation">Explore simulations <ArrowRight size={16} /></Link>
            </Card>
          </>
        )}
      </main>
    </>
  );
}
