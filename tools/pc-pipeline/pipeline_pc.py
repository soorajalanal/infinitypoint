# A26003 videos v3: OmniVoice British narration + real music + SFX, rendered and mixed on this PC.
import base64, os, subprocess, json, sys, time
from pathlib import Path
R=Path(r"D:\flow-auto"); OUT=R/"out"; OUT.mkdir(exist_ok=True); (OUT/"stills").mkdir(exist_ok=True)
VO=Path(r"E:\balkans\weddingcut\work\london\vo"); MUSIC=Path(r"E:\balkans\weddingcut\work\music\discover.mp3"); SFX=Path(r"E:\VIDEO EDITING\morocco_broll\sfx")
JOBS=[("explainer","index_pc.html","ipe",[["hook", 18.5], ["pitchside", 13.6], ["cabinet", 16.0], ["pixels", 13.9], ["joint", 14.0], ["signal", 22.8], ["poweron", 9.8], ["block", 13.2], ["safety", 11.3], ["outro", 8.4]],"A26003_Perimeter_LED_Explainer_v3.mp4"),
      ("install","install_pc.html","ipi",[["intro", 11.8], ["overview", 22.5], ["setout", 12.8], ["frames", 11.4], ["cab_wn", 13.8], ["cab_es", 16.9], ["cabling", 10.9], ["control", 13.3], ["poweron", 12.4], ["outro", 10.9]],"A26003_Installation_v3.mp4")]
def dur(p): return float(subprocess.check_output(["ffprobe","-v","error","-show_entries","format=duration","-of","csv=p=0",str(p)]).decode().strip())
log=open(R/"pipeline.log","a")
def say(*a): print(*a,flush=True); print(*a,file=log,flush=True)
# 1) frames: two capture processes per video, all four in parallel (Chrome on CDP 9333)
procs=[]
for name,page,pre,scenes,outname in JOBS:
    total=sum(d for _,d in scenes); half=round(total/2,1); fd=R/("frames_"+name)
    for a,b in ((0,half),(half,total+1)):
        procs.append(subprocess.Popen(["node",str(R/"capture_pc.js"),str(R/page),str(fd),"30",str(a),str(b)],cwd=str(R),stdout=open(R/f"cap_{name}_{a}.log","w"),stderr=subprocess.STDOUT))
t0=time.time()
for p in procs: p.wait()
say("frames done in",round(time.time()-t0),"s", [len(list((R/("frames_"+n)).glob("*.jpg"))) for n,_,_,_,_ in JOBS])
# 2) audio + mux per video
encs=[]
for name,page,pre,scenes,outname in JOBS:
    total=sum(d for _,d in scenes); parts=[]; cuts=[]; t=0.0
    for k,(sc,d) in enumerate(scenes):
        vo=VO/f"{pre}{k:02d}.wav"; parts.append(vo); cuts.append(t); t+=d
    inputs=["-framerate","30","-i",str(R/("frames_"+name)/"f_%05d.jpg"),"-i",str(MUSIC)]
    fc=[]; 
    for k,vo in enumerate(parts):
        inputs+=["-i",str(vo)]; d=scenes[k][1]
        fc.append(f"[{2+k}:a]aformat=channel_layouts=stereo,aresample=48000,adelay=450|450,apad,atrim=0:{d:.2f},asetpts=PTS-STARTPTS[v{k}]")
    fc.append("".join(f"[v{k}]" for k in range(len(parts)))+f"concat=n={len(parts)}:v=0:a=1[vo]")
    # sfx: whoosh at every cut after the first, sub drop at power-on, swell under the outro
    sfx=[]; idx=2+len(parts)
    for k in range(1,len(scenes)):
        inputs+=["-i",str(SFX/"whoosh_fast.wav")]; fc.append(f"[{idx}:a]aformat=channel_layouts=stereo,aresample=48000,volume=0.30,adelay={int((cuts[k]-0.35)*1000)}|{int((cuts[k]-0.35)*1000)}[s{k}]"); sfx.append(f"[s{k}]"); idx+=1
    po=[c for (sc,_),c in zip(scenes,cuts) if sc=="poweron"][0]
    inputs+=["-i",str(SFX/"subdrop.wav")]; fc.append(f"[{idx}:a]aformat=channel_layouts=stereo,aresample=48000,volume=0.5,adelay={int(po*1000)}|{int(po*1000)}[sd]"); sfx.append("[sd]"); idx+=1
    inputs+=["-i",str(SFX/"swell.wav")]; fc.append(f"[{idx}:a]aformat=channel_layouts=stereo,aresample=48000,volume=0.35,adelay={int(cuts[-1]*1000)}|{int(cuts[-1]*1000)}[sw]"); sfx.append("[sw]"); idx+=1
    fc.append("".join(sfx)+f"amix=inputs={len(sfx)}:normalize=0,apad,atrim=0:{total:.2f}[fx]")
    fc.append(f"[1:a]aformat=channel_layouts=stereo,aresample=48000,atrim=0:{total:.2f},asetpts=PTS-STARTPTS,volume=0.9,afade=t=in:d=1.5,afade=t=out:st={total-6:.2f}:d=6[m0]")
    fc.append("[vo]asplit[voA][voB]")
    fc.append("[m0][voB]sidechaincompress=threshold=0.02:ratio=8:attack=80:release=600:makeup=1[md]")
    fc.append("[md]volume=0.32[m]")
    fc.append("[voA][m][fx]amix=inputs=3:normalize=0:duration=first,loudnorm=I=-16:TP=-1.5:LRA=11,aresample=48000[a]")
    (R/f"{name}.filter").write_text(";\n".join(fc),encoding="utf-8")
    cmd=["ffmpeg","-y","-v","error"]+inputs+["-filter_complex_script",str(R/f"{name}.filter"),"-map","0:v","-map","[a]","-c:v","libx264","-preset","medium","-crf","18","-pix_fmt","yuv420p","-r","30","-c:a","aac","-b:a","192k","-movflags","+faststart","-t",f"{total:.2f}",str(OUT/outname)]
    encs.append((name,subprocess.Popen(cmd,stdout=open(R/f"enc_{name}.log","w"),stderr=subprocess.STDOUT),outname,scenes,cuts))
for name,p,outname,scenes,cuts in encs:
    p.wait(); o=OUT/outname; say(name,"->",outname,"rc",p.returncode,"size MB",round(o.stat().st_size/1e6,1) if o.exists() else "MISSING","dur",round(dur(o),2) if o.exists() else "-")
    # 3) stills (pictures): one per scene at 1080p
    for (sc,d),c in zip(scenes,cuts):
        subprocess.run(["ffmpeg","-y","-v","error","-ss",f"{c+d*0.6:.2f}","-i",str(o),"-frames:v","1","-q:v","2",str(OUT/"stills"/f"{name}_{sc}.jpg")])
    # last 8 s audio check (no silent tail)
    r=subprocess.run(["ffmpeg","-v","error","-sseof","-8","-i",str(o),"-vn","-af","astats=metadata=1:reset=0,ametadata=print:key=lavfi.astats.Overall.RMS_level:file=-","-f","null","-"],capture_output=True,text=True)
    say(name,"tail RMS:",[l for l in r.stdout.splitlines() if "RMS_level" in l][-1:])
say("ALL DONE", sorted(p.name for p in OUT.iterdir()))
