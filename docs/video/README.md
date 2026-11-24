# Vídeo de demonstração

Animação de ~70 s mostrando o MVP com saídas reais (auditoria dos 49 dossiês, busca de códigos, verificador, memorial, checagem, robô na página de teste).

Para regenerar (precisa de ffmpeg e Playwright com Chromium):

```
cd docs/video
python musica.py      # trilha ambiente gerada por código (musica.wav)
python render.py      # quadros -> video_mudo.mp4 (1920x1080, 30 fps)
ffmpeg -i video_mudo.mp4 -i musica.wav -c:v copy -c:a aac -shortest comprasusp-demo.mp4
```

Para mudar textos ou tempos, edite `video.html`: cada cena tem `data-s`/`data-e` (início e fim em segundos) e cada elemento `data-t` (quando aparece).
