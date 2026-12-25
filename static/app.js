const panel = document.querySelector('#panel')
const error = document.querySelector('#error')
const trail = document.querySelector('#trail')
const reset = document.querySelector('#reset')
reset.onclick = () => { sessionStorage.removeItem('token'); location.reload() }

function add(parent, tag, text = '', cls = '') {
  const node = document.createElement(tag)
  node.textContent = text
  node.className = cls
  parent.append(node)
  return node
}

async function api(path, method = 'GET', body) {
  const headers = {'Content-Type':'application/json'}
  if (sessionStorage.token) headers['X-Session'] = sessionStorage.token
  const response = await fetch('/api/' + path, {method, headers, body: JSON.stringify(body)})
  const data = await response.json()
  if (!response.ok) throw Error(typeof data.detail === 'string' ? data.detail : 'Please check your input.')
  return data
}

async function run(task) {
  error.textContent = ''
  const buttons = panel.querySelectorAll('button')
  buttons.forEach(b => b.disabled = true)
  try { await task() }
  catch (e) { error.textContent = e.message + ' Refresh to recover a saved step.' }
  finally { buttons.forEach(b => b.disabled = false) }
}

function radio(form, name, value) {
  const label = add(form, 'label')
  const input = add(label, 'input')
  Object.assign(input, {name, value, type:'radio', required:true})
  label.append(' ' + value)
}

function bars(parent, pair) {
  parent.replaceChildren()
  pair.forEach(([n,d], j) => {
    add(parent,'b',n + '/' + d)
    const bar = add(parent,'div','', j ? 'bar alt' : 'bar')
    for (let i=0; i<d; i++) add(bar,'i','',i<n?'on':'')
  })
}

function render(s) {
  panel.replaceChildren()
  trail.textContent = s.path.join('  →  ')
  const r = s.results
  add(panel,'small',s.title + '   /   ' + ({
    diagnostic:'01 · Predict',teach:'02 · Explain',transfer:'03 · Apply',
    probe_unit:'Check · Piece size',probe_count:'Check · Piece count',retry:'03 · Try again',report:'04 · Review'
  })[s.stage])
  if (r.focus) {
    add(panel,'p','Unit fractions: ' + (r.probe_unit?'correct':'review') +
        '  /  Counting pieces: ' + (r.probe_count?'correct':'review'))
    add(panel,'p',r.focus,'note')
  }
  if (s.stage === 'report') {
    add(panel,'h1',r.transfer ? 'New comparison correct' : r.retry ? 'Correct after a hint' : 'Keep practising')
    for (const [key,label] of [['diagnostic','First question'],['transfer','New question'],['retry','Retry']]) {
      if (key in r) add(panel,'p',label + (r[key] ? ' · Correct' : ' · Incorrect'))
    }
    add(panel,'p',r.feedback)
    add(panel,'p',s.rule,'note')
    add(panel,'p','AI feedback on explanation · ' + r.review)
    add(panel,'p','This is a record of one practice session. Try another example tomorrow to check retention.')
    add(panel,'button','Choose another lesson','primary').onclick = reset.onclick
    return
  }
  const form = add(panel,'form')
  if (s.stage === 'teach') {
    add(form,'h1','Explain the original comparison')
    add(form,'p',r.feedback)
    add(form,'p',s.rule,'note')
    const graph = add(form,'div')
    bars(graph,s.example)
    const slider = add(form,'input')
    const [[n,d],other] = s.example
    const unit = d !== other[1]
    slider.type='range'
    slider.min=unit?n:1
    slider.max=unit?12:d
    slider.value=unit?d:n
    const help = unit?'Vary the first denominator':'Vary the first numerator'
    slider.setAttribute('aria-label',help)
    add(form,'small',help + '. Both bars represent equal wholes.')
    slider.oninput = () => bars(graph,[unit?[n,+slider.value]:[+slider.value,d],other])
    const prompt = add(form,'label','Teach a friend how to compare the original pair. Leave out personal details.')
    Object.assign(add(prompt,'textarea'),{name:'explanation',required:true,minLength:12,maxLength:600})
  } else {
    if (s.stage === 'retry') add(form,'p',s.hint,'note')
    if (s.stage === 'transfer') add(form,'p','AI feedback · ' + r.review + '. Check your rule against this new pair.')
    add(form,'h1','Which fraction is larger?')
    add(form,'p','Assume equal-sized wholes.')
    s.pair.forEach((p,i) => radio(form,'choice',(i?'B':'A') + ' · ' + p.join('/')))
    if (s.options) {
      add(form,'b','Which statement best describes your thinking?')
      s.options.forEach(value => radio(form,'reason',value))
    }
  }
  add(form,'button',s.stage==='teach'?'Test my understanding':'Check my answer').type='submit'
  if (s.stage === 'teach' && s.ai) {
    add(form,'small','AI review shares your explanation. Leave out personal details.')
    Object.assign(add(form,'button','Test with AI review'),{type:'submit',name:'review'})
  }
  form.onsubmit = event => {
    event.preventDefault()
    const data = Object.fromEntries(new FormData(form))
    if (data.choice) data.choice = data.choice[0]
    data.version = s.version
    data.consent = event.submitter?.name === 'review'
    run(async () => render(await api('submit','POST',data)))
  }
}

run(async () => {
  if (sessionStorage.token) return render(await api('session'))
  const topics = await api('topics')
  add(panel,'small','FRACTION LAB    /    3 LESSONS')
  add(panel,'h1','Can you explain why?')
  add(panel,'p','Make a prediction, move the pieces and test your reasoning on a fresh example.')
  Object.entries(topics).forEach(([key,title],i) => {
    add(panel,'button','0' + (i+1) + '    ·    ' + title + '    →').onclick = () => run(async () => {
      const state = await api('start/' + key,'POST')
      sessionStorage.token = state.token
      render(state)
    })
  })
})
