import {useEffect,useState} from 'react'
import {axis,axes,Chart} from './chart'
import {Panel,StrokeTable} from './components'
import {actions,api,clock,fmt,short,statuses,type Analysis,type Audit,type Metric,type Recipe,type Run,type Stroke} from './model'

function MetricPanel({label,metric,spec}:{label:string;metric:Metric;spec?:number[]}) {
  const values=metric.points.map(p=>p.value)
  const min=values.length?Math.min(...values):0,max=values.length?Math.max(...values):0
  const bins=values.length?(min===max?1:8):0, size=(max-min)/8||1
  const counts=Array<number>(bins).fill(0)
  values.forEach(v=>counts[Math.min(bins-1,Math.floor((v-min)/size))]++)
  const measured:(number|null)[]=[], moving:(number|null)[]=[], categories:string[]=[]
  for(const point of metric.points){
    if(measured.length&&point.moving===null){measured.push(null);moving.push(null);categories.push('')}
    measured.push(point.value);moving.push(point.moving);categories.push(short(point.run_id)+'/'+point.stroke)
  }
  function trend(data:(number|null)[],limits:number[],center:number|null,recipeLimits:number[]=[]){
    return {...axes,tooltip:{trigger:'axis'},xAxis:{type:'category',data:categories,axisLabel:{show:false}},
      yAxis:{...axis(metric.unit),scale:true},series:[{type:'line',data,showSymbol:data.length<55,
        markLine:{symbol:'none',label:{show:false},data:[...limits.map(yAxis=>({yAxis,name:'Control limit'})),
          ...(center===null?[]:[{yAxis:center,name:'Center'}]),...recipeLimits.map(yAxis=>({yAxis,name:'Recipe limit',lineStyle:{color:'#af643e'}}))]}}]}
  }
  return <Panel title={label} detail={metric.n+' valid measurements'}>
    <div className="stats"><span>Mean <b>{fmt(metric.mean)} {metric.unit}</b></span><span>Sample SD <b>{fmt(metric.sd)} {metric.unit}</b></span></div>
    <div className="chart-row"><div><h3>Individuals</h3><Chart label={label+' individuals'} option={trend(measured,metric.limits??[],metric.mean,spec)}/></div>
      <div><h3>Moving range</h3><Chart label={label+' moving range'} option={trend(moving,metric.moving_upper===null?[]:[0,metric.moving_upper],metric.moving_mean)}/></div>
      <div><h3>Distribution</h3><Chart label={label+' histogram'} option={{...axes,tooltip:{},xAxis:{type:'category',data:counts.map((_,i)=>fmt(min+size*i))},
        yAxis:{...axis('Count'),minInterval:1},series:[{type:'bar',data:counts}]}}/></div></div>
  </Panel>
}

export function Analytics({recipes,open,incomplete}:{recipes:Recipe[];open:(row:Stroke)=>void;incomplete:boolean}) {
  const [filter,setFilter]=useState({recipe:'',revision:'',start:'',end:'',run_id:''})
  const [data,setData]=useState<Analysis>()
  const [runs,setRuns]=useState<Run[]>([])
  const [counter,setCounter]=useState(0)
  const [error,setError]=useState('')
  const query=new URLSearchParams(Object.entries(filter).filter(([,value])=>!!value)).toString()
  useEffect(()=>{
    let canceled=false
    setError('');setData(undefined)
    api<Analysis>('analytics?'+query).then(value=>{if(!canceled)setData(value)}).catch(e=>{if(!canceled)setError(e.message)})
    return ()=>{canceled=true}
  },[query,counter])
  useEffect(()=>{api<Run[]>('runs').then(setRuns).catch(e=>setError(e.message))},[counter])
  const finished=new Map(runs.filter(r=>r.kind==='run_ended').map(r=>[r.run_id,r.reason]))
  return <><div className="page-heading"><div><h1>Runs &amp; analytics</h1><p>Synthetic force and dose by recipe revision</p></div>
    <button onClick={()=>setCounter(n=>n+1)}>Refresh</button></div>
    {incomplete&&<p className="alert">History contains missing or conflicting records. Treat the reports as incomplete.</p>}
    <div className="filters"><label>Recipe revision<select value={filter.recipe} onChange={e=>setFilter({...filter,recipe:e.target.value,
      revision:String(recipes.find(r=>r.id===Number(e.target.value))?.revision??''),run_id:''})}>
      <option value="">All recipes</option>{recipes.map(r=><option key={r.id} value={r.id}>{r.name} · rev {r.revision}</option>)}</select></label>
    <label>From (UTC)<input type="date" value={filter.start} onChange={e=>setFilter({...filter,start:e.target.value})}/></label>
    <label>Through (UTC)<input type="date" value={filter.end} onChange={e=>setFilter({...filter,end:e.target.value})}/></label>
    <label>Run<select value={filter.run_id} onChange={e=>setFilter({...filter,run_id:e.target.value})}><option value="">All runs</option>
      {runs.filter(r=>r.kind==='run_started'&&(!filter.recipe||r.recipe===Number(filter.recipe))).map(r=>
        <option key={r.run_id} value={r.run_id}>{short(r.run_id)} · {clock(r.ts)} · {finished.get(r.run_id)??'open'}</option>)}</select></label>
    <a className="button" href={'/api/export?'+query}>Export CSV</a></div>
    {error&&<p className="alert" role="alert">{error}</p>}
    {!error&&!data&&<p className="empty">Loading results…</p>}
    {data&&!data.rows.length&&<p className="empty">No strokes match these filters.</p>}
    {data?.groups.map(g=>{
      const recipe=recipes.find(r=>r.id===g.recipe&&r.revision===g.revision)
      return <section className="analytics-group" key={[g.recipe,g.revision,g.calibration].join(':')}>
        <h2>{recipe?.name??'Recipe '+g.recipe} <small>Rev {g.revision} · {g.calibration}</small></h2>
        <div className="stats quality"><span>Test attempts <b>{g.attempted}</b></span><span>Both in limit <b>{g.in_limit}</b></span>
          <span>Outside limit <b>{g.out_of_limit}</b></span><span>Invalid <b>{g.invalid}</b></span><span>Priming <b>{g.priming}</b></span>
          <span>Force in limit <b>{g.force_in_limit}/{g.force.n}</b></span><span>Dose in limit <b>{g.dose_in_limit}/{g.dose.n}</b></span></div>
        <MetricPanel label="Peak force" metric={g.force} spec={recipe?.force}/><MetricPanel label="Net dose" metric={g.dose} spec={recipe?.dose}/>
        <Panel title="Force vs. dose" detail="Paired valid results"><Chart label="Force versus dose scatter plot" option={{
          ...axes,tooltip:{},xAxis:{...axis('N'),scale:true},yAxis:{...axis('g'),scale:true},series:[{type:'scatter',data:g.paired,symbolSize:7}]}}/></Panel>
      </section>
    })}
    {!!data?.rows.length&&<Panel title="Stroke results" detail={'Showing '+Math.min(data.rows.length,100)+' of '+data.rows.length}>
      <StrokeTable rows={data.rows.slice(0,100)} open={open}/></Panel>}
  </>
}
export function Detail({stroke,open}:{stroke?:Stroke;open:(row:Stroke)=>void}) {
  const [audit,setAudit]=useState<Audit[]>([])
  const [rows,setRows]=useState<Stroke[]>([])
  const [overlay,setOverlay]=useState('')
  const [error,setError]=useState('')
  const [refresh,setRefresh]=useState(0)
  useEffect(()=>{api<Audit[]>('audit').then(setAudit).catch(e=>setError(e.message))},[refresh])
  useEffect(()=>{
    if(!stroke)return
    let canceled=false
    setRows([]);setOverlay('')
    api<Analysis>('analytics?run_id='+stroke.run_id).then(res=>{if(!canceled)setRows(res.rows)}).catch(e=>{if(!canceled)setError(e.message)})
    return ()=>{canceled=true}
  },[stroke?.run_id])
  const comparison=rows.find(r=>r.id===overlay&&r.id!==stroke?.id)
  const peak=stroke?.trace.find(p=>p[1]===stroke.force_n)
  return <><div className="page-heading"><div><h1>Stroke detail &amp; audit</h1><p>Inspect simulator evidence and operator requests</p></div>
    <button onClick={()=>setRefresh(n=>n+1)}>Refresh audit</button></div>
    {error&&<p className="alert" role="alert">{error}</p>}
    <Panel title="Force versus position" detail="Synthetic trace">
      {stroke?<><div className="stats"><span>Run <b>{short(stroke.run_id)}</b></span><span>Stroke <b>{stroke.stroke}</b></span>
        <span>Peak <b>{fmt(stroke.force_n)} N</b></span><span>Dose <b>{fmt(stroke.dose_g)} g</b></span></div>
        <label className="overlay">Overlay a comparable stroke<select value={comparison?.id??''} onChange={e=>setOverlay(e.target.value)}>
          <option value="">None</option>{rows.filter(r=>r.id!==stroke.id&&r.trace.length&&r.priming===stroke.priming).map(r=>
            <option key={r.id} value={r.id}>Stroke {r.stroke}</option>)}</select></label>
        {stroke.trace.length?<Chart label="Synthetic force by position, with peak marker" option={{...axes,tooltip:{trigger:'axis'},
          xAxis:axis('mm'),yAxis:axis('N'),legend:{top:0},series:[{type:'line',name:'Stroke '+stroke.stroke,data:stroke.trace},
            ...(peak?[{type:'scatter',name:'Peak',data:[peak],symbolSize:13}]:[]),
            ...(comparison?[{type:'line',name:'Stroke '+comparison.stroke,data:comparison.trace}]:[])]}}/>
          :<p className="empty">This stroke has no valid force trace.</p>}<StrokeTable rows={rows.slice(0,40)} open={open}/>
      </>:<p className="empty">Open a stroke from Live Test or Runs &amp; Analytics.</p>}
    </Panel><Panel title="Command audit">{audit.length?<div className="table-scroll"><table><thead><tr>
      <th>Time</th><th>Operator</th><th>Action</th><th>Outcome</th><th>Evidence</th></tr></thead><tbody>
      {audit.map((row,index)=><tr key={row.command_id+index}><td>{clock(row.at)}</td><td>{row.actor}</td><td>{actions[row.action]}</td>
        <td>{statuses[row.status]}{row.reason?' · '+row.reason:''}</td><td title={row.evidence||undefined}>{short(row.command_id)}{row.evidence?' · '+row.evidence.split(':').at(-1):''}</td></tr>)}
      </tbody></table></div>:<p className="empty">No operator requests recorded.</p>}</Panel></>
}
