export type Subject = {id:string; name:string; ai_provider?:string|null; max_questions:number;
  generation_timeout_seconds:number; followup_timeout_seconds:number; min_evidence:number}
export type Question = {question_id:string; revision:number; kind:string; prompt:string; options:string[]; reasons:string[]; ai_provider:string|null}
export type Status = {state:string; topic_id:string; topic_name?:string|null; revision:number; budget:number; followup_timeout_seconds:number; diagnosis_id?:string; assessment_id:string; question?:Question}
export type Concept = {id:string; status:string; mastery_score:number|null}
export type Finding = {concept_id:string; evidence:string; misconception:string; recommended_intervention:string}
export type MapData = {min_evidence:number; nodes:Concept[]; edges:{source:string;target:string}[]; root_causes:string[];
  topic_id:string; diagnosis_id?:string; misconceptions:Finding[];
  details:Record<string,{name:string;attempts:number;correct:number;scored:number;skipped:number;answer_only:number;description:string}>}
export type Report = {diagnosis_id:string; session_id:string; subject:string; topic_id:string; topic_name:string; initial_score:number;
  total_questions:number; correct_answers:number; root_causes:string[]; recommended_focus:string[];
  weak_concepts:{concept_id:string;concept_name:string;explanation:string;confidence:string}[];
  strong_concepts:{concept_id:string;concept_name:string}[]; misconceptions:Finding[]}
export const title = (id:string) => id.replaceAll("_"," ").replace(/^./, c=>c.toUpperCase())
