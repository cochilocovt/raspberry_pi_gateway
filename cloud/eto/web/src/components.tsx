import {type ReactNode} from 'react'
import {fmt,short,type Stroke} from './model'

export function Panel({title,detail,children}:{title:string;detail?:string;children:ReactNode}) {
  return <section className="panel"><div className="panel-title"><h2>{title}</h2><small>{detail}</small></div>{children}</section>
}
export function StrokeTable({rows,open}:{rows:Stroke[];open:(row:Stroke)=>void}) {
  return rows.length ? <div className="table-scroll"><table><thead><tr><th>Run / stroke</th><th>Force (N)</th><th>Dose (g)</th><th>Result</th></tr></thead>
    <tbody>{rows.map(row=><tr key={row.id}><td><button className="text-button" onClick={()=>open(row)}>{short(row.run_id)} / {row.stroke}</button></td>
    <td>{fmt(row.force_n)}</td><td>{fmt(row.dose_g)}</td><td>{row.priming?'Priming':row.reason||'Measured'}</td></tr>)}</tbody></table></div>
    : <p className="empty">No completed strokes in this view.</p>
}
