# Trilha ambiente simples (gerada por código, sem direitos autorais).
import numpy as np, wave
SR=44100; DUR=70.0
t=np.arange(int(SR*DUR))/SR
def hz(n): return 440*2**((n-69)/12)
# progressão suave em Fá maior: Fmaj9 - Am7 - Dm9 - Bbmaj7 (8,75 s cada, 2 voltas)
acordes=[[53,60,64,67,69],[57,60,64,67,72],[50,57,60,65,69],[46,53,57,62,65]]
seg=8.75
out=np.zeros_like(t)
for k in range(8):
    notas=acordes[k%4]; ini=k*seg
    env=np.clip((t-ini)/2.0,0,1)*np.clip((ini+seg+2.0-t)/2.0,0,1)
    env=env**1.5
    for j,n in enumerate(notas):
        f=hz(n); vib=1+0.002*np.sin(2*np.pi*0.3*t+j)
        out+=env*(np.sin(2*np.pi*f*t*vib)+0.3*np.sin(2*np.pi*2*f*t))/(len(notas)*(1+0.2*j))
# pulso leve (arpejo) para dar movimento
step=60/96/2
for i in range(int(DUR/step)):
    ini=i*step; k=int(ini//seg)%4; n=acordes[k][(i*2)%5]+12
    m=(t>=ini)&(t<ini+1.2); tt=t[m]-ini
    out[m]+=0.12*np.sin(2*np.pi*hz(n)*tt)*np.exp(-tt*4)
# eco simples
d=int(SR*0.32); eco=np.zeros_like(out); eco[d:]=out[:-d]*0.35; out+=eco
fade=np.clip(t/2.5,0,1)*np.clip((DUR-t)/3.5,0,1)
out=out*fade; out=out/np.max(np.abs(out))*0.5
with wave.open('musica.wav','wb') as w:
    w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((out*32767).astype(np.int16).tobytes())
