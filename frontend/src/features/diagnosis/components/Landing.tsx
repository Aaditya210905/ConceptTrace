"use client"
import Link from "next/link"
import { useEffect, useState } from "react"
import { request } from "../services/diagnosis"
import type { Subject } from "../types"
import { ArrowRight, GitFork, ScanSearch, Route, Clock3 } from "lucide-react"
import Shell from "./Shell"

const steps = [
  [ScanSearch, "Find the gap", "Share your reasoning. Follow-up questions and a concept map reveal which skills need attention."],
  [Route, "Learn with a tutor", "Follow your personal roadmap, explore a simulation or ask the AI tutor for a worked example."],
  [GitFork, "Check your progress", "Teach the idea back, correct a misconception and compare your first attempts with hinted retries."],
] as const

export default function Landing(){
  const [limit,setLimit] = useState<number>()
  useEffect(()=>{
    request<Subject[]>("subjects").then(subjects=>{
      setLimit(subjects.find(s=>s.id==="custom")?.max_questions)
    }).catch(()=>setLimit(undefined))
  },[])
  return <Shell home>
    <main className="hero">
      <div className="pitch">
        <div className="eyebrow"><i/> Adaptive learning</div>
        <h1>Find the gap.<br/><em>Learn what’s next.</em></h1>
        <p>Start with a short quiz on any topic. Get a personalized roadmap, learn with your AI tutor and test your understanding.</p>
        <div className="actions"><Link className="primary" href="/diagnose">Start diagnosis <ArrowRight size={18}/></Link>
          <Link className="outline" href="/learn">My learning</Link>
        </div>
        <div className="muted"><Clock3 size={15}/> {limit ? `Up to ${limit} questions` : "Adaptive quiz"} <b>·</b> No sign-up needed</div>
      </div>
      <section className="illustration" aria-label="Learning tools">
        <div className="sample">
          <span className="eyebrow">Your learning space</span>
          <h2>Pick up where you left off</h2>
          <p>Reopen a diagnosis, continue a lesson or review your progress.</p>
          <Link className="text-link" href="/learn">View saved roadmaps <ArrowRight size={16}/></Link>
        </div>
        <div className="connector"/>
        <Link className="insight" href="/learn/simulation">
          <GitFork/>
          <div><strong>Explore simulations</strong>
            <div>Try fractions, algebra and slope without a quiz.</div></div>
          <ArrowRight/>
        </Link>
      </section>
    </main>
    <section id="process" className="process"><div className="wrap"><h2>How it works</h2>
      <div className="steps">{steps.map(([Icon,name,text],i)=><article key={name}><Icon size={23}/><h3>{i+1}. {name}</h3><p>{text}</p></article>)}</div>
    </div></section>
  </Shell>
}
