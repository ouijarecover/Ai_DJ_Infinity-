"""Offline music planning and optional LLM clients; no startup dependencies."""
import json, os, urllib.request, urllib.parse, ipaddress
from pathlib import Path
from common import analyze_track_music, are_keys_compatible, SAMPLE_RATE
from audio import decode_pcm


def analyze(path):
    pcm = decode_pcm(path)
    bpm, key, gain, energy, cues = analyze_track_music(pcm)
    return dict(bpm=bpm, key=key, gain=gain, energy=energy, cues=cues,
                duration=len(pcm)/SAMPLE_RATE)


def score(a,b):
    tempo = min(abs(a['bpm']-b['bpm']*r) for r in (.5,1,2))
    return 40*are_keys_compatible(a['key'],b['key'])-tempo-3*abs(a['energy']-b['energy'])


def plan(tracks, start=None):
    remaining = dict(tracks)
    if not remaining: return []
    first = start if start in remaining else min(remaining,key=lambda p:remaining[p]['energy'])
    order=[first]; remaining.pop(first)
    while remaining:
        nxt=max(remaining,key=lambda p:score(tracks[order[-1]],remaining[p]))
        order.append(nxt);remaining.pop(nxt)
    return order


def chat(mode, endpoint, model, key, messages):
    if mode=='Online':
        endpoint='https://api.openai.com/v1/chat/completions'
        if not key: raise ValueError('Enter your OpenAI API key.')
    else:
        u=urllib.parse.urlsplit(endpoint)
        if u.scheme!='http' or u.hostname not in ('localhost','127.0.0.1','::1') or u.username or u.password:
            raise ValueError('Use an HTTP loopback address for the local AI server.')
        key='' # never transmit cloud credentials to local services
    if not model.strip(): raise ValueError('Enter the model name.')
    headers={'Content-Type':'application/json'}
    if key: headers['Authorization']='Bearer '+key
    req=urllib.request.Request(endpoint,data=json.dumps(dict(model=model,messages=messages,stream=False)).encode(),headers=headers)
    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self,*args,**kwargs): return None
    opener=urllib.request.build_opener(urllib.request.ProxyHandler({}) if mode!='Online' else urllib.request.ProxyHandler(),NoRedirect())
    with opener.open(req,timeout=120) as response:
        result=json.load(response)
    return result['choices'][0]['message']['content']
