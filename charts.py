"""Matplotlib charts in the full app; lightweight SVG fallback with identical verified data."""
from __future__ import annotations
import io, html, math

def chart_bytes(result):
    cfg=result.get('chart'); rows=result.get('rows',[])
    if not cfg or not rows: return None
    labels=[str(r[cfg['label']]) for r in rows]; values=[r[cfg['value']] for r in rows]
    pairs=[(l,float(v)) for l,v in zip(labels,values) if isinstance(v,(int,float)) and math.isfinite(v)]
    if not pairs: return None
    labels,values=map(list,zip(*pairs)); title=result['title']; metric=cfg['value'].replace('_',' ')
    try:
        import matplotlib
        matplotlib.use('Agg')
        from matplotlib.figure import Figure
        fig=Figure(figsize=(9,max(3.6,min(13,len(labels)*.27+1.7))),layout='constrained',facecolor='white'); ax=fig.subplots()
        if cfg['type']=='line':
            ax.plot(range(len(values)),values,marker='o' if len(values)<=24 else None,color='#177F78',linewidth=2); step=max(1,math.ceil(len(labels)/12)); ax.set_xticks(range(0,len(labels),step),labels[::step],rotation=35,ha='right'); ax.set_ylabel(metric)
        else:
            ax.barh(range(len(values)),values,color=['#177F78' if v>=0 else '#B85B50' for v in values]); ax.set_yticks(range(len(labels)),[x if len(x)<=38 else x[:35]+'…' for x in labels]); ax.invert_yaxis(); ax.set_xlabel(metric)
        ax.axhline(0,color='#AAB5C1',linewidth=.6) if cfg['type']=='line' else ax.axvline(0,color='#AAB5C1',linewidth=.6)
        ax.grid(axis='y' if cfg['type']=='line' else 'x',alpha=.18); ax.set_title(title,loc='left',fontsize=13,fontweight='bold')
        for spine in ('top','right'): ax.spines[spine].set_visible(False)
        buf=io.BytesIO(); fig.savefig(buf,format='png',dpi=140,bbox_inches='tight'); return ('image/png',buf.getvalue(),'png')
    except Exception:
        # A missing or broken optional rendering backend must not invalidate verified data.
        return ('image/svg+xml',_svg(labels,values,title,metric,cfg['type']).encode('utf-8'),'svg')

def _svg(labels,values,title,metric,kind):
    # SVG contains escaped labels only; no external assets, scripts, or markup from data.
    esc=lambda x:html.escape(str(x),quote=True)
    w=820; h=max(300,min(1600,100+len(labels)*32)) if kind!='line' else 350
    x0,x1=245,780; y0,y1=68,h-40; lo=min(0,min(values)); hi=max(0,max(values)); span=hi-lo or 1
    out=[f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}"><rect width="100%" height="100%" fill="white"/><g font-family="Arial,sans-serif" font-size="13" fill="#25364A"><text x="20" y="29" font-size="19" font-weight="bold">{esc(title)}</text><text x="20" y="49" fill="#65758B">{esc(metric)}</text>']
    if kind=='line':
        x0=65; y1=h-50; xx=lambda i:x0+(x1-x0)*i/max(1,len(values)-1); yy=lambda v:y1-(v-lo)/span*(y1-y0)
        for i in range(5):
            val=lo+span*i/4; y=yy(val); out.append(f'<line x1="{x0}" x2="{x1}" y1="{y:.1f}" y2="{y:.1f}" stroke="#E3E8EC"/><text x="57" y="{y+4:.1f}" text-anchor="end">{val:,.0f}</text>')
        out.append('<polyline fill="none" stroke="#177F78" stroke-width="3" points="'+' '.join(f'{xx(i):.1f},{yy(v):.1f}' for i,v in enumerate(values))+'"/>')
        stride=max(1,math.ceil(len(labels)/10))
        for i,(l,v) in enumerate(zip(labels,values)):
            if len(labels)<=24: out.append(f'<circle cx="{xx(i):.1f}" cy="{yy(v):.1f}" r="4" fill="#177F78"/>')
            if i%stride==0: out.append(f'<text x="{xx(i):.1f}" y="{h-23}" text-anchor="middle">{esc(l)}</text>')
    else:
        xx=lambda v:x0+(v-lo)/span*(x1-x0); zero=xx(0); dy=(y1-y0)/len(labels)
        out.append(f'<line x1="{zero:.1f}" x2="{zero:.1f}" y1="{y0}" y2="{y1}" stroke="#B2BEC9"/>')
        for i,(l,v) in enumerate(zip(labels,values)):
            y=y0+i*dy; x=xx(v); label=l[:30]+('…' if len(l)>30 else ''); out.append(f'<text x="{x0-10}" y="{y+dy*.64:.1f}" text-anchor="end">{esc(label)}</text><rect x="{min(zero,x):.1f}" y="{y+dy*.16:.1f}" width="{abs(x-zero):.1f}" height="{dy*.67:.1f}" rx="3" fill="{"#177F78" if v>=0 else "#B85B50"}"/>')
        for i in range(5):
            val=lo+span*i/4;out.append(f'<text x="{xx(val):.1f}" y="{h-17}" text-anchor="middle">{val:,.0f}</text>')
    return ''.join(out)+'</g></svg>'
