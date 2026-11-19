export type Recipe = {id:number; revision:number; name:string; strokes:number; force:number[]; dose:number[]}
export type User = {actor:string; role:'viewer'|'operator'; csrf:string}
export type Action = 'select_recipe'|'start_test'|'stop_after_stroke'
export type Command = {id:string; actor:string; status:string; reason?:string; action:Action; updated_at:string}
export type Stroke = {id:string; run_id:string; stroke:number; ts:string; recipe:number; revision:number; calibration:string; priming:boolean;
  force_n:number|null; dose_g:number|null; reason:string; trace:number[][]}
export type Machine = {online:boolean; plc:boolean; fresh:boolean; armed:boolean; fault:boolean; clock_bad:boolean; mode?:string; phase?:string;
  recipe?:number; run_id?:string; epoch?:string; stroke?:number; total?:number; ready?:boolean; stopping?:boolean}
export type Snapshot = {state:Machine; commands:Command[]; recent:Stroke[]; gaps:{id:string; first:number; last:number}[]; recipes:Recipe[]; integrity_conflicts:number}
export type Metric = {n:number; mean:number|null; sd:number|null; limits:number[]|null; moving_mean:number|null; moving_upper:number|null; unit:string;
  points:{stroke:number; run_id:string; value:number; moving:number|null}[]}
export type Group = {recipe:number; revision:number; calibration:string; attempted:number; priming:number; invalid:number; in_limit:number;
  out_of_limit:number; force_in_limit:number; dose_in_limit:number; paired:number[][]; force:Metric; dose:Metric}
export type Analysis = {groups:Group[]; rows:Stroke[]}
export type Run = {run_id:string; kind:string; reason:string; ts:string; recipe:number; revision:number}
export type Audit = {command_id:string; actor:string; action:Action; status:string; reason:string; evidence:string; at:string}
export const actions = {select_recipe:'Select recipe',start_test:'Start test',stop_after_stroke:'Stop after this stroke'}
export const statuses:Record<string,string> = {sent:'Sent',accepted:'Accepted',confirmed:'Confirmed',rejected:'Rejected',unknown:'Outcome unknown',expired:'Expired',already_complete:'Already complete'}
export const fmt = (v?:number|null) => v == null ? '—' : v.toFixed(2)
export const clock = (v:string) => new Date(v).toLocaleString([], {dateStyle:'short',timeStyle:'medium'})
export const short = (v?:string) => v?.slice(0,8) ?? '—'
export const title = (v:string) => v[0].toUpperCase()+v.slice(1)
export async function api<T>(path:string, options?:RequestInit):Promise<T> {
  const res = await fetch('/api/'+path, options)
  if (!res.ok) {
    const {detail} = await res.json().catch(() => ({}))
    throw new Error(typeof detail === 'string' ? detail : 'Could not complete this request.')
  }
  return res.json()
}
