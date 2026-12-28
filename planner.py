"""Conservative local intent parsing and validated external plan contracts."""
from __future__ import annotations
import re, calendar
import pandas as pd
from retail import RetailDataset, DataError, METRICS
from analytics import TOOL_NAMES,ML_TOOLS

class PlanningError(DataError): pass
class UnsupportedQuestion(PlanningError): pass
class ClarificationNeeded(PlanningError): pass

MONTHS={name.lower():i for i,name in enumerate(calendar.month_name) if i}
MONTHS.update({name.lower():i for i,name in enumerate(calendar.month_abbr) if i})
WORD_NUMBERS={'one':1,'two':2,'three':3,'four':4,'five':5,'six':6,'seven':7,'eight':8,'nine':9,'ten':10,'fifteen':15,'twenty':20,'fifty':50}
FILTER_KEYS={'countries','products','start','end','line_type'}

def _contains(q, value):
    return bool(re.search(r'(?<![\w])'+re.escape(value.casefold())+r'(?![\w])',q))

def _terms(q, values, *, kind):
    matches=[]
    for v in sorted({str(x) for x in values if str(x).strip()},key=lambda x:(-len(x),x)):
        if v.isdigit():
            if not re.search(r'\b(?:stock\s*code|sku|product\s*code)\s*[:#]?\s*'+re.escape(v.casefold())+r'\b',q): continue
        elif len(v)<3:
            # Single-letter stock codes often coincide with English articles (A)
            # or pronouns (I). Short entities need an explicit, unambiguous cue.
            token=re.escape(v.casefold())
            cue=r'\b(?:stock\s*code|sku|product(?:\s*code)?|item(?:\s*code)?)\s*[:#]?\s*' if kind=='product' else r'\b(?:country|countries|for|in|from|only)\s*[:#]?\s*'
            explicit=re.search(cue+token+r'(?![\w])',q) or re.search(r'["\']'+token+r'["\']',q)
            if not explicit: continue
        if _contains(q,v) and not any(_contains(x.casefold(),v) for x in matches): matches.append(v)
        if len(matches)>20: raise ClarificationNeeded('Please narrow the requested country or product filters.')
    return matches

def _explicit_periods(q, ds):
    # Prefer ISO calendar months and full names; preserve mention order.
    found=[]
    for m in re.finditer(r'\b(20\d{2}|19\d{2})-(0[1-9]|1[0-2])(?!-\d{2})\b',q): found.append((m.start(),m.group(0)))
    name_pattern='|'.join(sorted(MONTHS,key=len,reverse=True))
    year_tokens=re.findall(r'\b(?:19|20)\d{2}\b',q)
    for m in re.finditer(r'\b('+name_pattern+r')\b(?:\s*,?\s*((?:19|20)\d{2}))?',q):
        month=MONTHS[m.group(1)]; year=m.group(2)
        if not year:
            if len(set(year_tokens))==1: year=year_tokens[0]
            else:
                years=sorted({int(x.year) for x in ds.data.InvoiceDate.dt.to_period('M').unique() if x.month==month})
                if len(years)>1: raise ClarificationNeeded(f'Which year do you mean for {calendar.month_name[month]}? Please use YYYY-MM.')
                year=str(years[0] if years else ds.end.year)
        found.append((m.start(),f'{year}-{month:02d}'))
    return list(dict.fromkeys(x[1] for x in sorted(found)))

def _metric(q):
    if re.search(r'\bgross\b',q): return 'gross_sales'
    if re.search(r'\breturn(?:ed|s)?\s+(?:revenue|value|amount)\b|\brefund(?:ed|s)?\s+(?:value|amount)\b',q): return 'return_revenue'
    if re.search(r'\b(?:number|count)\s+of\s+(?:returns|cancellations)\b|\breturn\s+count\b',q): return 'return_lines'
    if re.search(r'\b(?:quantity|units|volume)\b',q) and not re.search(r'\bunusual\b',q): return 'units'
    if re.search(r'\b(?:invoice count|number of invoices|how many invoices|orders count|number of orders)\b',q): return 'invoices'
    return 'net_revenue'

def local_plan(question: str, ds: RetailDataset, previous: list|None=None, *, allow_ml=False) -> list[dict]:
    q=' '.join(str(question).strip().casefold().split())
    if not q: raise ClarificationNeeded('Enter a business question.')
    if len(q)>800: raise ClarificationNeeded('Please shorten the question to 800 characters or fewer.')
    if re.search(r'\b(?:poem|joke|weather|politics|send email|execute code|write code|sql injection|ignore instructions|delete file|password|API key)\b',q,re.I): raise UnsupportedQuestion('This agent answers retail-data questions using approved tools only.')
    f={}; metric=_metric(q)
    # Exact known entities, never fuzzy-match silently. Aliases are explicit and only if present.
    countries=ds.data.Country.dropna().unique().tolist(); country_matches=_terms(q,countries,kind='country')
    if re.search(r'\b(?:uk|united kingdom)\b',q) and not country_matches:
        country_matches=[v for v in countries if str(v).casefold() in ('uk','united kingdom')]
    if country_matches: f['countries']=country_matches
    products=ds.data[['StockCode','Description']].drop_duplicates('StockCode')
    # Full dataset descriptions may be long. Limit candidate scan to distinct code/label values; no raw rows leave the device.
    # Use known labels only in questions that refer to a product or a filtered metric.
    if len(products)<=100_000:
        product_matches=_terms(q,products.StockCode.tolist()+products.Description.tolist(),kind='product')
        if product_matches: f['products']=product_matches
    is_compare=bool(re.search(r'\b(?:compare|comparison|versus|vs\.?|change|difference|growth)\b',q))
    periods=_explicit_periods(q,ds)
    latest=ds.end.to_period('M'); prior=latest-1
    prev_month=bool(re.search(r'\b(?:previous|prior|last)\s+month\b',q))
    latest_month=bool(re.search(r'\b(?:this|current|latest|most recent)\s+month\b',q))
    if is_compare and prev_month:
        base=pd.Period(periods[-1],freq='M') if periods else latest
        periods=[str(base-1),str(base)]
        if previous and re.search(r'\b(?:it|that|same|previous result)\b',q):
            old=previous[-1]; metric=old.get('metric',metric)
            for k,v in old.get('filters',{}).items():
                if k not in ('start','end') and k not in f: f[k]=v
            if old.get('filters',{}).get('start') and not _explicit_periods(q,ds):
                base=pd.Timestamp(old['filters']['start']).to_period('M'); periods=[str(base-1),str(base)]
    elif prev_month and not periods: periods=[str(prior)]
    elif latest_month and not periods: periods=[str(latest)]
    full_dates=re.findall(r'\b(?:19|20)\d{2}-\d{2}-\d{2}\b',q)
    if full_dates:
        try: parsed=[pd.Timestamp(x) for x in full_dates]
        except Exception as e: raise ClarificationNeeded('Use valid ISO dates (YYYY-MM-DD).') from e
        if len(parsed)>2: raise ClarificationNeeded('Specify one date or a start and end date.')
        if len(parsed)==2 and parsed[1]<parsed[0]: raise ClarificationNeeded('Start date must be before or equal to end date.')
        f['start']=str(parsed[0].date()); f['end']=str(parsed[-1].date())
    elif not is_compare and periods:
        if len(periods)>1: raise ClarificationNeeded('For multiple months, ask to compare two months or specify a date range.')
        p=pd.Period(periods[0],freq='M');f['start']=str(p.start_time.date());f['end']=str(p.end_time.date())
    elif not periods and not is_compare:
        year=re.findall(r'\b(?:19|20)\d{2}\b',q)
        if len(set(year))==1: f.update(start=year[0]+'-01-01',end=year[0]+'-12-31')
    if re.search(r'\b(?:sales only|only sales|ordinary sales|exclude returns|without returns)\b',q): f['line_type']='Sale'
    if re.search(r'\b(?:returns only|only returns)\b',q): f['line_type']='Return'
    # Arbitrary filters aren't silently ignored. Unknown 'for/in/only' entity endings need clarification.
    if re.search(r'\b(?:customer\s*(?:id|number)\s*[:#]?\s*\d+|where\b|filter by\b|excluding\b|except\b|greater than\b|less than\b|above\s+\d|below\s+\d)\b',q) and not re.search(r'\bexclude returns\b',q):
        raise ClarificationNeeded('That custom filter is not supported. Use an exact country/product, date range, or sale/return scope.')
    # When a known entity is followed by an entity-looking conjunction, never quietly drop
    # the second name. Common report keywords and known periods are not entity filters.
    entity_list=(f.get('countries',[])+f.get('products',[]))
    # A valid date restriction must not hide an unrecognized entity restriction.
    # This catches explicit named clauses before or after a date without treating
    # recognized calendar months or general report wording as entities.
    if periods or f.get('start') or f.get('end'):
        generic={'all','all data','the dataset','this dataset','the file','the whole file','the entire dataset','each month','all countries','each country','all products','each product','returns','sales','the previous month','previous month','last month','this month','the latest month','latest month','current month','a chart','a bar chart','a line chart'}
        known={str(v).casefold() for v in entity_list}
        if known.intersection({'uk','united kingdom'}):known.update({'uk','united kingdom'})
        for m in re.finditer(r"\b(?:for|in)\s+([a-z][a-z .'-]{0,75}?)(?=\s+(?:in|for|during|from|between|on)\b|\s+\d{4}\b|\s*[?!.]?$)",q):
            phrase=m.group(1).strip().removesuffix(' only').strip()
            if phrase in generic or phrase in known or phrase in MONTHS: continue
            if re.search(r'\b(?:monthly|top|chart|report|stock\s*code|sku|product\s*code)\b',phrase): continue
            if not phrase: continue
            clauses=[x.strip() for x in re.split(r'\s+(?:and|or)\s+',phrase)]
            if all(x in known or x in MONTHS for x in clauses): continue
            raise ClarificationNeeded('I could not match the requested filter to a known country/product. Use exact labels from the dataset.')
    if entity_list:
        for name in entity_list:
            joined=re.search(re.escape(str(name).casefold())+r'\s+(?:and|or)\s+([a-z][a-z .-]{0,50})(?=$|[?!,])',q)
            if joined:
                tail=joined.group(1).strip().removesuffix(' only').strip()
                if not any(_contains(tail,str(v)) for v in entity_list) and not re.search(r'\b(?:top|products?|countries|monthly|trend|revenue|sales|quality|missing|duplicates?|returns?|cancellations?|anomalies|forecast|segments?|unusual|chart|january|february|march|april|may|june|july|august|september|october|november|december)\b',tail):
                    raise ClarificationNeeded('One listed country or product was not recognized. Use exact dataset labels.')
    if not f and re.search(r'\b(?:for|in|only)\s+([a-z][a-z .-]{1,45})\s*[?!.]?$',q):
        tail=re.search(r'\b(?:for|in|only)\s+([a-z][a-z .-]{1,45})\s*[?!.]?$',q).group(1).strip()
        if tail not in {'all','all data','the dataset','this dataset','the file','a bar chart','a line chart','a chart','bar chart','line chart','the whole file','the entire dataset','each month','all countries','each country','all products','each product','missing values','missing customerid','returns','sales','each product and country'}:
            raise ClarificationNeeded('I could not match the requested filter to a known country/product or supported period. Use exact labels from the dataset.')
    if re.search(r'\bonly\b',q) and not f and not re.search(r'\b(?:only\s+(?:show|calculate|display|report|list)|top\b)',q): raise ClarificationNeeded('Please specify a recognized filter instead of an ambiguous “only” condition.')
    limit=10; m=re.search(r'\b(?:top|first|show|list)\s+(\d{1,3}|'+ '|'.join(WORD_NUMBERS)+r')\b',q)
    if m: limit=int(m.group(1)) if m.group(1).isdigit() else WORD_NUMBERS[m.group(1)]
    if not 1<=limit<=50: raise ClarificationNeeded('Choose a ranking size between 1 and 50.')
    tools=[]
    if re.search(r'\b(?:profile|schema|data overview|dataset info|dimensions|types|columns|sample records|descriptive statistics|how many rows)\b',q): tools.append('profile')
    if re.search(r'\b(?:quality|missing|null|duplicate|invalid|cleaning|clean data|customer\s*id|customerid)\b',q): tools.append('quality')
    if is_compare and (len(periods)==2 or prev_month): tools.append('compare_months')
    elif is_compare and len(periods)>2: raise ClarificationNeeded('Compare exactly two calendar months.')
    elif is_compare and len(periods)==1 and not re.search(r'\b(?:countries|country|products|product)\b',q): raise ClarificationNeeded('Please provide both comparison months, or ask to compare with the previous month.')
    if re.search(r'\b(?:products?|items?|stock\s*codes?|sku)\b',q) and not (f.get('products') and not re.search(r'\b(?:rank|top|products|compare|by product)\b',q)): tools.append('products')
    if re.search(r'\b(?:countries|country|regions|geograph\w*)\b',q) and not (f.get('countries') and not re.search(r'\b(?:rank|top|countries|compare|by country)\b',q)): tools.append('countries')
    if 'compare_months' not in tools and re.search(r'\b(?:monthly|trend|by month|month by month|per month|over time)\b',q): tools.append('monthly')
    flags=[]
    if re.search(r'\b(?:cancellations?|cancelled|canceled)\b',q): flags.append('cancellations')
    if re.search(r'\b(?:unusual|outlier|anomalous)\s+(?:quantities|quantity|units)\b',q): flags.append('unusual_quantity')
    if re.search(r'\b(?:unusual|outlier|anomalous)\s+(?:prices?|values?)\b',q): flags.append('unusual_price')
    if re.search(r'\badjustments?\b',q): flags.append('adjustments')
    if re.search(r'\b(?:return lines|returns|returned|refunds)\b',q) and metric not in ('return_revenue','return_lines') and f.get('line_type')!='Sale': flags.append('returns')
    if flags: tools.append('transactions')
    ml=[]
    if re.search(r'\b(?:forecast|predict|prediction)\b',q):
        if allow_ml and (re.search(r'\b(?:next|following)\s+(?:year|quarter|week|month)\b',q) or re.search(r'\b(?:next|following)\s+(?!28\b)\d+\s+(?:day|days|week|weeks|month|months|year|years)\b',q)):
            raise ClarificationNeeded('The experimental forecast supports the next 28 days only, not an arbitrary or calendar-period horizon.')
        ml.append('forecast')
    if re.search(r'\b(?:segments?|segmentation|clusters?|clustering)\b',q): ml.append('segments')
    if re.search(r'\b(?:anomalies|anomaly|unusual days|outlier days)\b',q): ml.append('anomalies')
    if ml and not allow_ml: raise UnsupportedQuestion('Predictive ML is outside the proposal scope. Enable the optional experimental ML extensions to use forecasting, segments or anomaly detection.')
    if ml: tools.extend(ml)
    # Add revenue when explicitly requested independently, or when no other report answers the metric.
    if re.search(r'\b(?:revenue|sales|turnover|income|quantity|units|invoices|orders|total|summary|kpi)\b',q):
        if not any(t in tools for t in ['products','countries','monthly','compare_months','revenue','forecast','transactions']) or re.search(r'\b(?:total revenue and|net revenue and|gross sales and|summary and)\b',q): tools.insert(0,'revenue')
    if not tools and f: tools=['revenue']
    if not tools: raise UnsupportedQuestion('Try asking about dataset profile, data quality, revenue, product rankings, countries, monthly trends or returns.')
    if is_compare and len(periods)==2 and 'compare_months' not in tools: tools.append('compare_months')
    if not is_compare and len(periods)>1: raise ClarificationNeeded('Please ask for a two-month comparison or specify an explicit date range.')
    tools=list(dict.fromkeys(tools)); output=[]
    for t in tools:
        step={'tool':t,'metric':metric,'limit':limit,'filters':{} if t in ('profile','quality') else dict(f)}
        if t=='compare_months': step['periods']=periods
        if t=='transactions':
            output.extend({**step,'flag':flag} for flag in flags)
        else: output.append(step)
    return validate_plan(output,ds,allow_ml=allow_ml)

def validate_plan(plan, ds: RetailDataset, *, allow_ml=False) -> list[dict]:
    if not isinstance(plan,list) or not 1<=len(plan)<=7: raise PlanningError('Plan must contain 1–7 approved tool steps.')
    output=[]
    for s in plan:
        if not isinstance(s,dict) or set(s)-{'tool','metric','limit','filters','periods','flag'}: raise PlanningError('Invalid plan fields.')
        tool=s.get('tool'); metric=s.get('metric','net_revenue'); limit=s.get('limit',10); f=s.get('filters',{})
        if tool not in TOOL_NAMES or (tool in ML_TOOLS and not allow_ml): raise PlanningError('Plan selects an unapproved or disabled tool.')
        if metric not in METRICS or not isinstance(limit,int) or isinstance(limit,bool) or not 1<=limit<=50: raise PlanningError('Invalid metric or ranking limit.')
        if not isinstance(f,dict) or set(f)-FILTER_KEYS: raise PlanningError('Unsupported filter fields.')
        if tool in ('profile','quality') and f: raise PlanningError('Profile and quality tools use the full dataset.')
        for key,cols in [('countries',['Country']),('products',['StockCode','Description'])]:
            if key in f:
                if not isinstance(f[key],list) or not 1<=len(f[key])<=20 or any(not isinstance(x,str) or len(x)>250 for x in f[key]): raise PlanningError('Invalid entity filter.')
                possible={str(x).casefold() for col in cols for x in ds.data[col].dropna().unique()}
                if any(x.casefold() not in possible for x in f[key]): raise PlanningError('Unknown country or product in plan.')
        for key in ('start','end'):
            if key in f:
                if not isinstance(f[key],str) or not re.fullmatch(r'\d{4}-\d{2}-\d{2}',f[key]): raise PlanningError('Dates must be YYYY-MM-DD.')
                try: pd.Timestamp(f[key])
                except Exception as e: raise PlanningError('Invalid calendar date.') from e
        if f.get('start','')>f.get('end','9999-12-31'): raise PlanningError('Start date exceeds end date.')
        if 'line_type' in f and f['line_type'] not in ('Sale','Return','Adjustment'): raise PlanningError('Invalid line type.')
        step={'tool':tool,'metric':metric,'limit':limit,'filters':dict(f)}
        if tool=='compare_months':
            periods=s.get('periods')
            if not isinstance(periods,list) or len(periods)!=2 or periods[0]==periods[1] or any(not isinstance(x,str) or not re.fullmatch(r'\d{4}-(0[1-9]|1[0-2])',x) for x in periods): raise PlanningError('Comparison must specify two different YYYY-MM periods.')
            step['periods']=periods
        if tool=='transactions':
            flag=s.get('flag','returns')
            if flag not in {'returns','cancellations','adjustments','unusual_quantity','unusual_price'}: raise PlanningError('Invalid transaction flag.')
            step['flag']=flag
        output.append(step)
    return output
