"""Offline desktop fallback for computers that disallow local HTTP sockets."""
from __future__ import annotations
import os,queue,threading,tkinter as tk
from tkinter import ttk,filedialog,messagebox
from pathlib import Path
from retail import demo_dataset,load_dataset,DataError
from reports import dashboard,cleaned_csv,report_zip
from agent import run
from runlog import event

def fmt(v):
    if v is None:return '—'
    if isinstance(v,float):return f'{v:,.2f}'
    if isinstance(v,int):return f'{v:,}'
    return str(v)

class Desktop:
    def __init__(self,root):
        self.root=root;self.ds=None;self.latest=None;self.work=queue.Queue();self.busy=False
        root.title('Autonomous Retail Data Analyst');root.geometry('1120x740');root.minsize(850,590)
        style=ttk.Style(root);style.theme_use('clam');style.configure('Title.TLabel',font=('Segoe UI',19,'bold'),foreground='#173a44');style.configure('Heading.TLabel',font=('Segoe UI',11,'bold'),foreground='#173a44');style.configure('TButton',padding=7);style.configure('Treeview',rowheight=26);style.configure('Accent.TButton',background='#087d75',foreground='white')
        header=ttk.Frame(root,padding=15);header.pack(fill='x');ttk.Label(header,text='Autonomous Retail Data Analyst',style='Title.TLabel').pack(side='left');self.badge=ttk.Label(header,text='No dataset loaded');self.badge.pack(side='right')
        self.tabs=ttk.Notebook(root);self.tabs.pack(fill='both',expand=True,padx=15,pady=(0,8));self.pages={}
        for name in ['Home / Upload','Data Overview','Data Quality','Sales Analysis','Ask the Agent','Agent Activity','Download Results']:
            page=ttk.Frame(self.tabs,padding=15);self.tabs.add(page,text=name);self.pages[name]=page
        self.status=tk.StringVar(value='Offline desktop mode • Same validated analysis engine • No local web server required.');ttk.Label(root,textvariable=self.status,padding=(15,7)).pack(fill='x')
        home=self.pages['Home / Upload'];ttk.Label(home,text='Upload retail transactions or use the bundled demo.',style='Heading.TLabel').pack(anchor='w');ttk.Label(home,text='Required columns: InvoiceNo, StockCode, Description, Quantity, InvoiceDate, UnitPrice, CustomerID, Country',wraplength=900).pack(anchor='w',pady=12)
        self.dedup=tk.BooleanVar(value=False);self.dayfirst=tk.BooleanVar(value=False);ttk.Checkbutton(home,text='Remove normalized duplicate rows',variable=self.dedup).pack(anchor='w');ttk.Checkbutton(home,text='Parse ambiguous dates day-first',variable=self.dayfirst).pack(anchor='w');buttons=ttk.Frame(home);buttons.pack(anchor='w',pady=15);ttk.Button(buttons,text='Load demo data',command=lambda:self.load(None),style='Accent.TButton').pack(side='left',padx=(0,8));ttk.Button(buttons,text='Choose CSV / XLSX',command=self.choose).pack(side='left');self.home_info=ttk.Label(home,text='No data loaded.',wraplength=900);self.home_info.pack(anchor='w',pady=18)
        self.overview=self.pages['Data Overview'];self.quality=self.pages['Data Quality'];self.sales=self.pages['Sales Analysis'];self.activity=self.pages['Agent Activity'];self.downloads=self.pages['Download Results']
        ask=self.pages['Ask the Agent'];ttk.Label(ask,text='Business question',style='Heading.TLabel').pack(anchor='w');self.question=tk.Text(ask,height=3,wrap='word',font=('Segoe UI',11));self.question.pack(fill='x',pady=6);self.question.insert('1.0','Show monthly revenue and top five products');self.gemini=tk.BooleanVar();self.ml=tk.BooleanVar();settings=ttk.Frame(ask);settings.pack(fill='x');ttk.Checkbutton(settings,text='Enable Gemini (question + aggregates sent to Google)',variable=self.gemini).pack(side='left');ttk.Checkbutton(settings,text='Experimental ML tools',variable=self.ml).pack(side='left',padx=12);keyrow=ttk.Frame(ask);keyrow.pack(fill='x',pady=5);ttk.Label(keyrow,text='Optional API key:').pack(side='left');self.key=ttk.Entry(keyrow,show='*',width=25);self.key.pack(side='left',padx=5);ttk.Label(keyrow,text='Model:').pack(side='left');self.model=ttk.Entry(keyrow,width=25);self.model.insert(0,'gemini-2.5-flash');self.model.pack(side='left',padx=5);self.runbutton=ttk.Button(ask,text='Run verified analysis',command=self.ask,style='Accent.TButton');self.runbutton.pack(anchor='w',pady=7)
        self.result_tabs=ttk.Notebook(ask);self.result_tabs.pack(fill='both',expand=True)
        ttk.Label(self.downloads,text='Export local evidence',style='Heading.TLabel').pack(anchor='w');ttk.Button(self.downloads,text='Save cleaned CSV',command=self.export_data).pack(anchor='w',pady=10);ttk.Button(self.downloads,text='Save report ZIP (tables, charts, plan, trace)',command=self.export_report).pack(anchor='w');ttk.Label(self.downloads,text='The report contains verified values and the cleaning audit; no API key is exported.',wraplength=750).pack(anchor='w',pady=15)
        self.render();event('app_startup',backend='offline desktop')
    def wipe(self,parent):
        for c in parent.winfo_children():c.destroy()
    def table(self,parent,rows,height=8):
        if not rows:ttk.Label(parent,text='No matching rows.').pack(anchor='w');return
        box=ttk.Frame(parent);box.pack(fill='both',expand=True,pady=4);cols=list(rows[0]);tree=ttk.Treeview(box,columns=cols,show='headings',height=height);vs=ttk.Scrollbar(box,orient='vertical',command=tree.yview);hs=ttk.Scrollbar(box,orient='horizontal',command=tree.xview);tree.configure(yscrollcommand=vs.set,xscrollcommand=hs.set);tree.grid(row=0,column=0,sticky='nsew');vs.grid(row=0,column=1,sticky='ns');hs.grid(row=1,column=0,sticky='ew');box.rowconfigure(0,weight=1);box.columnconfigure(0,weight=1)
        for col in cols:tree.heading(col,text=col.replace('_',' '));tree.column(col,width=max(110,min(250,len(col)*9+35)),stretch=True)
        for row in rows[:500]:tree.insert('', 'end',values=[fmt(row.get(c)) for c in cols])
    def heading(self,parent,text):ttk.Label(parent,text=text,style='Heading.TLabel').pack(anchor='w',pady=(7,3))
    def text(self,parent,text,height=4):
        w=tk.Text(parent,height=height,wrap='word',font=('Segoe UI',10),relief='flat',background='#f4f8f8');w.insert('1.0',text);w.configure(state='disabled');w.pack(fill='x',pady=5)
    def draw_chart(self,parent,rows,label,key,line=False):
        values=[(str(r[label]),float(r[key])) for r in rows if isinstance(r.get(key),(int,float))]
        if not values:return
        canvas=tk.Canvas(parent,height=180,background='white',highlightthickness=1,highlightbackground='#d8e2e7');canvas.pack(fill='x',pady=5)
        def draw(_=None):
            canvas.delete('all');w=max(300,canvas.winfo_width());h=180;lo=min(0,min(v for _,v in values));hi=max(0,max(v for _,v in values));span=hi-lo or 1;x0=45;x1=w-20;y0=20;y1=h-42;yy=lambda v:y1-(v-lo)/span*(y1-y0);canvas.create_line(x0,yy(0),x1,yy(0),fill='#c5d2d9')
            n=len(values);dx=(x1-x0)/max(n,1);points=[]
            for i,(name,v) in enumerate(values):
                x=x0+(i+.5)*dx;y=yy(v);points.extend([x,y]);
                if not line:canvas.create_rectangle(x-dx*.3,min(y,yy(0)),x+dx*.3,max(y,yy(0)),fill='#087d75' if v>=0 else '#bd6156',outline='')
                if n<=12 or i%max(1,n//8)==0:canvas.create_text(x,h-15,text=name[:14],font=('Segoe UI',8),fill='#516a76');
            if line and len(points)>=4:canvas.create_line(*points,fill='#087d75',width=2)
            if line:
                for i in range(0,len(points),2):canvas.create_oval(points[i]-3,points[i+1]-3,points[i]+3,points[i+1]+3,fill='#087d75',outline='')
            canvas.create_text(x0,8,text=f'{hi:,.2f}',anchor='w',font=('Segoe UI',8),fill='#516a76')
        canvas.bind('<Configure>',draw)
    def choose(self):
        f=filedialog.askopenfilename(filetypes=[('Retail files','*.csv *.xlsx')]);
        if f:self.load(f)
    def load(self,path):
        if self.busy:return
        try:
            self.status.set('Validating and cleaning…');self.root.update_idletasks();opts={'deduplicate':self.dedup.get(),'day_first':self.dayfirst.get()}
            ds=load_dataset(Path(path).read_bytes(),Path(path).name,**opts) if path else demo_dataset(**opts);self.ds=ds;self.latest=None;self.render();self.tabs.select(self.overview);self.status.set('Dataset ready.');event('file_validated',row_count=len(ds.data),duplicates_removed=ds.audit['duplicates_removed'],invalid_rows_removed=ds.audit['invalid_rows_removed'])
        except Exception as e:self.status.set('Load failed.');messagebox.showerror('Dataset error',str(e) if isinstance(e,DataError) else 'Read or validation failed.')
    def render(self):
        for page in [self.overview,self.quality,self.sales,self.activity]:self.wipe(page)
        self.wipe(self.result_tabs)
        if not self.ds:
            for page in [self.overview,self.quality,self.sales,self.activity]:ttk.Label(page,text='Load a dataset first.').pack(anchor='w')
            return
        d=dashboard(self.ds);p=d['profile'];a=d['audit'];k=d['kpis'];self.badge.configure(text=f"{p['source']} · {p['retained_rows']:,} rows");self.home_info.configure(text=f"{p['source']} is loaded. {p['retained_rows']:,} rows, {p['date_start']} to {p['date_end']}.")
        self.heading(self.overview,f"Input {p['input_rows']:,} rows / {p['input_columns']} fields · Retained {p['retained_rows']:,}");self.table(self.overview,d['preview'],6);self.heading(self.overview,'Descriptive statistics');self.table(self.overview,p['stats'],3);self.heading(self.overview,'Field types');self.table(self.overview,[{'field':x,'input_type':p['input_types'].get(x),'cleaned_type':p['cleaned_types'].get(x)} for x in p['fields']],5)
        self.heading(self.quality,'Validation and quality audit');self.table(self.quality,[{'check':key,'count':a[key]} for key in ['input_rows','duplicates_detected','duplicates_removed','invalid_rows_removed','retained_rows','missing_customer_ids','cancelled_invoice_lines','unusual_quantity_lines','unusual_price_lines']],8);self.heading(self.quality,'Missing values');self.table(self.quality,[{'field':key,'count':v} for key,v in a['raw_missing'].items()],6);self.text(self.quality,'\n'.join(a['rules']),4)
        self.heading(self.sales,f"Net £{k['net_revenue']:,.2f} · Gross £{k['gross_sales']:,.2f} · Returns £{k['return_revenue']:,.2f} · Invoices {k['invoices']:,}");self.draw_chart(self.sales,d['monthly'],'month','net_revenue',True);self.heading(self.sales,'Top products');self.table(self.sales,d['products'],4);self.heading(self.sales,'Top countries');self.table(self.sales,d['countries'],4)
        if self.latest:self.render_run()
        else:ttk.Label(self.activity,text='Run an analysis first.').pack(anchor='w')
    def ask(self):
        if self.busy:return
        if not self.ds:messagebox.showinfo('No data','Load a dataset first.');return
        q=self.question.get('1.0','end').strip();ds=self.ds
        if not q:return
        self.busy=True;self.runbutton.configure(state='disabled');self.status.set('Planning, executing and verifying…');previous=self.latest['plan'] if self.latest and self.latest['results'] else None
        opts={'key':self.key.get(),'model':self.model.get(),'use_gemini':self.gemini.get(),'allow_ml':self.ml.get(),'previous':previous}
        def job():
            try:self.work.put((run(ds,q,**opts),None))
            except Exception as e:self.work.put((None,e))
        threading.Thread(target=job,daemon=True).start();self.root.after(100,self.poll)
    def poll(self):
        try:r,e=self.work.get_nowait()
        except queue.Empty:self.root.after(100,self.poll);return
        self.busy=False;self.runbutton.configure(state='normal')
        if e:self.status.set('Analysis failed.');messagebox.showerror('Analysis error','Analysis could not be completed.');return
        self.latest=r;self.status.set(r['status']+' · '+r['backend']);self.wipe(self.result_tabs);self.wipe(self.activity);self.render_run()
    def render_run(self):
        r=self.latest;summary=ttk.Frame(self.result_tabs,padding=8);self.result_tabs.add(summary,text='Verified response');self.text(summary,r['answer']+('\n\nOptional AI note: '+r['model_note'] if r['model_note'] else ''),12)
        for i,result in enumerate(r['results'],1):
            panel=ttk.Frame(self.result_tabs,padding=8);self.result_tabs.add(panel,text=f"{i}. {result['title'][:22]}");self.text(panel,result['scope']+'\n'+result['explanation']+'\n'+result['definition'],4);self.table(panel,result['rows'],6);cfg=result.get('chart')
            if cfg:self.draw_chart(panel,result['rows'],cfg['label'],cfg['value'],cfg['type']=='line')
        self.heading(self.activity,'Approved plan');self.table(self.activity,[{'step':i+1,'tool':x['tool'],'metric':x['metric'],'scope':str(x['filters'])} for i,x in enumerate(r['plan'])],5);self.heading(self.activity,'Execution trace');self.table(self.activity,r['trace'],10)
    def export_data(self):
        if not self.ds:messagebox.showinfo('No data','Load a dataset first.');return
        path=filedialog.asksaveasfilename(defaultextension='.csv',initialfile='cleaned_retail.csv',filetypes=[('CSV','*.csv')]);
        if path:Path(path).write_bytes(cleaned_csv(self.ds));self.status.set('Cleaned CSV saved.')
    def export_report(self):
        if not self.latest:messagebox.showinfo('No report','Run an analysis first.');return
        path=filedialog.asksaveasfilename(defaultextension='.zip',initialfile='retail_analysis_report.zip',filetypes=[('ZIP','*.zip')]);
        if path:Path(path).write_bytes(report_zip(self.ds,self.latest));self.status.set('Report ZIP saved.')

def main():
    root=tk.Tk();Desktop(root);root.mainloop()

if __name__=='__main__':main()
