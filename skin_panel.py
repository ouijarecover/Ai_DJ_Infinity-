"""Scrollable panels inside the single PyDJ window, not separate old screens."""
import tkinter as tk


def open_panel(app, title, fixed_info=None):
    root = app.root
    skin = getattr(app, 'performance_skin', None)
    palette = skin.palette if skin else ('#0b0d13','#181c25','#303744','#00d4ff','#ff4d94','#e4e6ed','#087b51','#525869')
    bg, panel, button, accent, _, fg, _, edge = palette
    shell = tk.Frame(root, bg=bg, bd=2, relief='solid')
    shell.place(relx=0, rely=0, relwidth=1, relheight=1)
    shell.lift()
    bar = tk.Frame(shell, bg=panel)
    bar.pack(fill='x')
    tk.Label(bar, text=title, bg=panel, fg=accent, font=('Arial', 12, 'bold')).pack(side='left', padx=8)
    tk.Button(bar, text='BACK TO DJ', command=shell.destroy, bg=button, fg=fg).pack(side='right', padx=5, pady=4)
    if fixed_info:
        info = tk.Frame(shell, bg=panel, highlightbackground=edge, highlightthickness=1)
        info.pack(side='top', fill='x', padx=4, pady=(0, 4))
        tk.Label(info, text=fixed_info[0], bg=panel, fg=accent,
                 font=('Arial', 11, 'bold'), anchor='w').pack(fill='x', padx=8, pady=(4, 0))
        tk.Label(info, text=fixed_info[1], bg=panel, fg=fg,
                 font=('Arial', 10), anchor='w', justify='left').pack(fill='x', padx=8, pady=(0, 4))
    scroller = tk.Canvas(shell, bg=panel, highlightthickness=0)
    scrollbar = tk.Scrollbar(shell, orient='vertical', command=scroller.yview, width=20)
    scrollbar.pack(side='right', fill='y')
    scroller.pack(side='left', fill='both', expand=True)
    scroller.configure(yscrollcommand=scrollbar.set)
    body = tk.Frame(scroller, bg=panel)
    body.close_panel = shell.destroy
    inner = scroller.create_window(0, 0, anchor='nw', window=body)
    body.bind('<Configure>', lambda e: scroller.configure(scrollregion=scroller.bbox('all')))
    scroller.bind('<Configure>', lambda e: scroller.itemconfigure(inner, width=e.width))
    scroller.bind('<MouseWheel>', lambda e: scroller.yview_scroll(-1 if e.delta>0 else 1,'units'))
    scroller.bind('<Button-4>', lambda e: scroller.yview_scroll(-1,'units'))
    scroller.bind('<Button-5>', lambda e: scroller.yview_scroll(1,'units'))
    def theme(w):
        if not w.winfo_exists(): return
        if isinstance(w,(tk.Frame, tk.Label)):
            w.configure(bg=panel)
            if isinstance(w,tk.Label): w.configure(fg=fg)
        elif isinstance(w,tk.Scale):
            w.configure(bg=panel,fg=fg,activebackground=edge,troughcolor=bg)
        elif isinstance(w,(tk.Button,tk.Checkbutton,tk.Menubutton)):
            w.configure(bg=button,fg=fg,activebackground=edge,activeforeground=fg)
            if isinstance(w,tk.Checkbutton): w.configure(selectcolor=panel)
        elif isinstance(w,tk.Entry):
            w.configure(bg=bg,fg=fg,insertbackground=fg)
        for child in w.winfo_children(): theme(child)
    root.after_idle(lambda: theme(body) if body.winfo_exists() else None)
    return body
