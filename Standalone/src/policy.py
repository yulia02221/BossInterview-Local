"""Pacing preferences for client-owned tasks."""
from copy import deepcopy
class PolicyError(RuntimeError):pass
FALLBACK={'presets':{'conservative':dict(label='保守',interval_min=90,interval_max=240,browse_before_greet=True,browse_duration_min=20,browse_duration_max=40,send_max_attempts=2,send_retry_delay_seconds=2,day_off_probability=0.1),
'standard':dict(label='标准',interval_min=60,interval_max=180,browse_before_greet=True,browse_duration_min=15,browse_duration_max=30,send_max_attempts=2,send_retry_delay_seconds=2,day_off_probability=0.05)},
'default_preset':'conservative','daily_limit_max':200,'monitor':dict(interval=30,max_resume_sends_per_cycle=5,chat_url='https://www.zhipin.com/web/geek/chat'),'follow_up':dict(interval_hours=48)}
def fetch(force=False):return deepcopy(FALLBACK)
def apply(config):
    merged=dict(config)
    t=dict(config.get('throttle',{}))
    key=t.get('preset','')
    if key not in FALLBACK['presets']:key=FALLBACK['default_preset']
    t.update({k:v for k,v in FALLBACK['presets'][key].items() if k!='label'})
    t.update(preset=key,daily_limit=max(1,min(200,int(t.get('daily_limit',30)))))
    merged['throttle']=t
    for name in ('monitor','follow_up'):
        merged[name]={**config.get(name,{}),**FALLBACK[name]}
    return merged
