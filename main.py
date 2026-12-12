#Pydroid run tkinter
import os as _os
import sys as _sys
import faulthandler as _fault
import traceback as _trace
_LOG = _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), 'PyDJ_startup.log')
_fault_file = None
if __name__ == '__main__':
    try:
        _fault_file = open(_LOG, 'a', encoding='utf-8', buffering=1)
        _fault_file.write('\n=== START PyDJ ===\n')
        _fault.enable(file=_fault_file, all_threads=True)
    except Exception:
        pass
    def _startup_exception(t, v, tb):
        _trace.print_exception(t, v, tb)
        if _fault_file:
            _trace.print_exception(t, v, tb, file=_fault_file)
    _sys.excepthook = _startup_exception

from common import *
from audio import AndroidEngine, attach_sounddevice_backend
from infinity import InfinityV12

def android_start():
    from pathlib import Path
    log=Path(__file__).resolve().with_name('PyDJ_startup.log')
    def report(msg):
        print(msg,flush=True)
        try:
            with log.open('a',encoding='utf-8') as f:f.write(str(msg)+'\n')
        except OSError: pass
    root=None; engine=AndroidEngine()
    attach_sounddevice_backend(engine)
    try:
        report('PyDJ SoundDevice '+str(datetime.datetime.now()))
        report("Opening Tkinter")
        root=tk.Tk()
        report("Tkinter is ready")
        root.report_callback_exception=lambda exc,val,tb:report(''.join(traceback.format_exception(exc,val,tb)))
        report("Building the DJ interface")
        app=InfinityV12(root,engine)
        root.title('PyDJ v12 Android - Audio')
        def open_ai_panel():
            from ai_panel import open_ai
            open_ai(app)
        tk.Button(root, text='OFFLINE / ONLINE AI', command=open_ai_panel, bg='#6f42c1', fg='white').pack(side='bottom', fill='x', before=app.top_bar)
        status=tk.StringVar(value='Starting audio...')
        tk.Label(root,textvariable=status,bg='#18181d',fg='#00ff88',wraplength=700).pack(fill='x',side='bottom',before=app.top_bar)
        starting = threading.Lock()
        def start_audio_worker():
            if not starting.acquire(blocking=False): return
            try:
                if engine.stream is not None and getattr(engine.stream,'active',False): return
                engine.start()
                UI_QUEUE.put((status.set, (engine.backend_name+' active - stereo',)))
                report(engine.backend_name+' active')
            except Exception as exc:
                UI_QUEUE.put((status.set, ('Audio unavailable: '+str(exc),)))
                report(traceback.format_exc())
            finally: starting.release()
        def start_audio():
            threading.Thread(target=start_audio_worker,daemon=True).start()
        tk.Button(root,text='START / RETRY AUDIO',command=start_audio).pack(side='bottom',fill='x',before=app.top_bar)
        # On Android, let the user open audio only after the UI is visible.
        if not (hasattr(sys, "getandroidapilevel") or os.environ.get("ANDROID_ROOT")):
            root.after(1000,start_audio)
        else:
            status.set("Ready. Tap START / RETRY AUDIO to enable sound.")
        report('DJ interface loaded')
        def audio_health():
            if engine.callback_error:
                status.set("Audio error: " + engine.callback_error)
                engine.callback_error = ""
            root.after(500, audio_health)
        root.after(500, audio_health)
        root.mainloop()
    except Exception:
        report(traceback.format_exc());return 1
    finally:engine.close()
    return 0


if __name__=='__main__':
    try:
        if _fault_file is None:
            faulthandler.enable()
    except Exception:
        pass
    android_start()
