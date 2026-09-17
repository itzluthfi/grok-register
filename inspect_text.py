from DrissionPage import Chromium
b = Chromium(43023)
tab = b.latest_tab
for f in tab.get_frames():
    if 'bframe' in f.url:
        print('bframe text:', f.run_js("return document.body ? document.body.innerText : ''"))
        print('audio-source:', f.run_js("return document.getElementById('audio-source') ? document.getElementById('audio-source').src : 'none'"))
