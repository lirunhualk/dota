"""Actual native wave events and game-time countdown across real controls."""
import argparse,json,math
from playwright.sync_api import sync_playwright,expect
def scenario(b,url,w,h,baseline):
    p=b.new_page(viewport={"width":w,"height":h},has_touch=True);errors=[];p.on("pageerror",lambda e:errors.append(str(e)))
    try:
        p.goto(url,wait_until="networkidle");p.get_by_test_id("hero-ranger").tap();p.get_by_test_id("start-game").tap();p.wait_for_function("window.__TRILANE_TEST__.snapshot()?.player");p.get_by_test_id("pause-toggle").tap();expect(p.get_by_test_id("pause-toggle")).to_contain_text("继续")
        clock=p.get_by_test_id("scoreboard-toggle");cue=p.get_by_test_id("next-wave-countdown");pause=p.get_by_test_id("pause-toggle");speed=p.get_by_test_id("speed-toggle")
        def snap():return p.evaluate("window.__TRILANE_TEST__.snapshot()")
        def check(n,sec,siege):
            expect(clock).to_contain_text("第 "+str(n-1)+" 波")
            if baseline:expect(cue).to_have_count(0);return
            expect(cue).to_be_visible();expect(cue).to_have_attribute("data-next-wave",str(n));expect(cue).to_have_attribute("data-seconds",str(sec));expect(cue).to_have_attribute("data-siege",str(siege).lower());expect(cue).to_contain_text(str(sec)+"游戏秒")
            if siege:expect(cue).to_contain_text("攻城")
            else:expect(cue).not_to_contain_text("攻城")
            box=cue.bounding_box();cb=clock.bounding_box();assert box and cb and box["x"]>=cb["x"]-1 and box["y"]>=cb["y"]-1 and box["x"]+box["width"]<=cb["x"]+cb["width"]+1 and box["y"]+box["height"]<=cb["y"]+cb["height"]+1,(box,cb)
            assert cue.evaluate("e=>e.scrollWidth<=e.clientWidth+1")
            for x in [pause,speed,p.get_by_test_id("minimap"),p.get_by_test_id("core-objective-verdant"),p.get_by_test_id("core-objective-ember")]:
                r=x.bounding_box()
                if r and r["width"]>0 and r["height"]>0:assert not(min(box["x"]+box["width"],r["x"]+r["width"])-max(box["x"],r["x"])>1 and min(box["y"]+box["height"],r["y"]+r["height"])-max(box["y"],r["y"])>1),(box,r)
        def tick(n):
            old=snap()["tick"];assert old<=n
            ev=p.evaluate("n=>n?window.__TRILANE_TEST__.advanceSeconds(n/30,true):[]",n-old);assert snap()["tick"]==n;p.wait_for_timeout(160);return ev
        def wave(ev,n,total,siege):
            assert [e["waveNumber"] for e in ev if e["type"]=="wave"]==[n]
            spawned=[e for e in ev if e["type"]=="spawn" and e["entityKind"]=="creep"];assert len(spawned)==total,(len(spawned),ev)
            found=[e for e in spawned if "-siege-" in e["entityId"]];assert len(found)==siege
            assert len({e["entityId"] for e in spawned})==total and sum(e["team"]=="verdant" for e in spawned)==total//2
        # Actual fixed ticks reach time boundaries without fabricated state.
        tick(570);check(2,1,False);before=snap();p.wait_for_timeout(360);check(2,1,False);assert snap()["tick"]==before["tick"]
        for x in [1,2,.5]:
            speed.tap();expect(speed).to_contain_text("×"+str(x));check(2,1,False);assert snap()["tick"]==570 and snap()["timeScale"]==x
        ev=tick(600);wave(ev,2,24,0);check(3,20,True)
        tick(1170);check(3,1,True);ev=tick(1200);wave(ev,3,30,6);check(4,20,False)
        tick(1770);check(4,1,False);ev=tick(1800);wave(ev,4,24,0);check(5,20,False)
        # The full clock remains an actual clickable scoreboard entry.
        (clock if baseline else cue).tap();score=p.get_by_test_id("scoreboard-dialog");expect(score).to_be_visible();p.get_by_test_id("scoreboard-close").tap();expect(score).to_have_count(0);check(5,20,False)
        # Native actual half-speed proceeds; cue must follow game time, not wall time.
        pause.tap();expect(pause).to_contain_text("暂停");p.wait_for_timeout(2300);pause.tap();expect(pause).to_contain_text("继续");s=snap();assert s["timeScale"]==.5 and .1<s["time"]-60<2.5,s
        check(5,math.ceil(80-s["time"]-1e-6),False)
        assert not errors,errors
        print(json.dumps({"viewport":[w,h],"baseline":baseline,"actualWaves":[[2,24,0],[3,30,6],[4,24,0]],"nativePauseAndSpeed":True,"actualGameTimeAfterResume":s["time"],"countdownShown":not baseline,"scoreboardClickPreserved":True,"pageErrors":errors}),flush=True)
    finally:p.close()
if __name__=="__main__":
    ap=argparse.ArgumentParser();ap.add_argument("--url",required=True);ap.add_argument("--chromium",required=True);ap.add_argument("--baseline",action="store_true");a=ap.parse_args()
    with sync_playwright() as pl:
        b=pl.chromium.launch(executable_path=a.chromium,headless=True,args=["--no-sandbox","--disable-dev-shm-usage"])
        try:
            for w,h in [(1368,912),(1024,768),(390,844)]:scenario(b,a.url,w,h,a.baseline)
        finally:b.close()
