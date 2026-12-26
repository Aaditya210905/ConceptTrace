import { useQuery } from "@tanstack/react-query"
import { ReactFlow, Background, Controls, MarkerType, Position, useReactFlow } from "@xyflow/react"
import "@xyflow/react/dist/style.css"
import { ArrowRight } from "lucide-react"
import Link from "next/link"
import { useEffect, useState } from "react"
import { PromptText } from "@/components/ui"
import { request } from "../services/diagnosis"
import { Report, MapData, title } from "../types"

function FitOnResize(){
  const {fitView} = useReactFlow()
  useEffect(()=>{
    let frame = 0
    const refit = () => {
      cancelAnimationFrame(frame)
      frame = requestAnimationFrame(()=>{ void fitView({padding:0.16}) })
    }
    window.addEventListener("resize",refit)
    return ()=>{window.removeEventListener("resize",refit);cancelAnimationFrame(frame)}
  },[fitView])
  return null
}

export function MapPanel({id}:{id:string}){
  const [selected,pick]=useState("")
  const {data:g,error}=useQuery({queryKey:["map",id],queryFn:()=>request<MapData>("graph/"+id)})
  if(error)return <p role="alert">{error.message}</p>
  if(!g)return <p>Loading concept map…</p>
  const focus=selected||g.root_causes[0]||g.topic_id
  const name=(id:string)=>g.details[id]?.name||title(id)
  const detail=g.details[focus]
  const finding=g.misconceptions.find(m=>m.concept_id===focus)
  const levels:Record<string,number>={}
  const parents=(key:string)=>g.edges.filter(e=>e.target===key).map(e=>e.source)
  for(const n of g.nodes)levels[n.id]=Math.max(0,...parents(n.id).map(p=>levels[p]+1))
  const nodes=g.nodes.map(n=>{
    const layer=g.nodes.filter(other=>levels[other.id]===levels[n.id])
    return {id:n.id,position:{x:(layer.indexOf(n)-(layer.length-1)/2)*220,y:levels[n.id]*110},
      className:n.status+(g.root_causes.includes(n.id)?" root":"")+(focus===n.id?" focus":""),
      sourcePosition:Position.Bottom,targetPosition:Position.Top,
      data:{label:<div title={g.details[n.id].description}><strong>{name(n.id)}</strong><br/>{n.mastery_score===null
        ? `Need more evidence · ${g.details[n.id].scored}/${g.min_evidence}`
        : `${n.status.replace("_"," ")} ${n.mastery_score}%`}</div>}}
  })
  return <section className="map">
    <h2>Concept map</h2><p>Select a skill to see the evidence. Arrows point to the skills it supports.</p>
    <div className="canvas"><ReactFlow nodes={nodes} edges={g.edges.map(e=>({...e,id:e.source+"-"+e.target,markerEnd:{type:MarkerType.ArrowClosed}}))}
      fitView fitViewOptions={{padding:0.16}} nodesDraggable={false} nodesConnectable={false} onNodeClick={(_,n)=>pick(n.id)} minZoom={0.06}>
      <FitOnResize/><Background/><Controls showInteractive={false}/></ReactFlow></div>
    <label>Inspect a concept<select value={focus} onChange={e=>pick(e.target.value)}>
      {g.nodes.map(n=><option key={n.id} value={n.id}>{name(n.id)}</option>)}</select></label>
    <aside><strong>{detail.description}</strong>
      <p>{detail.attempts} questions seen · {detail.scored} scored · {detail.correct} correct · {detail.skipped} skipped</p>
      {detail.scored<g.min_evidence && <p>We need {g.min_evidence} scored answers for this skill. Skipped questions don’t count toward mastery.</p>}
      {detail.answer_only>0 && <p>Answers graded without a reviewed explanation · {detail.answer_only}. A correct answer on its own earns partial mastery credit.</p>}
      {parents(focus).length>0&&<p>Builds on {parents(focus).map(name).join(", ")}</p>}
      {finding&&<><p><PromptText>{finding.evidence}</PromptText></p><p><PromptText>{finding.recommended_intervention}</PromptText></p></>}
    </aside>
  </section>
}

export function Results({id}:{id:string}){
  const {data:r,error}=useQuery({queryKey:["report",id],queryFn:()=>request<Report>("reports/"+id)})
  if(error)return <p role="alert">{error.message}</p>
  if(!r)return <p>Opening report…</p>
  const skill=(id:string)=>r.weak_concepts.find(c=>c.concept_id===id)?.concept_name||title(id)
  const ai=r.topic_id.startsWith("ai_")
  const roadmap="/learn/roadmap?diagnosisId="+encodeURIComponent(r.diagnosis_id)
  return <article className="panel">
    <div className="eyebrow">{r.subject} · {r.topic_name}</div>
    <h1>{r.root_causes.length?"Start with "+(ai?skill(r.root_causes[0]):title(r.root_causes[0]).toLowerCase()):r.strong_concepts.length?"Your strengths are showing":"We need more evidence"}</h1>
    <aside className="score">{r.total_questions?<><strong>{r.initial_score}%</strong> initial accuracy · {r.correct_answers} of {r.total_questions} graded answers correct</>:"No score yet. Try answering a few more questions."}</aside>
    <Link className="primary" prefetch={false} href={roadmap}>Start Personalized Learning <ArrowRight size={16}/></Link>
    <p>Open your roadmap, work with the tutor and check your progress. Your report is saved in <Link className="text-link" href="/learn">My learning</Link>.</p>
    {ai&&<p>AI generated these questions and answer keys. Check unfamiliar claims against your course materials.</p>}
    {r.strong_concepts.length>0&&<p><strong>Strengths</strong> · {r.strong_concepts.map(s=>s.concept_name).join(", ")}</p>}
    {r.weak_concepts.map(w=><section key={w.concept_id}><h3>{w.concept_name} · {w.confidence.toLowerCase()} confidence</h3><p><PromptText>{w.explanation}</PromptText></p>
      {r.misconceptions.filter(m=>m.concept_id===w.concept_id).map(m=><p key={m.concept_id}><PromptText>{m.evidence}</PromptText> <strong><PromptText>{m.recommended_intervention}</PromptText></strong></p>)}</section>)}
    {!r.weak_concepts.length&&<p>No confirmed gap. Select a skill to see the evidence behind its score.</p>}
    <MapPanel id={r.session_id}/>
    {r.recommended_focus.length>0&&<p>Practice first · {r.recommended_focus.map(skill).join(" → ")}</p>}
    <Link className="primary" prefetch={false} href={roadmap}>Open learning roadmap <ArrowRight size={16}/></Link>
  </article>
}
