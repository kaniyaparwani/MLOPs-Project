"""Privacy-minimized rotating JSONL operational logs (no prompts, rows, keys or raw errors)."""
from __future__ import annotations
import json,logging,os,uuid
from datetime import datetime,timezone
from logging.handlers import RotatingFileHandler
from pathlib import Path

_LOGGER=logging.getLogger('retail_analyst'); _LOGGER.propagate=False; _LOGGER.setLevel(logging.INFO)
FIELDS={'run_id','backend','mode','tool','row_count','step_count','result_count','status','attempt','error_type','duration_ms','file_type','duplicates_removed','invalid_rows_removed','model'}

def configure(path=None):
    if _LOGGER.handlers: return
    target=Path(path or os.getenv('RETAIL_LOG_PATH',str(Path(__file__).parent/'logs'/'agent.jsonl')))
    try:
        target.parent.mkdir(parents=True,exist_ok=True); h=RotatingFileHandler(target,maxBytes=1_000_000,backupCount=2,encoding='utf-8'); h.setFormatter(logging.Formatter('%(message)s')); _LOGGER.addHandler(h)
    except OSError: _LOGGER.addHandler(logging.NullHandler())

def event(name,**fields):
    configure(); allowed={k:v for k,v in fields.items() if k in FIELDS and isinstance(v,(str,int,float,bool,type(None)))}
    _LOGGER.info(json.dumps({'ts':datetime.now(timezone.utc).isoformat(),'event':name,**allowed},ensure_ascii=True))

def run_id(): return uuid.uuid4().hex
