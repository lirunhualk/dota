"""Actual visible inspected enemy shield/stun, without revealing offscreen orders."""
import argparse,json,math
from playwright.sync_api import sync_playwright,expect
SAMPLES={
  "stun":[(441,2350.6072858656685,1763.116294949857,431.9686666666678,2,1.2166666666666666,None),(450,2350.6072858656685,1763.116294949857,432.56866666666775,2,.916666666666666,None),(478,2346.5149373625445,1764.2126654043225,368.8103333333343,0,0,None)],
  "shield":[(486,2317.868497840677,1771.8872585855802,321.2186666666676,1,5,198),(495,2317.868497840677,1771.8872585855802,321.8186666666676,1,4.700000000000001,161.75),(546,2314.160768434534,1773.9371578746352,312.5936666666674,0,0,None)]}
ID="hero-ember-4-9"
def scenario(b,url,w,h,baseline,smooth):
    ctx=b.new_context(viewport={"width":w,"height":h},has_touch=True,device_scale_factor=2 if smooth else 1);p=ctx.new_page();errors=[];p.on("pageerror",lambda e:errors.append(str(e)))
    try:
        p.goto(url,wait_until="networkidle")
        if smooth:p.get_by_test_id("display-quality-menu").tap()
        p.get_by_test_id("hero-ranger").tap();p.get_by_test_id("start-game").tap();p.wait_for_function("window.__TRILANE_TEST__.snapshot()?.player")
        pause=p.get_by_test_id("pause-toggle");pause.tap();expect(pause).to_contain_text("继续");assert p.evaluate("document.pointerLockElement===null")
        canvas=p.get_by_test_id("battle-canvas");mm=p.get_by_test_id("minimap");panel=p.get_by_test_id("target-inspection");cue=p.get_by_test_id("inspected-enemy-effects");stop=p.get_by_test_id("stop-command");a=p.get_by_test_id("attack-move-toggle")
        def snap():return p.evaluate("window.__TRILANE_TEST__.snapshot(true)")
        def tick(n):
            old=snap()["tick"];assert old<=n
            ev=p.evaluate("n=>n?window.__TRILANE_TEST__.advanceSeconds(n/30,true):[]",n-old);assert snap()["tick"]==n;p.wait_for_timeout(120);return ev
        def pan(x,y):
            box=mm.bounding_box();at=(box["x"]+math.floor(x/3200*box["width"]+.5),box["y"]+math.floor(y/2200*box["height"]+.5))
            assert mm.evaluate("(e,p)=>document.elementFromPoint(p[0],p[1])===e",at)
            p.mouse.click(*at);p.wait_for_timeout(150)
        def screen(x,y):
            box=canvas.bounding_box();c=snap()["camera"];return (box["x"]+box["width"]/2+x-c["x"],box["y"]+box["height"]/2+y-c["y"])
        def hover(x,y):
            pan(x,y);pt=screen(x,y);assert canvas.evaluate("(e,p)=>document.elementFromPoint(p[0],p[1])===e",pt),(pt,snap()["camera"])
            p.mouse.move(*pt);p.wait_for_timeout(150);expect(panel).to_have_attribute("data-target-id",ID);return pt
        def check(kind,count,remaining,shield):
            entry=p.get_by_test_id("inspected-enemy-effect-"+kind)
            if baseline or count==0:
                expect(entry).to_have_count(0)
                assert not any(e["type"]==kind for e in (snap().get("inspection") or {}).get("visibleEffects",[]))
                if baseline:expect(cue).to_have_count(0)
                return
            expect(cue).to_be_visible();expect(entry).to_be_visible();assert int(entry.get_attribute("data-count"))==count
            assert abs(float(entry.get_attribute("data-remaining"))-remaining)<1e-7
            native=next(e for e in snap()["inspection"]["visibleEffects"] if e["type"]==kind)
            assert native["count"]==count and abs(native["remaining"]-remaining)<1e-7 and native["shield"]==shield
            expected=math.ceil(remaining*10-1e-8)/10
            expect(entry).to_contain_text(f"{expected:.1f}s")
            expect(entry).to_contain_text("护盾" if kind=="shield" else "眩晕")
            if count>1:expect(entry).to_contain_text(f"×{count}")
            if shield is not None:
                assert abs(float(entry.get_attribute("data-shield"))-shield)<1e-7
                expect(entry).to_contain_text(str(math.floor(shield*10+.5)/10).removesuffix(".0"))
            box=cue.bounding_box();assert box and box["x"]>=0 and box["y"]>=0 and box["x"]+box["width"]<=p.viewport_size["width"]+1 and box["y"]+box["height"]<=p.viewport_size["height"]+1
            assert cue.evaluate("e=>e.scrollWidth<=e.clientWidth+1&&e.scrollHeight<=e.clientHeight+1&&getComputedStyle(e).pointerEvents==='none'")
            for button in [mm,stop,pause,p.get_by_test_id("speed-toggle"),p.get_by_test_id("recenter-hero"),*[p.get_by_test_id("ability-"+k) for k in "QWER"]]:
                x=button.bounding_box();assert x
                assert not(min(box["x"]+box["width"],x["x"]+x["width"])-max(box["x"],x["x"])>1 and min(box["y"]+box["height"],x["y"]+x["height"])-max(box["y"],x["y"])>1),(box,x)
        observed=[]
        for kind in ["stun","shield"]:
            for index,(n,x,y,hp,count,remaining,shield) in enumerate(SAMPLES[kind]):
                ev=tick(n);state=snap();native=next(h for h in state["aiTactics"] if h["id"]==ID)
                assert native["alive"] and abs(native["health"]-hp)<1e-7 and abs(native["position"]["x"]-x)<1e-7 and abs(native["position"]["y"]-y)<1e-7,native
                if index==0 and kind=="stun":
                    assert any(e["type"]=="abilityImpact" and e["tick"]==441 and e["sourceId"]=="hero-verdant-5-5" for e in ev)
                    assert any(e["type"]=="damage" and e["tick"]==441 and e["targetId"]==ID and abs(e["amount"]-284.622)<1e-7 for e in ev)
                if index==0 and kind=="shield":assert any(e["type"]=="cast" and e["tick"]==486 and e["heroId"]==ID and e["slot"]=="W" for e in ev)
                pt=hover(x,y);v=snap()["inspection"];assert v["id"]==ID and abs(v["health"]-hp)<1e-7
                if kind=="shield":assert (v["preview"]["damage"]==0)==bool(count),(count,v)
                check(kind,count,remaining,shield)
                if index==0:
                    before=snap();p.wait_for_timeout(300);assert snap()["tick"]==n;check(kind,count,remaining,shield)
                    if kind=="shield":
                        a.tap();expect(p.get_by_test_id("targeting-status")).to_contain_text("攻击移动")
                        p.touchscreen.tap(*pt)
                    else:p.mouse.click(*pt,button="right")
                    assert snap()["order"]=={"type":"attack","targetId":ID}
                    hover(x,y);check(kind,count,remaining,shield)
                    pan(400,900);box=canvas.bounding_box();hidden=screen(x,y);assert hidden[0]<0 or hidden[0]>=box["width"] or hidden[1]<0 or hidden[1]>=box["height"]
                    p.mouse.move(pause.bounding_box()["x"]+2,pause.bounding_box()["y"]+2);p.wait_for_timeout(160)
                    assert snap()["order"]=={"type":"attack","targetId":ID};expect(cue).to_have_count(0)
                    assert not (snap().get("inspection") or {}).get("visibleEffects")
                    stop.tap();assert snap()["order"]=={"type":"idle"};hover(x,y);check(kind,count,remaining,shield)
                    assert snap()["player"]==before["player"] and snap()["tick"]==before["tick"]
                    if not baseline and kind=="shield" and (w,h)==(1368,912):
                        for sw,sh in [(684,912),(760,768),(900,700),(1368,500),(1024,500),(390,550)]:
                            p.set_viewport_size({"width":sw,"height":sh});p.wait_for_timeout(180);hover(x,y);check(kind,count,remaining,shield)
                        p.set_viewport_size({"width":w,"height":h});p.wait_for_timeout(180);hover(x,y);check(kind,count,remaining,shield)
                    assert snap()["tick"]==n and snap()["order"]=={"type":"idle"}
                observed.append({"kind":kind,"tick":n,"count":count,"remaining":remaining,"shield":shield,"hp":hp,"nativeOrdinaryDamage":v["preview"]["damage"]})
        dead=tick(706);assert any(e["type"]=="death" and e["entityId"]==ID and e["tick"]==706 for e in dead)
        assert not next(h for h in snap()["aiTactics"] if h["id"]==ID)["alive"];expect(cue).to_have_count(0)
        assert not errors,errors
        print(json.dumps({"viewport":[w,h],"smooth":smooth,"baseline":baseline,"actualNativeSamples":observed,"visibleReadout":not baseline,"offscreenDirectOrderNoCue":True,"pauseRetains":True,"deathCleared":True},ensure_ascii=False),flush=True)
    finally:ctx.close()
if __name__=="__main__":
    ap=argparse.ArgumentParser();ap.add_argument("--url",required=True);ap.add_argument("--chromium",required=True);ap.add_argument("--baseline",action="store_true");ap.add_argument("--smooth",action="store_true");args=ap.parse_args()
    with sync_playwright() as pl:
        b=pl.chromium.launch(executable_path=args.chromium,headless=True,args=["--no-sandbox","--disable-dev-shm-usage"])
        for w,h in [(1368,912),(1024,768),(390,844)]:scenario(b,args.url,w,h,args.baseline,args.smooth)
        b.close()
