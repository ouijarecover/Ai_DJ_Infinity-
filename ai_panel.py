"""Optional AI window, leaving audio and existing interface intact."""
import os, threading, json
from common import tk, filedialog, UI_QUEUE, load_cue_database, save_cue_database
from ai_core import analyze, plan, chat


def open_ai(app):
    w=tk.Toplevel(app.root); w.title('PyDJ AI - Offline / Online'); w.configure(bg='#151821')
    w.geometry(f'{min(850,w.winfo_screenwidth())}x{min(650,w.winfo_screenheight())}')
    status=tk.StringVar(value='Ready. Track analysis runs offline.')
    mode=tk.StringVar(value='Offline local model')
    tracks={}; order=[]; history=[]; busy=False
    def alive():
        try:return bool(w.winfo_exists())
        except tk.TclError:return False
    def show(s):
        output.insert('end',str(s)+'\n');output.see('end')
    def run(label, task, done):
        nonlocal busy
        if busy:return
        busy=True;status.set(label)
        def finish(result,error):
            nonlocal busy
            busy=False
            if not alive():return
            status.set('Error: '+error if error else 'Ready')
            if error:show(error)
            else:done(result)
        def worker():
            try:r=task();UI_QUEUE.put((finish,(r,None)))
            except Exception as e:UI_QUEUE.put((finish,(None,str(e))))
        threading.Thread(target=worker,daemon=True).start()
    def scan():
        paths=list(dict.fromkeys(app.all_playlist_paths+[d.current_filepath for d in app.all_decks() if d.current_filepath]))
        if not paths:status.set('Add music to the DJ Crate first.');return
        def task():
            found={}; errors=[]
            for p in paths:
                try:found[p]=analyze(p)
                except Exception as e:errors.append(os.path.basename(p)+': '+str(e))
            return found,errors
        def done(r):
            tracks.update(r[0]);db=load_cue_database()
            for p,info in r[0].items():
                old=db.get(os.path.abspath(p),{});db[os.path.abspath(p)]={**info,**({'cues':old['cues']} if 'cues' in old else {})}
                show(f"{os.path.basename(p)} | {info['bpm']} BPM | {info['key']} | Energy {info['energy']}")
            save_cue_database(db);app._refresh_playlist_view()
            for e in r[1]:show(e)
        run('Analyzing music...',task,done)
    def make_plan():
        order[:]=plan(tracks);show('Suggested set order:')
        for i,p in enumerate(order,1):show(f'{i}. {os.path.basename(p)} — {tracks[p]["bpm"]} BPM')
        if not order:show('Analyze your tracks first.')
    def apply_plan():
        if not order:return
        app.all_playlist_paths=list(order)+[p for p in app.all_playlist_paths if p not in order];app.playlist_cursor=0;app._refresh_playlist_view();status.set('Set order applied to the DJ Crate')
    def export():
        if not order:return
        p=filedialog.asksaveasfilename(defaultextension='.m3u8')
        if p:
            with open(p,'w',encoding='utf-8') as f:f.write('#EXTM3U\n'+'\n'.join(order)+'\n')
    def ask():
        question=prompt.get().strip()
        if not question or busy:return
        m=mode.get(); ep=url.get().strip(); mod=model.get().strip(); secret=key.get() if m=='Online' else ''
        context=[dict(name=os.path.basename(p),bpm=v['bpm'],key=v['key'],energy=v['energy']) for p,v in list(tracks.items())[:80]]
        msgs=[{'role':'system','content':'You are a DJ assistant. Respond in English and give practical mixing advice. You cannot control hardware. Track metadata: '+json.dumps(context,ensure_ascii=False)}]+history[-8:]+[{'role':'user','content':question}]
        show('You: '+question);prompt.delete(0,'end')
        def done(reply):
            history.extend([{'role':'user','content':question},{'role':'assistant','content':reply}]);show('AI: '+reply)
        run('Waiting for the AI response...',lambda:chat(m,ep,mod,secret,msgs),done)
    bar=tk.Frame(w);bar.pack(fill='x')
    for label,fn in [('Analyze',scan),('Plan set',make_plan),('Apply order',apply_plan),('Export M3U',export),('Stems/remix',app.ai_studio)]:tk.Button(bar,text=label,command=fn).pack(side='left',expand=True,fill='x')
    tk.OptionMenu(w,mode,'Offline local model','Online').pack(fill='x')
    def field(label,value='',secret=False):
        row=tk.Frame(w);row.pack(fill='x');tk.Label(row,text=label,width=13).pack(side='left');e=tk.Entry(row,show='*' if secret else '');e.insert(0,value);e.pack(side='left',expand=True,fill='x');return e
    url=field('Local API URL','http://127.0.0.1:8080/v1/chat/completions');model=field('Model','');key=field('OpenAI API key',secret=True)
    tk.Label(w,text='Online chat sends your question, recent chat history and track metadata to OpenAI. Audio stays on your device. API charges may apply.',wraplength=550).pack(fill='x')
    output=tk.Text(w,bg='#101014',fg='white',wrap='word',height=10);output.pack(fill='both',expand=True)
    prompt=tk.Entry(w);prompt.pack(fill='x');prompt.bind('<Return>',lambda e:ask())
    tk.Button(w,text='ASK AI',command=ask,bg='#6f42c1',fg='white').pack(fill='x')
    tk.Label(w,textvariable=status,wraplength=550).pack(fill='x')
    show('Analyze and Plan set work offline without a model. For local chat, start a compatible local server and enter its model name. For online chat, select Online and enter your model and API key.')
