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

# Resolve modules beside this entry point, regardless of Pydroid's working directory.
_APP_DIR = _os.path.dirname(_os.path.realpath(__file__))
if _APP_DIR in _sys.path:
    _sys.path.remove(_APP_DIR)
_sys.path.insert(0, _APP_DIR)
_REQUIRED_MODULES = ('ai_core.py', 'ai_panel.py', 'android_audio.py', 'audio.py', 'common.py', 'control_state.py', 'deck.py', 'deck_part1.py', 'deck_part2.py', 'effects.py', 'extensions_panel.py', 'help_panel.py', 'infinity.py', 'mixer.py', 'mixer_part1.py', 'mixer_part2.py', 'mixer_part3.py', 'sampler.py', 'skin_panel.py', 'skins.py', 'luxury_panel.py', 'luxury_studio.py', 'pro_panel.py', 'pro_dsp.py', 'pro_studio.py', 'ultimate_studio.py', 'ultimate_panel.py')
if __name__ == '__main__':
    _missing = [name for name in _REQUIRED_MODULES
                if not _os.path.isfile(_os.path.join(_APP_DIR, name))]
    if _missing:
        raise SystemExit('Incomplete PyDJ folder: ' + _APP_DIR + '\nMissing: '
                         + ', '.join(_missing) + '\nExtract ALL files from the ZIP into one new folder.')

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
        root.withdraw()
        report("Tkinter opened")
        root.report_callback_exception=lambda exc,val,tb:report(''.join(traceback.format_exception(exc,val,tb)))
        report("Building DJ interface")
        app=InfinityV12(root,engine)
        root.title('PyDJ ULTRA INFINITY PRO AI v15')
        status=tk.StringVar(value='Starting audio...')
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
            if hasattr(app, 'performance_skin'):
                app.performance_skin.notice_until = 0
            if engine.stream is not None and getattr(engine.stream,'active',False):
                status.set(engine.backend_name+' active - stereo')
                return
            status.set('Starting audio...')
            threading.Thread(target=start_audio_worker,daemon=True).start()
        # On Android, let the user open audio only after the UI is visible.
        if not (hasattr(sys, "getandroidapilevel") or os.environ.get("ANDROID_ROOT")):
            root.after(1000,start_audio)
        else:
            status.set("DJ ready. Tap AUDIO to enable sound.")
        from skins import PerformanceSkin
        app.performance_skin = PerformanceSkin(app, start_audio, status)
        root.deiconify()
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
