"""Android AAudio output using the platform library, without PortAudio."""
import ctypes as C
import threading
import numpy as np

class AndroidOutput:
    def __init__(self, engine):
        self.engine = engine
        self.lib = C.CDLL('libaaudio.so')
        self.handle = C.c_void_p()
        self.done = threading.Event()
        self.thread = None
        self.active = False
        self._bind()

    def _bind(self):
        p, i, q = C.c_void_p, C.c_int32, C.c_int64
        def bind(name, args, result=i):
            f = getattr(self.lib, name); f.argtypes = args; f.restype = result
            return f
        self.create = bind('AAudio_createStreamBuilder', [C.POINTER(p)])
        self.delete = bind('AAudioStreamBuilder_delete', [p])
        self.open = bind('AAudioStreamBuilder_openStream', [p,C.POINTER(p)])
        self.setters = [(bind('AAudioStreamBuilder_'+name,[p,i],None), value) for name,value in [('setDirection',0),('setFormat',2),('setChannelCount',2),('setSampleRate',48000),('setSharingMode',1),('setPerformanceMode',10)]]
        self.rate = bind('AAudioStream_getSampleRate',[p])
        self.channels = bind('AAudioStream_getChannelCount',[p])
        self.format = bind('AAudioStream_getFormat',[p])
        self.start_native = bind('AAudioStream_requestStart',[p])
        self.stop_native = bind('AAudioStream_requestStop',[p])
        self.close_native = bind('AAudioStream_close',[p])
        self.write = bind('AAudioStream_write',[p,p,i,q])
        self.error_text = bind('AAudio_convertResultToText',[i],C.c_char_p)

    def check(self, result):
        if result < 0:
            raise RuntimeError('AAudio: '+self.error_text(result).decode('utf-8','replace'))

    def start(self):
        builder = C.c_void_p()
        self.check(self.create(C.byref(builder)))
        try:
            for f,value in self.setters: f(builder,value)
            self.check(self.open(builder,C.byref(self.handle)))
        finally:
            self.delete(builder)
        try:
            if self.channels(self.handle)!=2 or self.format(self.handle)!=2:
                raise RuntimeError('AAudio: stereo float32 output is unavailable')
            self.engine.output_rate=self.rate(self.handle)
            self.engine._fraction=0.0
            self.check(self.start_native(self.handle))
            self.active=True
            self.thread=threading.Thread(target=self._run,daemon=True)
            self.thread.start()
        except Exception:
            self.close(); raise

    def _run(self):
        frames=1024
        buf=np.zeros((frames,2),dtype=np.float32)
        try:
            while not self.done.is_set():
                self.engine.callback(buf,frames,None,None)
                offset=0
                while offset<frames and not self.done.is_set():
                    result=self.write(self.handle,C.c_void_p(buf.ctypes.data+offset*8),frames-offset,100_000_000)
                    self.check(result)
                    offset+=result
                    if result==0: self.done.wait(.005)
        except Exception as exc:
            self.engine.callback_error=str(exc)
        finally:
            self.active=False

    def stop(self):
        self.done.set()
        if self.thread is not None: self.thread.join()
        if self.handle: self.stop_native(self.handle)
        self.active=False

    def close(self):
        self.stop()
        if self.handle:
            self.close_native(self.handle); self.handle=C.c_void_p()
