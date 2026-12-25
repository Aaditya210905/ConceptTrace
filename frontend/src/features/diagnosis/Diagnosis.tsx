"use client"
import { Suspense, useEffect, useRef, useState } from "react"
import { useRouter, useSearchParams } from "next/navigation"
import { QueryClient, QueryClientProvider, useQuery, useMutation } from "@tanstack/react-query"
import Link from "next/link"
import { ArrowRight, ArrowLeft, LoaderCircle } from "lucide-react"
import Shell from "./components/Shell"
import { MapPanel, Results } from "./components/Results"
import { request } from "./services/diagnosis"
import { title, Question, Status, Subject, Report } from "./types"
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

function Setup(){
  const router = useRouter()
  const [topic,setTopic] = useState("")
  const [confidence,set] = useState(3)
  const subjects = useQuery({queryKey:["subjects"],queryFn:()=>request<Subject[]>("subjects")})
  const settings = subjects.data?.find(s=>s.id==="custom")
  const provider = settings?.ai_provider
  const saved = useRef<{key:string; session:{session_id:string}} | null>(null)
  const start = useMutation({mutationFn:async(fields:FormData)=>{
    if (!settings) throw new Error("Assessment settings are unavailable.")
    const payload = {subject_id:"custom",topic:topic.trim(),consent:fields.has("consent"),
      level:fields.get("level"), difficulty:fields.get("difficulty"),
      objective:fields.get("objective"), confidence}
    const key = JSON.stringify(payload)
    // If only /assessment/start failed, reuse the generated questions on retry.
    if (saved.current?.key !== key) {
      const session = await request<{session_id:string}>("sessions",payload,(settings.generation_timeout_seconds+25)*1000)
      saved.current = {key,session}
    }
    return request<Status>("assessment/start",saved.current.session)
  },onSuccess:data=>router.push("/diagnose/assessment?assessmentId="+data.assessment_id)})
  return <form className="panel" onSubmit={e=>{
    e.preventDefault()
    const submitter = (e.nativeEvent as SubmitEvent).submitter
    if (provider && topic.trim() && !start.isPending && submitter?.getAttribute("name")==="consent") {
      start.mutate(new FormData(e.currentTarget,submitter))
    }
  }}>
    <Link href="/" className="muted"><ArrowLeft size={16}/> Home</Link>
    <h1>What do you want to learn?</h1>
    <p>Describe your topic in your own words. Your assessment adapts to your topic and answers.{settings && ` You’ll see up to ${settings.max_questions} questions.`}</p>
    <fieldset className="setupFields" disabled={start.isPending}>
      <label>Topic<input name="topic" required maxLength={120} value={topic} onChange={e=>setTopic(e.target.value)}
        placeholder="Type any topic or question"/></label>
      <div className="fields">
        <label>Level<select name="level">{["Beginner","Intermediate","Advanced"].map(x=><option key={x}>{x}</option>)}</select></label>
        <label>Starting difficulty<select name="difficulty"><option value="easy">Easy</option><option value="medium">Medium</option><option value="hard">Hard</option></select></label>
      </div>
      <Confidence value={confidence} update={set}/>
      <label>Learning goal (optional)<input name="objective" maxLength={240} placeholder="What do you want to understand?"/></label>
      {provider ? <small id="generation-info">AI receives your topic, goal, level and difficulty for questions and follow-ups. Leave out personal details.</small>
        : subjects.isFetching ? <p role="status">Checking assessment availability…</p>
        : <p role="alert">{subjects.error?.message || "Assessment generation is unavailable. Please try again later."} <button type="button" onClick={()=>subjects.refetch()}>Check again</button></p>}
    </fieldset>
    {start.error && <p role="alert">{start.error.message}</p>}
    <button type="submit" name="consent" value="generate" aria-describedby={provider?"generation-info":undefined}
      disabled={start.isPending || !topic.trim() || !provider} className="primary">
      {start.isPending?"Creating your assessment…":start.error?"Retry with AI":"Create assessment with AI"} <ArrowRight size={17}/>
    </button>
    {start.isPending && <p role="status">Preparing questions and checking prerequisites. This can take up to {settings?.generation_timeout_seconds} seconds.</p>}
  </form>
}

function Answer({q,id,advance,timeout}:{q:Question;id:string;timeout:number;advance:(state:string)=>void}){
  const [answer,choose]=useState("")
  const [reason,explain]=useState("")
  const [confidence,set]=useState(3)
  const freeText = !!reason.trim() && !q.reasons.includes(reason)
  const canReview = freeText && !!q.ai_provider
  const [submissionId] = useState(()=>crypto.randomUUID())
  const submit=useMutation({mutationFn:({skip,consent=false}:{skip:boolean;consent?:boolean})=>request<Status>("assessment/"+id+"/answer",{
    revision:q.revision,question_id:q.question_id,submission_id:submissionId,
    confidence,answer:skip?null:answer,reasoning:skip?"":reason,skipped:skip,consent:!skip&&canReview&&consent
  },timeout),onSuccess:data=>advance(data.state)})
  return <form onSubmit={e=>{e.preventDefault();submit.mutate({skip:false,consent:(e.nativeEvent as SubmitEvent).submitter?.getAttribute("name")==="review"})}}>
    <h1>{q.prompt}</h1>
    {q.options.length?<div className={q.kind==="binary" || q.options.length>2?"choices answer written":"choices answer"}>{q.options.map(o=>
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
    {freeText && (canReview
      ? <small>AI review shares your explanation. Leave out personal details. Standard submission grades only the answer.</small>
      : <p>AI review is off. Choose a listed reason above to include your reasoning in the assessment.</p>)}
    <Confidence value={confidence} update={set}/>
    {submit.isPending && <p role="status">Checking your answers and preparing any follow-up questions…</p>}
    <Issue error={submit.error}/>
    <div className="between"><button type="button" className="plain" disabled={submit.isPending} onClick={()=>submit.mutate({skip:true})}>Skip question</button>
      <button className="primary" disabled={submit.isPending||!answer.trim()||!reason.trim()}>{submit.isPending?"Checking…":"Submit answer"}<ArrowRight size={16}/></button></div>
    {canReview && <button type="submit" name="review" className="outline" disabled={submit.isPending||!answer.trim()}>Submit with AI review</button>}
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
    <Answer key={next.data.question_id} q={next.data} id={id} timeout={(status.data.followup_timeout_seconds+20)*1000} advance={state=>state==="in_progress"?status.refetch():finish()}/>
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
  if(screen==="setup")return <Setup/>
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
