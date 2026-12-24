"use client"
import { Suspense, useEffect, useRef, useState } from "react"
import { useRouter, useSearchParams } from "next/navigation"
import { QueryClient, QueryClientProvider, useQuery, useMutation } from "@tanstack/react-query"
import Link from "next/link"
import { ArrowRight, ArrowLeft, LoaderCircle } from "lucide-react"
import Shell from "./components/Shell"
import { MapPanel, Results } from "./components/Results"
import { request } from "./services/diagnosis"
import { title, Question, Status, Topic, Subject, Report } from "./types"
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

const examples = ["Python recursion", "English grammar", "The French Revolution", "Music theory"]

function Setup({demo}:{demo:boolean}){
  const router = useRouter()
  const [topic,select] = useState("fraction_comparison")
  const [customInput,write] = useState("")
  const [mode,setMode] = useState<"custom"|"math"|null>(demo?"math":null)
  const [confidence,set] = useState(3)
  const list = useQuery({queryKey:["topics"],queryFn:()=>request<Topic[]>("topics")})
  const subjects = useQuery({queryKey:["subjects"],queryFn:()=>request<Subject[]>("subjects")})
  const provider = subjects.data?.find(s=>s.id==="custom")?.ai_provider
  const custom = mode===null ? !!provider : mode==="custom"
  const saved = useRef<{key:string; session:{session_id:string}} | null>(null)
  const start = useMutation({mutationFn:async(fields:FormData)=>{
    const prefs = {level:fields.get("level"), difficulty:fields.get("difficulty"),
      objective:fields.get("objective"), confidence}
    const selection = custom
      ? {subject_id:"custom",topic:customInput.trim(),consent:fields.has("consent")}
      : {subject_id:"mathematics",topic_id:topic}
    const payload = {...prefs,...selection}
    const key = JSON.stringify(payload)
    // If only /assessment/start failed, reuse the generated questions on retry.
    if (saved.current?.key !== key) {
      const session = await request<{session_id:string}>("sessions",payload,custom?175000:20000)
      saved.current = {key,session}
    }
    return request<Status>("assessment/start",saved.current.session)
  },onSuccess:data=>router.push("/diagnose/assessment?assessmentId="+data.assessment_id)})
  if (list.error || subjects.error) return <Issue error={list.error||subjects.error}/>
  if (!list.data || !subjects.data) return <Busy/>
  return <form className="panel" onSubmit={e=>{e.preventDefault();start.mutate(new FormData(e.currentTarget))}}>
    <Link href="/" className="muted"><ArrowLeft size={16}/> Home</Link>
    <h1>{demo&&!custom?"Try a fraction diagnosis":"What do you want to learn?"}</h1>
    <p>Answer {custom?7:9} questions to check your topic and its prerequisites. Skips can add follow-up questions, up to 12 in total.</p>
    <fieldset className="setupFields" disabled={start.isPending}>
      <div className="modes">
        <button type="button" aria-pressed={custom} onClick={()=>{setMode("custom");start.reset()}}>Any topic</button>
        <button type="button" aria-pressed={!custom} onClick={()=>{setMode("math");start.reset()}}>Built-in maths</button>
      </div>
      {custom ? <>
        <label>Topic<input required maxLength={120} value={customInput} onChange={e=>write(e.target.value)}
          placeholder="e.g. How supply and demand affect prices"/></label>
        <div className="suggestions">{examples.map(x=><button type="button" key={x} onClick={()=>write(x)}>{x}</button>)}</div>
      </> : <>
        <fieldset><legend>Maths topic</legend><div className="choices">{list.data.map(t=>
          <button type="button" key={t.id} onClick={()=>select(t.id)} aria-pressed={topic===t.id}>{t.name}</button>)}</div></fieldset>
        <p>{list.data.find(t=>t.id===topic)?.description}</p>
      </>}
      <div className="fields">
        <label>Level<select name="level">{["Beginner","Intermediate","Advanced"].map(x=><option key={x}>{x}</option>)}</select></label>
        <label>Starting difficulty<select name="difficulty"><option value="easy">Easy</option><option value="medium">Medium</option><option value="hard">Hard</option></select></label>
      </div>
      <Confidence value={confidence} update={set}/>
      <label>Learning goal (optional)<input name="objective" maxLength={240} placeholder="What do you want to understand?"/></label>
      {custom && (provider ? <label className="consent"><input name="consent" type="checkbox" required/>
        Send my topic, goal, level and difficulty to {provider} to create the assessment and any replacement questions after skips. Omit personal details. AI can make mistakes.</label>
        : <p role="status">AI generation is unavailable. Choose built-in maths to start without AI.</p>)}
    </fieldset>
    {start.error && <p role="alert">{start.error.message}</p>}
    <button disabled={start.isPending || (custom && (!customInput.trim() || !provider))} className="primary">
      {start.isPending?(custom?"Creating your assessment…":"Starting…"):start.error?"Try again":custom?"Create assessment":"Begin as guest"} <ArrowRight size={17}/>
    </button>
    {custom && start.isPending && <p role="status">Preparing questions and checking prerequisites. Slow providers can take up to 2½ minutes.</p>}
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
  },45000),onSuccess:data=>advance(data.state)})
  return <form onSubmit={e=>{e.preventDefault();submit.mutate(false)}}>
    <h1>{q.prompt}</h1>
    {q.options.length?<div className={q.options.length>2?"choices answer written":"choices answer"}>{q.options.map(o=>
      <button key={o} type="button" aria-label={o} aria-pressed={o===answer} onClick={()=>choose(o)}>
        {/^\d+\/\d+$/.test(o)?<span dangerouslySetInnerHTML={{__html:katex.renderToString("\\dfrac{"+o.replace("/","}{")+"}")}}/>:o}
      </button>)}</div>:<label>Your answer<input value={answer} placeholder="Enter a number or fraction" onChange={e=>choose(e.target.value)} maxLength={80}/></label>}
    <fieldset><legend>How did you decide?</legend>
      <small>Choosing “I’m unsure” still counts your answer. Skipping gives no score.</small>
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
    {submit.isPending && <p role="status">Checking your answers and preparing any follow-up questions…</p>}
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
    <div className="between"><span className="eyebrow">{status.data.topic_name||title(status.data.topic_id)}</span>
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
