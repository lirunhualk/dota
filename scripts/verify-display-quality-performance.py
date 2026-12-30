import argparse,json,statistics
from playwright.sync_api import sync_playwright,expect
AP=argparse.ArgumentParser();AP.add_argument('--url',required=True);AP.add_argument('--chromium',required=True);a=AP.parse_args()
# AB BA BA AB pairs. Instrument real callbacks without suppressing, changing timestamps, or changing timing logic.
init="""(() => {const raf=window.requestAnimationFrame.bind(window);window.__rafCosts=[];window.__record=false;window.requestAnimationFrame=(cb)=>raf(t=>{const s=performance.now();try{cb(t)}finally{if(window.__record)window.__rafCosts.push(performance.now()-s);}});})()"""
measure="""async (ms)=>{const test=window.__TRILANE_TEST__, frames=[], long=[];let observer;try{observer=new PerformanceObserver(list=>{for(const e of list.getEntries())long.push(e.duration)});observer.observe({type:'longtask',buffered:false})}catch{}; window.__rafCosts=[];window.__record=true;const st=test.snapshot();const start=performance.now();let prev;await new Promise(done=>{const f=t=>{if(prev!==undefined)frames.push(t-prev);prev=t;if(performance.now()-start>=ms)done();else requestAnimationFrame(f)};requestAnimationFrame(f)});const end=performance.now();window.__record=false;const en=test.snapshot();observer?.disconnect();return {frames,costs:window.__rafCosts,long,startTick:st.tick,endTick:en.tick,game:en.time-st.time,wall:(end-start)/1000,scale:en.timeScale};}"""
def stats(a):
    a=sorted(a);return {"n":len(a),"p50":statistics.median(a),"p95":a[min(len(a)-1,int(.95*len(a)))],"over50":sum(x>50 for x in a),"over50rate":sum(x>50 for x in a)/len(a)}
def summary(m):
    return {"frames":stats(m["frames"]),"callbacks":stats(m["costs"]),"long":m["long"],"tick":[m["startTick"],m["endTick"]],"ratio":m["game"]/m["wall"],"scale":m["scale"],"wall":m["wall"]}
with sync_playwright() as pl:
    b=pl.chromium.launch(executable_path=a.chromium,headless=True,args=["--no-sandbox","--disable-dev-shm-usage"])
    rows=[];fixed=None
    for i,smooth in enumerate([False,True,True,False,True,False,False,True]):
        dpr=2;cap=1.35 if smooth else 2
        ctx=b.new_context(viewport={"width":1368,"height":912},device_scale_factor=dpr,has_touch=True);ctx.add_init_script(init);p=ctx.new_page();errors=[];p.on("pageerror",lambda e:errors.append(str(e)))
        try:
            p.goto(a.url,wait_until="networkidle");quality=p.get_by_test_id("display-quality-menu");expect(quality).to_have_attribute("aria-pressed","false");expect(quality).to_contain_text("清晰");
            if smooth:quality.tap();expect(quality).to_have_attribute("aria-pressed","true");expect(quality).to_contain_text("流畅")
            p.get_by_test_id("hero-ranger").tap();p.get_by_test_id("start-game").tap();p.wait_for_function("window.__TRILANE_TEST__.snapshot()?.player");p.get_by_test_id("pause-toggle").tap();expect(p.get_by_test_id("pause-toggle")).to_contain_text("继续")
            def snap(): return p.evaluate("window.__TRILANE_TEST__.snapshot(true)")
            def tick(n):
                old=snap()["tick"];assert old<=n
                p.evaluate("n=>n?window.__TRILANE_TEST__.advanceSeconds(n/30,true):[]",n-old);assert snap()["tick"]==n
            tick(30);mm=p.get_by_test_id("minimap");bb=mm.bounding_box();assert bb["width"]==204
            p.mouse.click(bb["x"]+round(1460/3200*bb["width"]),bb["y"]+round(1160/2200*bb["height"]),button="right")
            p.wait_for_timeout(150);tick(255);p.get_by_test_id("hold-position").tap();tick(294);p.get_by_test_id("stop-command").tap()
            p.mouse.click(bb["x"]+round(1600/3200*bb["width"]),bb["y"]+round(1100/2200*bb["height"]));p.mouse.move(620,420);p.wait_for_timeout(2500)
            s=snap();scene={k:s[k] for k in ["tick","time","camera","player","order","aiTactics","creepTactics"]};scene["visuals"]=[{k:v[k] for k in ["kind","from","to","duration"]} for v in s["visuals"]];scene["damagePopups"]=s["damagePopups"]
            if fixed is None:fixed=scene
            assert scene==fixed,("frozen scene mismatch",i,dpr)
            backing=p.get_by_test_id("battle-canvas").evaluate("e=>({width:e.width,height:e.height,cssWidth:e.getBoundingClientRect().width,cssHeight:e.getBoundingClientRect().height,dpr:window.devicePixelRatio})")
            assert backing["dpr"]==dpr and backing["width"]==round(backing["cssWidth"]*cap) and backing["height"]==round(backing["cssHeight"]*cap),backing
            paused=p.evaluate(measure,4000);assert paused["endTick"]==paused["startTick"]==294
            p.get_by_test_id("pause-toggle").tap();expect(p.get_by_test_id("pause-toggle")).to_contain_text("暂停")
            active=p.evaluate(measure,4000);assert .1<active["game"]/active["wall"]<.75 and active["scale"]==.5
            assert not errors,errors
            row={"i":i,"dpr":dpr,"smooth":smooth,"backing":backing,"scene":{"tick":s["tick"],"camera":s["camera"],"creeps":s["creeps"],"visuals":len(s["visuals"]),"heroes":len(s["aiTactics"])},"paused":summary(paused),"active":summary(active)}
            print("R60_RAW",json.dumps({"row":row,"paused":paused,"active":active}),flush=True);rows.append(row)
        finally:ctx.close()
    print("R60_CANDIDATE_SUMMARY",json.dumps(rows),flush=True);b.close()
    for mode in ("paused","active"):
        passed=0
        for i in range(0,8,2):
            sharp,low=sorted(rows[i:i+2],key=lambda r:r["smooth"]);a=sharp[mode];c=low[mode]
            ar=a["frames"];cr=c["frames"]
            ok=(cr["p95"]<=.75*ar["p95"] and ar["p95"]-cr["p95"]>=5 and cr["n"]/c["wall"]>=1.08*ar["n"]/a["wall"] and cr["over50"]<=ar["over50"])
            passed+=ok;print("PAIR",mode,i//2,ar,cr,ok,flush=True)
            assert .0<=c["ratio"]<.75
        assert passed>=3,(mode,passed,"frozen three-of-four performance threshold")
