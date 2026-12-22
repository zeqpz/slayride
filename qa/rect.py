import sys; sys.argv=["x","--port","8912"]; sys.path.insert(0,"tools/slayride/qa")
import hud_takes as T, cdp,time
b=cdp.Browser(1200,675)
try:
    T.open_game(b,dpr=1); b.js("document.getElementById('fsCard').classList.add('on');paintFsCount(3,10,true);1"); time.sleep(2)
    print(b.js("JSON.stringify([document.getElementById('fsCard').getBoundingClientRect(),document.querySelector('.rail').getBoundingClientRect(),document.documentElement.className,getComputedStyle(document.querySelector('.rail')).cssText.slice(0,0)])"))
    print(b.js("(()=>{let e=document.getElementById('fsCard'),o=[];while(e&&e!==document.body){const c=getComputedStyle(e);o.push([e.id||e.className,c.display,c.visibility,c.opacity,c.zIndex,c.overflow]);e=e.parentElement}return JSON.stringify(o)})()"))
finally: b.close()
