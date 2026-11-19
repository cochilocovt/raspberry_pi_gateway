import {useEffect,useRef} from 'react'
import {init,use,type EChartsCoreOption} from 'echarts/core'
import {BarChart,LineChart,ScatterChart} from 'echarts/charts'
import {GridComponent,LegendComponent,TooltipComponent,MarkLineComponent} from 'echarts/components'
import {CanvasRenderer} from 'echarts/renderers'
use([BarChart,LineChart,ScatterChart,GridComponent,LegendComponent,TooltipComponent,MarkLineComponent,CanvasRenderer])

export function Chart({option,label}:{option:EChartsCoreOption;label:string}) {
  const host=useRef<HTMLDivElement>(null)
  const chart=useRef<ReturnType<typeof init>|null>(null)
  useEffect(()=>{
    const element=host.current!
    const instance=init(element)
    chart.current=instance
    const resize=new ResizeObserver(()=>instance.resize())
    resize.observe(element)
    return ()=>{resize.disconnect();instance.dispose();chart.current=null}
  },[])
  useEffect(()=>chart.current?.setOption(option,{notMerge:true}),[option])
  return <div className="chart" ref={host} role="img" aria-label={label}/>
}
export const axes = {color:['#137b62','#af643e','#456ca4','#a25283'],grid:{left:50,right:24,bottom:34,top:38}}
export const axis = (name:string) => ({type:'value',name,splitLine:{lineStyle:{color:'#e1ebe4'}}})
