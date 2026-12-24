"use client"
import { Suspense, useEffect, useState } from "react"
import { useRouter, useSearchParams } from "next/navigation"
import { QueryClient, QueryClientProvider, useQuery, useMutation } from "@tanstack/react-query"
import Link from "next/link"
import { ArrowRight, ArrowLeft, LoaderCircle } from "lucide-react"
import Shell from "./components/Shell"
import { MapPanel, Results } from "./components/Results"
import { request } from "./services/diagnosis"
import { title, Question, Status, Topic, Report } from "./types"
import katex from "katex"
import "katex/dist/katex.min.css"

function Busy(){
  return <div className="busy"><LoaderCircle size={20}/> Loading your diagnosis…</div>
}

function Issue({error}:{error: Error | null}){
  return error ? <p role="alert">{error.message} <button type="button" onClick={()=>location.reload()}>Reload</button></p> : null
}

function Confidence({value,update}:{value:number;update:(n:number)=>void}){
  return <label>Confidence · {value}/5<input type="range" min="1" max="5" value={value}
    onChange={e=>update(Number(e.target.value))}/><span className="between"><small>Guessing</small><small>Very sure</small></span></label>
}

function Setup({demo}:{demo:boolean}){
  const router = useRouter()
  const [topic,select] = useState("fraction_comparison")
  const [confidence,set] = useState(3)
  const list = useQuery({queryKey:["topics"],queryFn:()=>request<Topic[]>("topics")})
  const subjects = useQuery({queryKey:["subjects"],queryFn:()=>request<Topic[]>("subjects")})
  const start = useMutation({mutationFn:async(fields:FormData)=>{
    const session = await request<{session_id:string}>("sessions",{
      ...Object.fromEntries(fields),topic_id:topic,confidence
    })
    return request<Status>("assessment/start",session)
  },onSuccess:data=>router.push("/diagnose/assessment?assessmentId="+data.assessment_id)})
  if (list.error || subjects.error) return <Issue error={list.error||subjects.error}/>
  if (!list.data || !subjects.data) return <Busy/>
  return <form className="panel" onSubmit={e=>{e.preventDefault();start.mutate(new FormData(e.currentTarget))}}>
    <Link href="/" className="muted"><ArrowLeft size={16}/> Home</Link>
    <h1>{demo?"Try a fraction diagnosis":"What would you like to check?"}</h1>
    <p>{demo?"We've selected beginner fractions. Try a different rule to see how the next question changes.":"Choose a topic for a short, adaptive check."}</p>
    <div className="fields">
      <label>Subject<select name="subject_id">{subjects.data.map(s=><option key={s.id} value={s.id}>{s.name}</option>)}</select></label>
      <label>Level<select name="level">{["Beginner","Intermediate","Advanced"].map(x=><option key={x}>{x}</option>)}</select></label>
    </div>
    <fieldset><legend>Topic</legend><div className="choices">{list.data.map(t=>
      <button type="button" key={t.id} onClick={()=>select(t.id)} aria-pressed={topic===t.id}>{t.name}</button>)}</div></fieldset>
    <p>{list.data.find(t=>t.id===topic)?.description}</p>
    <div className="fields"><label>Starting difficulty<select name="difficulty"><option value="easy">Easy</option><option value="medium">Medium</option><option value="hard">Hard</option></select></label>
    <Confidence value={confidence} update={set}/></div>
    <label>Learning goal (optional)<input name="objective" maxLength={240} placeholder="What do you want to understand?"/></label>
    <Issue error={start.error}/>
    <button disabled={start.isPending} className="primary">{start.isPending?"Starting…":"Begin as guest"} <ArrowRight size={17}/></button>
  </form>
}

function Answer({q,id,advance}:{q:Question;id:string;advance:(state:string)=>void}){
  const [answer,choose]=useState("")
  const [reason,explain]=useState("")
  const [confidence,set]=useState(3)
  const [consent,allow]=useState(false)
  const [submissionId] = useState(()=>crypto.randomUUID())
  const submit=useMutation({mutationFn:(skip:boolean)=>request<Status>("assessment/"+id+"/answer",{
    revision:q.revision,question_id:q.question_id,submission_id:submissionId,
    confidence,answer:skip?null:answer,reasoning:skip?"":reason,skipped:skip,consent:!skip&&consent
  }),onSuccess:data=>advance(data.state)})
  return <form onSubmit={e=>{e.preventDefault();submit.mutate(false)}}>
    <h1>{q.prompt}</h1>
    {q.options.length?<div className="choices answer">{q.options.map(o=>
      <button key={o} type="button" aria-label={o} aria-pressed={o===answer} onClick={()=>choose(o)}>
        {/^\d+\/\d+$/.test(o)?<span dangerouslySetInnerHTML={{__html:katex.renderToString("\\dfrac{"+o.replace("/","}{")+"}")}}/>:o}
      </button>)}</div>:<label>Your answer<input value={answer} placeholder="Enter a number or fraction" onChange={e=>choose(e.target.value)} maxLength={80}/></label>}
    <fieldset><legend>How did you decide?</legend>
      <div className="reasons">{q.reasons.map(r=><button type="button" key={r} aria-pressed={reason===r}
        onClick={()=>explain(r)}>{r}</button>)}</div>
    </fieldset>
    <label>Or explain in your own words<textarea placeholder="Describe your method…" value={q.reasons.includes(reason)?"":reason}
      onChange={e=>explain(e.target.value)} maxLength={700}/></label>
    {reason && !q.reasons.includes(reason) && (q.ai_provider
      ? <label className="consent"><input type="checkbox" checked={consent} onChange={e=>allow(e.target.checked)}/>
        Allow {q.ai_provider} to review this explanation. Omit personal details. Without consent, only your answer is graded.</label>
      : <p>AI review is off. Choose a listed reason above to include your reasoning in the assessment.</p>)}
    <Confidence value={confidence} update={set}/>
    <Issue error={submit.error}/>
    <div className="between"><button type="button" className="plain" disabled={submit.isPending} onClick={()=>submit.mutate(true)}>Skip question</button>
      <button className="primary" disabled={submit.isPending||!answer.trim()||!reason.trim()}>{submit.isPending?"Checking…":"Submit answer"}<ArrowRight size={16}/></button></div>
  </form>
}

function Assessment({id}:{id:string}){
  const router=useRouter()
  const status=useQuery({queryKey:["status",id],queryFn:()=>request<Status>("assessment/"+id+"/status")})
  const next=useQuery({queryKey:["question",id,status.data?.revision],
    queryFn:()=>request<Question & Partial<Status>>("assessment/"+id+"/next"),
    enabled:status.data?.state==="in_progress"})
  const stage=next.data?.state||status.data?.state
  const finish=()=>router.replace("/diagnose/analysis?assessmentId="+id)
  useEffect(()=>{if(stage && stage!=="in_progress") router.replace("/diagnose/analysis?assessmentId="+id)},[stage,id,router])
  if(status.error||next.error) return <Issue error={status.error||next.error}/>
  if(!status.data||!next.data?.question_id||status.isFetching) return <Busy/>
  return <section className="panel">
    <div className="between"><span className="eyebrow">{title(status.data.topic_id)}</span>
      <small>Question {next.data.revision+1} of up to {status.data.budget}</small></div>
    <progress max={status.data.budget} value={next.data.revision+1}/>
    <Answer key={next.data.question_id} q={next.data} id={id} advance={state=>state==="in_progress"?status.refetch():finish()}/>
  </section>
}

function Analysis({id}:{id:string}){
  const router=useRouter()
  const {data,error}=useQuery({queryKey:["generate",id],queryFn:()=>request<Report>("reports/generate",{assessment_id:id})})
  useEffect(()=>{if(data)router.replace("/diagnose/report?diagnosisId="+data.diagnosis_id)},[data,router])
  return error?<Issue error={error}/>:<Busy/>
}

function Screen({screen}:{screen:string}){
  const params=useSearchParams()
  const id=params.get(screen==="report"?"diagnosisId":screen==="graph"?"sessionId":"assessmentId")
  if(screen==="setup")return <Setup demo={params.has("demo")}/>
  if(!id||!/^[0-9a-f-]{36}$/i.test(id))return <Link href="/diagnose">Start a new diagnosis</Link>
  if(screen==="assessment")return <Assessment id={id}/>
  if(screen==="analysis")return <Analysis id={id}/>
  if(screen==="graph")return <MapPanel id={id}/>
  return <Results id={id}/>
}

export default function Diagnosis({screen}:{screen:string}){
  const [client]=useState(()=>new QueryClient({defaultOptions:{queries:{retry:false,refetchOnWindowFocus:false}}}))
  return <Shell><main className="workspace"><QueryClientProvider client={client}><Suspense fallback={<Busy/>}>
    <Screen screen={screen}/>
  </Suspense></QueryClientProvider></main></Shell>
}
