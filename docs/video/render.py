import subprocess, time
from pathlib import Path
from playwright.sync_api import sync_playwright
FPS, DUR = 30, 70.0
n = int(FPS * DUR)
ff = subprocess.Popen(['ffmpeg','-v','error','-y','-f','image2pipe','-framerate',str(FPS),'-c:v','png','-i','-',
                       '-c:v','libx264','-preset','medium','-crf','18','-pix_fmt','yuv420p','video_mudo.mp4'], stdin=subprocess.PIPE)
t0=time.time()
with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page(viewport={'width':1280,'height':720}, device_scale_factor=1.5)
    pg.goto((Path(__file__).parent / 'video.html').as_uri())
    pg.wait_for_timeout(500)
    for i in range(n):
        pg.evaluate(f'render({i/FPS})')
        ff.stdin.write(pg.screenshot(type='png'))
        if i % 300 == 0: print(i, round(time.time()-t0), flush=True)
    b.close()
ff.stdin.close(); ff.wait()
print('fim', round(time.time()-t0))
