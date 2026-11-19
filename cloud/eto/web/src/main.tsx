import {lazy,Suspense,useEffect,useState,type FormEvent} from 'react'
import {createRoot} from 'react-dom/client'
import {Panel,StrokeTable} from './components'
import {actions,api,clock,fmt,short,statuses,title,type Action,type Command,type Recipe,type Snapshot,type Stroke,type User} from './model'
import './style.css'

const Analytics=lazy(()=>import('./reports').then(module=>({default:module.Analytics})))
const Detail=lazy(()=>import('./reports').then(module=>({default:module.Detail})))
const phases=['ready','priming','press','return','settling','result','complete']

function Login({done}:{done:(user:User)=>void}) {
  const [error,setError]=useState('')
  const [busy,setBusy]=useState(false)
  async function submit(e:FormEvent<HTMLFormElement>) {
    e.preventDefault();setError('');setBusy(true)
    const body=JSON.stringify(Object.fromEntries(new FormData(e.currentTarget)))
    try {done(await api<User>('login',{method:'POST',headers:{'Content-Type':'application/json'},body}))}
    catch(err){setError((err as Error).message)}
    finally{setBusy(false)}
  }
  return <div className="login-shell"><div className="login-visual"><span className="wordmark"><i/> VEEMAP</span>
    <h1>ETO &amp; Dose<br/>Tester</h1><p>Press force and dispensed dose, linked stroke by stroke.</p><div className="login-trace" aria-hidden="true"/></div>
    <form className="login-form" onSubmit={submit}><span className="environment">Simulator bench</span><h2>Sign in</h2>
    <label>Username<input name="username" autoComplete="username" required/></label>
    <label>Password<input name="password" type="password" autoComplete="current-password" required/></label>
    {error&&<p className="alert" role="alert">{error}</p>}<button className="primary" disabled={busy}>{busy?'Signing in…':'Sign in'}</button></form></div>
}
function Live({snap,connected,user,open,submit}:{snap?:Snapshot;connected:boolean;user:User;open:(row:Stroke)=>void;
  submit:(action:Action,recipe?:Recipe)=>Promise<void>}) {
  const state=snap?.state
  const active=snap?.recipes.find(r=>r.id===state?.recipe)
  const [selection,setSelection]=useState<number>()
  const [confirm,setConfirm]=useState<{action:Action;recipe?:Recipe;run?:string;epoch?:string}>()
  const [working,setWorking]=useState(false)
  const [error,setError]=useState('')
  const choice=snap?.recipes.find(r=>r.id===(selection??active?.id))
  const pending=snap?.commands.some(row=>['sent','accepted'].includes(row.status)&&Date.now()-Date.parse(row.updated_at)<15000)
  const canWrite=connected&&state?.fresh&&state.armed&&state.mode==='REMOTE'&&!pending&&user.role==='operator'
  const note=user.role==='viewer'?'Viewer access':!connected?'Dashboard reconnecting':!state?.fresh?'Awaiting fresh simulator state'
    :!state.armed?'Simulator writes disarmed':state.mode!=='REMOTE'?'Simulator is in LOCAL':pending?'Command in progress':'Simulator writes armed'
  const newest=snap?.recent[0]
  return <>
    <div className="page-heading"><div><h1>Live test</h1><p>Machine status and stroke measurements</p></div>
      <span className={'badge '+(connected&&state?.fresh?'good':'warn')}>{connected&&state?.fresh?'Live':'Stale'}</span></div>
    {!!(snap?.gaps.length||snap?.integrity_conflicts)&&<p className="alert" role="status">Incomplete history. {snap?.gaps.map(g=>g.first+'–'+g.last).join(', ')}
      {!!snap?.integrity_conflicts&&' Conflicting results require review.'}</p>}
    <div className="metrics">
      <div><span>Machine phase</span><strong>{state?.phase&&connected?title(state.phase):'—'}</strong><small>{state?.mode??'Awaiting state'}</small></div>
      <div><span>Peak force</span><strong>{fmt(newest?.force_n)} <b>N</b></strong><small>Latest completed stroke</small></div>
      <div><span>Net dose</span><strong>{fmt(newest?.dose_g)} <b>g</b></strong><small>Latest completed stroke</small></div>
      <div><span>Run progress</span><strong>{state?.stroke??'—'} <b>/ {state?.total??'—'}</b></strong><small>{active?.name??'Recipe unavailable'}</small></div>
    </div>
    <div className="split"><Panel title="Test sequence" detail={state?.run_id?'Run '+short(state.run_id):'Idle'}>
      <ol className="sequence">{phases.map(phase=><li key={phase} className={phase===state?.phase?'current':''}><i/>{title(phase)}</li>)}</ol>
      <div className="connection"><span className={state?.online&&connected?'good':''}>Pi {state?.online&&connected?'online':'offline'}</span>
        <span className={state?.plc&&connected?'good':''}>PLC emulator {state?.plc&&connected?'reachable':'unavailable'}</span>
        {state?.clock_bad&&<span>Clock mismatch</span>}{state?.fault&&<span>Simulator fault</span>}</div>
    </Panel><Panel title="Run controls" detail={note}>
      <label>Recipe<select value={choice?.id??''} disabled={!snap||user.role==='viewer'} onChange={e=>setSelection(Number(e.target.value))}>
        {!choice&&<option value="">Awaiting recipe</option>}{snap?.recipes.map(r=><option key={r.id} value={r.id}>{r.name} · rev {r.revision}</option>)}</select></label>
      <div className="actions">
        <button disabled={!canWrite||!!state?.run_id||!choice||working} onClick={()=>setConfirm({action:'select_recipe',recipe:choice,epoch:state?.epoch})}>Select recipe</button>
        <button className="primary" disabled={!canWrite||!!state?.run_id||!active||!state.ready||state.fault||working}
          onClick={()=>setConfirm({action:'start_test',recipe:active,epoch:state?.epoch})}>Start test</button>
      </div>
      <button className="stop" disabled={!canWrite||!state?.run_id||state.stopping||working}
        onClick={()=>setConfirm({action:'stop_after_stroke',run:state?.run_id,epoch:state?.epoch})}>{state?.stopping?'Stopping…':'Stop after this stroke'}</button>
      {error&&<p className="alert" role="alert">{error}</p>}
    </Panel></div>
    {confirm&&<div className="modal-wrap"><dialog open aria-labelledby="confirmation" aria-modal="true" onKeyDown={e=>{if(e.key==='Escape')setConfirm(undefined)}}>
      <h2 id="confirmation">{actions[confirm.action]}</h2><p>{confirm.recipe?confirm.recipe.name+' · revision '+confirm.recipe.revision
        +(confirm.action==='start_test'?' · '+confirm.recipe.strokes+' test strokes plus priming':'')
        :'Finish the current simulated stroke and prevent the next one.'}</p>
      <div className="actions"><button autoFocus onClick={()=>setConfirm(undefined)}>Cancel</button>
        <button className="primary" disabled={!canWrite||working||confirm.epoch!==state?.epoch||confirm.run!==state?.run_id&&!!(confirm.run||state?.run_id)}
          onClick={async()=>{setWorking(true);setError('');try{await submit(confirm.action,confirm.recipe)}
          catch(err){setError((err as Error).message)}finally{setConfirm(undefined);setWorking(false)}}}>Confirm</button></div>
    </dialog></div>}
    <div className="split"><Panel title="Recent strokes"><StrokeTable rows={snap?.recent??[]} open={open}/></Panel>
      <Panel title="Command status">{snap?.commands.length?<ul className="commands" aria-live="polite">{snap.commands.slice(0,5).map(row=>
        <li key={row.id}><div><strong>{actions[row.action]}</strong><small>{row.reason??clock(row.updated_at)}</small></div>
          <span className={'badge '+(row.status==='confirmed'?'good':['unknown','rejected','expired'].includes(row.status)?'warn':'')}>{statuses[row.status]}</span></li>)}</ul>
        :<p className="empty">Command history will appear here.</p>}</Panel></div>
  </>
}
function App() {
  const [user,setUser]=useState<User|null>()
  const [tab,setTab]=useState('live')
  const [snap,setSnap]=useState<Snapshot>()
  const [connected,setConnected]=useState(false)
  const [stroke,setStroke]=useState<Stroke>()
  useEffect(()=>{api<User>('me').then(setUser).catch(()=>setUser(null))},[])
  useEffect(()=>{
    if(!user)return
    const stream=new EventSource('/api/stream')
    let last=0
    stream.onmessage=e=>{last=Date.now();setSnap(JSON.parse(e.data));setConnected(true)}
    stream.onerror=()=>setConnected(false)
    stream.addEventListener('signed-out',()=>setUser(null))
    const timer=window.setInterval(()=>{if(Date.now()-last>3500)setConnected(false)},1000)
    return ()=>{stream.close();window.clearInterval(timer);setConnected(false)}
  },[user])
  const open=(row:Stroke)=>{setStroke(row);setTab('detail')}
  if(user===undefined)return <main>Loading dashboard…</main>
  if(!user)return <Login done={setUser}/>
  async function submit(action:Action, recipe?:Recipe) {
    const state=snap?.state
    if(!state?.epoch||!user||!connected)throw new Error('The simulator connection changed.')
    const row=await api<Command>('commands',{method:'POST',headers:{'Content-Type':'application/json','X-ETO-CSRF':user.csrf},
      body:JSON.stringify({cmd_id:crypto.randomUUID(),epoch:state.epoch,action,recipe:recipe?.id,revision:recipe?.revision,
        run_id:action==='stop_after_stroke'?state.run_id:undefined})})
    setSnap(old=>old&&!old.commands.some(cmd=>cmd.id===row.id)?{...old,commands:[row,...old.commands]}:old)
  }
  return <><header className="topbar"><div className="wordmark"><i/> VEEMAP <span>ETO &amp; Dose Tester</span></div>
    <div className="top-actions"><span className="environment">Simulator bench</span><span className="identity">{user.actor} · {user.role}</span>
      <button onClick={async()=>{await api('logout',{method:'POST',headers:{'X-ETO-CSRF':user.csrf}}).catch(()=>null);setUser(null);setSnap(undefined)}}>Sign out</button></div></header>
    <nav aria-label="Dashboard views">{[['live','Live test'],['analytics','Runs & analytics'],['detail','Stroke detail & audit']].map(([key,label])=>
      <button key={key} aria-current={tab===key?'page':undefined} onClick={()=>setTab(key)}>{label}</button>)}</nav>
    <main><Suspense fallback={<p className="empty">Loading reports…</p>}>{tab==='live'?<Live snap={snap} connected={connected} user={user} open={open} submit={submit}/>
      :tab==='analytics'?<Analytics recipes={snap?.recipes??[]} open={open} incomplete={!!(snap?.gaps.length||snap?.integrity_conflicts)}/>
      :<Detail stroke={stroke} open={open}/>}</Suspense></main></>
}
createRoot(document.getElementById('root')!).render(<App/>)
