"use client"
import Link from "next/link"
import { useState } from "react"
import { ArrowRight, Play, GitFork, ScanSearch, Route, CircleCheck, CircleAlert, Clock3 } from "lucide-react"
import Shell from "./Shell"

const steps = [
  [ScanSearch, "Show your thinking", "Answer a few questions and share how you chose each answer."],
  [GitFork, "Trace the gap", "Follow-up questions check which earlier skills may be getting in the way."],
  [Route, "See where to start", "Explore your concept map and see which skill to practice first."],
] as const

export default function Landing(){
  const [picked,pick]=useState(0)
  return <Shell home>
    <main className="hero">
      <div className="pitch">
        <div className="eyebrow"><i/> Adaptive assessments</div>
        <h1>Find your gaps<br/>in <em>any topic.</em></h1>
        <p>From Python recursion to the French Revolution, take a short assessment and see which skills to practice first.</p>
        <div className="actions"><Link className="primary" href="/diagnose">Start diagnosis <ArrowRight size={18}/></Link>
          <Link href="/diagnose?demo=1" className="outline"><Play size={15}/> Try demo</Link>
        </div>
        <div className="muted"><Clock3 size={15}/> 7–12 questions <b>·</b> No sign-up needed</div>
      </div>
      <section className="illustration" aria-label="Interactive sample">
        <div className="sample">
          <div className="between"><span className="eyebrow">Sample question</span><span className="pill">Fractions</span></div>
          <h2>Which fraction is larger?</h2>
          <div className="pieces">{[6,8].map(n=><button key={n} onClick={()=>pick(n)} aria-pressed={picked===n}>
            <svg width="78" height="78" viewBox="0 0 80 80" aria-hidden="true">
              <circle cx="40" cy="40" r="38" fill="#e2dcff"/>
              <path d={`M40 40 L40 2 A38 38 0 0 1 ${40+38*Math.sin(Math.PI*2/n)} ${40-38*Math.cos(Math.PI*2/n)}Z`} fill="#684ce3"/>
              {Array.from({length:n},(_,i)=><path key={i} stroke="white" strokeWidth="2" d="M40 40V1" transform={`rotate(${i*360/n} 40 40)`}/>)}
            </svg><span className="fraction">1<span>{n}</span></span></button>)}</div>
        </div>
        <div className="connector"/>
        <div className="insight" aria-live="polite">
          {picked===6?<CircleCheck/>:picked?<CircleAlert/>:<GitFork/>}
          <div><strong>{picked===6?"That’s right":picked?"Check the piece size":"Unit fractions"}</strong>
            <div>{picked?"Six equal slices give a larger piece than eight.":"Select a fraction to test your intuition."}</div></div>
        </div>
      </section>
    </main>
    <section id="process" className="process"><div className="wrap"><h2>How it works</h2>
      <div className="steps">{steps.map(([Icon,name,text],i)=><article key={name}><Icon size={23}/><h3>{i+1}. {name}</h3><p>{text}</p></article>)}</div>
    </div></section>
  </Shell>
}
