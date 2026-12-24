"use client"
import Link from "next/link"
import { useEffect, useState } from "react"
import { request } from "../services/diagnosis"
import type { Subject } from "../types"
import { ArrowRight, GitFork, ScanSearch, Route, Clock3 } from "lucide-react"
import Shell from "./Shell"

const steps = [
  [ScanSearch, "Show your thinking", "Answer a few questions and share how you chose each answer."],
  [GitFork, "Trace the gap", "Follow-up questions check which earlier skills may be getting in the way."],
  [Route, "See where to start", "Explore your concept map and see which skill to practice first."],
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
        <div className="eyebrow"><i/> Adaptive assessments</div>
        <h1>Find your gaps<br/>in <em>any topic.</em></h1>
        <p>Tell us what you want to learn. A short assessment helps you find the skills to practice first.</p>
        <div className="actions"><Link className="primary" href="/diagnose">Start diagnosis <ArrowRight size={18}/></Link>
        </div>
        <div className="muted"><Clock3 size={15}/> {limit ? `Up to ${limit} questions` : "Adaptive quiz"} <b>·</b> No sign-up needed</div>
      </div>
      <section className="illustration" aria-label="Assessment overview">
        <div className="sample">
          <span className="eyebrow">Your assessment</span>
          <h2>Questions tailored to you</h2>
          <p><strong>Your topic</strong> sets the skills to check.</p>
          <p><strong>Your answers</strong> guide the next question.</p>
        </div>
        <div className="connector"/>
        <div className="insight">
          <GitFork/>
          <div><strong>Your concept map</strong>
            <div>See how your skills connect.</div></div>
        </div>
      </section>
    </main>
    <section id="process" className="process"><div className="wrap"><h2>How it works</h2>
      <div className="steps">{steps.map(([Icon,name,text],i)=><article key={name}><Icon size={23}/><h3>{i+1}. {name}</h3><p>{text}</p></article>)}</div>
    </div></section>
  </Shell>
}
