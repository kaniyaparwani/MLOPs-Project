"""Single-agent workflow; actual LangGraph when available, identical offline node loop otherwise."""
from __future__ import annotations
from typing import TypedDict, Any
import time
from retail import DataError,RetailDataset
from planner import local_plan,validate_plan,PlanningError,UnsupportedQuestion,ClarificationNeeded
from analytics import run_tool,verify_result
from llm import GeminiClient
from runlog import event,run_id

MAX_ATTEMPTS=2

class State(TypedDict,total=False):
    plan:list[dict]; cursor:int; attempts:int; candidate:Any; results:list[dict]; errors:list[str]; trace:list[dict]; answer:str; model_note:str; status:str; mode:str

def _safe_message(e):
    return str(e) if isinstance(e,DataError) else 'The tool encountered an unexpected error. Check the data and try again.'

def run(ds: RetailDataset, question: str, *, key=None, model=None, use_gemini=False, allow_ml=False, previous=None, client=None, force_local=False, tool_runner=None) -> dict:
    rid=run_id(); start=time.monotonic(); backend='local-cpu nodes'; mode='local planning'
    if not force_local:
        try: from langgraph.graph import StateGraph,START,END; backend='LangGraph'
        except ImportError: pass
    if use_gemini and client is None:
        try: client=GeminiClient(key,model)
        except ValueError: client=None
    if not use_gemini: client=None
    execute_tool=tool_runner or run_tool
    event('agent_request',run_id=rid,backend=backend,mode='gemini requested' if use_gemini else 'local',row_count=len(ds.data))
    def add(s,stage,message,**extra):
        return s.get('trace',[])+[{'stage':stage,'message':message,**extra}]
    def plan_node(s):
        trace=add(s,'understand','Inspect available schema and requested metric, scope and output.'); errors=[]; chosen=[]
        try: local=local_plan(question,ds,previous,allow_ml=allow_ml)
        except ClarificationNeeded as e:
            return {'trace':trace+[{'stage':'clarify','message':str(e)}],'errors':[str(e)],'plan':[],'status':'clarification_required','mode':'local planning'}
        except UnsupportedQuestion as e:
            local=[]; errors=[str(e)]
            # Explicitly unsupported/disabled tasks are never delegated to an external model.
            if 'outside the proposal' in str(e) or 'approved tools only' in str(e) or not client:
                return {'trace':trace+[{'stage':'unsupported','message':str(e)}],'errors':errors,'plan':[],'status':'unsupported','mode':'local planning'}
        if client:
            try:
                external=validate_plan(client.plan(question,local,allow_ml),ds,allow_ml=allow_ml)
                if local and external!=local: raise PlanningError('Gemini plan differs from the verified local scope.')
                # A model-only interpretation is not trusted to invent filters or dates.
                if not local and any(x.get('filters') or x['tool']=='compare_months' for x in external): raise PlanningError('Model-only scope needs explicit clarification.')
                chosen=external; errors=[]; used='Gemini-assisted planning'; trace.append({'stage':'plan','message':'Gemini plan validated against the allowlist and available fields.'})
            except Exception as e:
                chosen=local; used='local fallback'; trace.append({'stage':'plan','message':'Gemini plan unavailable or rejected. Used verified local routing.'}); event('gemini_plan_fallback',run_id=rid,error_type=type(e).__name__)
        else:
            chosen=local; used='local planning'; trace.append({'stage':'plan','message':'Using deterministic local intent routing.'+( ' Gemini key unavailable.' if use_gemini else '')})
        if not chosen: return {'trace':trace,'errors':errors or ['No supported analysis plan.'],'plan':[],'status':'unsupported','mode':used}
        trace.append({'stage':'decompose','message':'Selected approved tools: '+', '.join(x['tool'] for x in chosen)})
        event('agent_plan',run_id=rid,mode=used,step_count=len(chosen))
        return {'plan':chosen,'cursor':0,'attempts':0,'results':[],'errors':[],'trace':trace,'status':'running','mode':used}
    def execute_node(s):
        step=s['plan'][s['cursor']]; attempt=s.get('attempts',0)+1; clock=time.monotonic()
        try:
            result=execute_tool(ds,step)
            event('tool_execution',run_id=rid,tool=step['tool'],attempt=attempt,status='completed',duration_ms=int((time.monotonic()-clock)*1000))
            return {'candidate':result,'attempts':attempt,'trace':add(s,'execute',step['tool']+f' completed (attempt {attempt}).',tool=step['tool'])}
        except Exception as e:
            # User-correctable data errors should not retry. Transient internal errors may retry once.
            msg=_safe_message(e); retryable=not isinstance(e,DataError)
            event('tool_execution',run_id=rid,tool=step['tool'],attempt=attempt,status='failed',error_type=type(e).__name__)
            return {'candidate':{'failure':msg,'retryable':retryable},'attempts':attempt,'trace':add(s,'execute',step['tool']+': '+msg,tool=step['tool'])}
    def verify_node(s):
        step=s['plan'][s['cursor']]; output=s['candidate']; err=output.get('failure') if isinstance(output,dict) else None; retryable=bool(isinstance(output,dict) and output.get('retryable'))
        if not err:
            try: verify_result(ds,step,output)
            except Exception as e: err=_safe_message(e); retryable=True
        if err:
            if retryable and s['attempts']<MAX_ATTEMPTS:
                return {'candidate':None,'trace':add(s,'decision','Validation failed; retrying the same approved step once.',tool=step['tool'])}
            return {'candidate':None,'cursor':s['cursor']+1,'attempts':0,'errors':s['errors']+[step['tool']+': '+err],'trace':add(s,'decision','Step failed; no substitute metric or scope was invented.',tool=step['tool'])}
        return {'candidate':None,'cursor':s['cursor']+1,'attempts':0,'results':s['results']+[output],'trace':add(s,'verify','Result structure and applicable numeric checks passed.',tool=step['tool'])}
    def explain_node(s):
        results=s.get('results',[]); errors=s.get('errors',[])
        status=('partial' if errors else 'completed') if results else s.get('status','failed')
        if not results and status=='running': status='failed'
        answer='\n\n'.join(f"{r['title']} — {r['scope']}: {r['explanation']}" for r in results)
        if errors: answer+=(('\n\n' if answer else '')+'Not completed: '+'; '.join(errors))
        if not answer: answer='No verified result was produced.'
        model_note=''; trace=add(s,'response','Prepared response using verified tool outputs.')
        if client and results:
            try:
                model_note=client.explain(question,results)
                trace.append({'stage':'response','message':'Optional Gemini qualitative note generated; deterministic values remain authoritative.'})
            except Exception as e:
                trace.append({'stage':'response','message':'Gemini explanation unavailable or rejected; verified local explanation retained.'}); event('gemini_explanation_fallback',run_id=rid,error_type=type(e).__name__)
        return {'answer':answer,'model_note':model_note,'trace':trace,'status':status}
    def next_node(s): return 'execute' if s.get('cursor',0)<len(s.get('plan',[])) else 'explain'
    initial={'plan':[],'cursor':0,'attempts':0,'results':[],'errors':[],'trace':[],'status':'running','mode':mode}
    if backend=='LangGraph':
        graph=StateGraph(State)
        for name,fn in [('plan',plan_node),('execute',execute_node),('verify',verify_node),('explain',explain_node)]: graph.add_node(name,fn)
        graph.add_edge(START,'plan'); graph.add_conditional_edges('plan',next_node,{'execute':'execute','explain':'explain'}); graph.add_edge('execute','verify'); graph.add_conditional_edges('verify',next_node,{'execute':'execute','explain':'explain'}); graph.add_edge('explain',END)
        s=graph.compile().invoke(initial,config={'recursion_limit':40})
    else:
        s=initial; s.update(plan_node(s)); guard=0
        while next_node(s)=='execute':
            guard+=1
            if guard>14: raise RuntimeError('Bounded workflow guard triggered.')
            s.update(execute_node(s)); s.update(verify_node(s))
        s.update(explain_node(s))
    event('agent_complete',run_id=rid,backend=backend,status=s['status'],result_count=len(s['results']),duration_ms=int((time.monotonic()-start)*1000))
    return {'run_id':rid,'backend':backend,'status':s['status'],'mode':s['mode'],'plan':s['plan'],'results':s['results'],'errors':s['errors'],'trace':s['trace'],'answer':s['answer'],'model_note':s.get('model_note','')}
