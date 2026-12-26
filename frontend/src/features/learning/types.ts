export type Screen =
  | "roadmap"
  | "tutor"
  | "simulation"
  | "teach-back"
  | "reassessment"
  | "progress";
export type Report = {
  diagnosis_id: string;
  topic_id: string;
  topic_name: string;
  subject: string;
  level: string;
  initial_score: number;
  total_questions: number;
  correct_answers: number;
  weak_concepts: {
    concept_id: string;
    concept_name: string;
    mastery_score: number;
    explanation: string;
  }[];
  misconceptions: {
    concept_id: string;
    misconception: string;
    evidence: string;
    recommended_intervention: string;
  }[];
};
export type Lesson = {
  id: string;
  concept: string;
  name: string;
  goal: string;
  minutes: number;
  done: boolean;
  locked: boolean;
};
export type Evaluation = {
  provider: string;
  score: number | null;
  reference?: string;
  criteria?: string[];
  responses?: string[];
  ai_unavailable?: boolean;
  explained: string[];
  missing: string[];
  misconception: string | null;
  suggestion: string;
};
export type Question = {
  id: string;
  number: number;
  total: number;
  retry: boolean;
  prompt: string;
  options: string[];
  hint: string | null;
};
export type Plan = {
  practice: boolean;
  id: string;
  report: Report;
  lessons: Lesson[];
  completed: number;
  focus: string;
  stage: Screen;
  teach: {
    prompt: string;
    challenge: string | null;
    evaluation: Evaluation | null;
  };
  question: Question | null;
  answered: number;
  correct: number;
  remaining: string[];
  review: {
    prompt: string;
    concept: string;
    name: string;
    answer: string;
    correct_answer: string;
    correct: boolean;
    corrected: boolean;
    explanation: string;
  }[];
  result: {
    final: number;
    assisted: number;
    recommendation: string;
    improvement: number | null;
  } | null;
  timeline: { title: string; time: string }[];
};
export type ChatReply = {
  question: string;
  reply: string;
  provider: string;
  sources: string[];
  next_action: string;
  mode: string;
};
export type LessonContent = {
  rule: string;
  example: string;
  question: string;
  hint: string;
  messages: ChatReply[];
};
type VisualModel = {
  template: "fractions" | "algebra" | "slope";
  values: number[];
  hint: string;
};
export type Simulation = { template: "concept"; rule: string; trap: string; hint: string; example: string; model?: VisualModel | null } | VisualModel;
export type Context = {
  plan: Plan;
  lesson: Lesson;
  provider: string;
  voice: boolean;
  href: (screen: Screen, lesson?: Lesson) => string;
  update: (plan: Plan) => void;
  go: (screen: Screen, lesson?: Lesson) => void;
};
