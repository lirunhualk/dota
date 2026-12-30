"""Real lane participation and current experience HUD."""
import argparse,json,math
from playwright.sync_api import sync_playwright,expect
def scenario(b,url,w,h,baseline,smooth):
    ctx=b.new_context(viewport={"width":w,"height":h},has_touch=True,device_scale_factor=2 if smooth else 1);p=ctx.new_page();errors=[];p.on("pageerror",lambda e:errors.append(str(e)))
    try:
        p.goto(url,wait_until="networkidle")
        if smooth:p.get_by_test_id("display-quality-menu").tap();expect(p.get_by_test_id("display-quality-menu")).to_have_attribute("aria-pressed","true")
        p.get_by_test_id("hero-ranger").tap();p.get_by_test_id("start-game").tap();p.wait_for_function("window.__TRILANE_TEST__.snapshot()?.player");p.get_by_test_id("pause-toggle").tap();expect(p.get_by_test_id("pause-toggle")).to_contain_text("继续")
        c=p.get_by_test_id("battle-canvas");mm=p.get_by_test_id("minimap");a=p.get_by_test_id("attack-move-toggle");bar=p.locator(".experience-track");cue=p.get_by_test_id("player-experience");label=p.get_by_test_id("player-experience-label")
        if smooth:assert c.evaluate("e=>window.devicePixelRatio===2&&e.width===Math.round(e.getBoundingClientRect().width*1.35)")
        def snap():return p.evaluate("window.__TRILANE_TEST__.snapshot()")
        def own(s):return next(r for team in s["scoreboard"] for r in team["rows"] if r["isPlayer"])
        def tick(n):
            old=snap()["tick"];assert old<=n
            ev=p.evaluate("n=>n?window.__TRILANE_TEST__.advanceSeconds(n/30,true):[]",n-old);assert snap()["tick"]==n;p.wait_for_timeout(120);return ev
        def point():
            m=mm.bounding_box()
            return (m["x"]+math.floor(1460/3200*m["width"]+.5),m["y"]+math.floor(1160/2200*m["height"]+.5))
        def check(s):
            lv=own(s)["level"];width=float(bar.locator("span").evaluate("e=>parseFloat(e.style.width)"));assert 0<=width<=100
            expect(bar).to_be_visible()
            if baseline:
                expect(cue).to_have_count(0);expect(label).to_have_count(0);expect(bar).to_have_attribute("title","当前等级经验")
                assert not bar.get_attribute("role") and p.locator(".level-badge").is_visible()==(w>600)
            else:
                native=s["player"];assert native["level"]==lv;xp,need=native["xp"],native["xpToNext"]
                expect(cue).to_be_visible();expect(label).to_be_visible();assert label.inner_text()==(f"等级 {lv} · 满级" if need==0 else f"等级 {lv} · 经验 {math.floor(xp)}/{need}")
                if need>0:
                    assert abs(width-xp/need*100)<.001,(width,xp,need)
                    expect(bar).to_have_attribute("role","progressbar");assert abs(float(bar.get_attribute("aria-valuenow"))-xp)<1e-7;assert int(bar.get_attribute("aria-valuemax"))==need
                else:assert width==100;expect(bar).to_have_attribute("aria-valuetext","满级")
                box=cue.bounding_box();assert box and box["x"]>=0 and box["y"]>=0 and box["x"]+box["width"]<=w+1 and box["y"]+box["height"]<=h+1;assert cue.evaluate("e=>e.scrollWidth<=e.clientWidth+1&&e.scrollHeight<=e.clientHeight+1");assert label.evaluate("e=>e.scrollWidth<=e.clientWidth+1")
                ctrls=[mm,a,p.get_by_test_id("hold-position"),p.get_by_test_id("stop-command"),p.get_by_test_id("move-target-toggle"),p.get_by_test_id("pause-toggle"),p.get_by_test_id("speed-toggle"),*[p.get_by_test_id("ability-"+k) for k in "QWER"]]
                for ctrl in ctrls:
                    rr=ctrl.bounding_box()
                    if rr:assert not(min(box["x"]+box["width"],rr["x"]+rr["width"])-max(box["x"],rr["x"])>1 and min(box["y"]+box["height"],rr["y"]+rr["height"])-max(box["y"],rr["y"])>1),(box,rr)
            return [lv,width]
        tick(30);s0=snap();assert own(s0)["level"]==1;assert check(s0)==[1,0]
        p.mouse.click(*point(),button="right");p.wait_for_timeout(100);assert snap()["order"]["type"]=="move"
        up=[];partial=None;first_death=None
        for end in range(10,221,10):
            ev=tick(end*30);s=snap();native=own(s);lv,width=check(s)
            if 0<width<100 and partial is None:partial=[end,lv,width]
            for event in ev:
                if event["type"]=="levelUp" and event["heroId"]==native["id"]:up.append([event["tick"],event["level"]])
            if not s["player"]["alive"] and first_death is None:first_death=[end,lv,width]
            if lv>=3 and partial and len(up)>=2:break
            if s["player"]["alive"]:
                a.tap();p.touchscreen.tap(*point());assert snap()["order"]["type"]=="attackMove"
        assert partial and len(up)>=2 and [x[1] for x in up[:2]]==[2,3] and own(snap())["level"]>=3,(partial,up,snap()["time"])
        # Freeze the observed exact parent route and actual level-up ticks;
        # compact minimap quantization intentionally differs from desktop.
        assert up[:2]==([[1867,2],[3461,3]] if w==390 else [[1786,2],[3604,3]]),(w,up)
        assert partial[:2]==[40,1] and abs(partial[2]-56.6667)<.001,partial
        assert first_death==[20,1,0.0],first_death
        pre=snap();preDisplay=check(pre);p.wait_for_timeout(320);assert snap()["tick"]==pre["tick"] and snap()["player"]==pre["player"];assert check(snap())==preDisplay
        speed=p.get_by_test_id("speed-toggle")
        for v in [1,2,.5]:
            speed.tap();expect(speed).to_contain_text("×"+str(v));assert snap()["tick"]==pre["tick"];assert check(snap())==preDisplay
        if not baseline:
            # Real Chromium fat-finger adjustment formerly targeted the
            # adjacent H button even when elementFromPoint hit the XP strip.
            p.evaluate("""window.r65input=[];for(const n of ['pointerdown','pointerup','mousedown','mouseup','click'])window.addEventListener(n,e=>{if(e.isTrusted)window.r65input.push({n,strip:!!e.target.closest('[data-testid=player-experience]'),hold:!!e.target.closest('[data-testid=hold-position]')})},true)""")
            before=snap();cue.tap();after=snap();p.wait_for_timeout(180);late=snap();inputs=p.evaluate("window.r65input")
            assert before["player"]==after["player"]==late["player"] and before["order"]==after["order"]==late["order"] and before["tick"]==after["tick"]==late["tick"],(inputs,before["order"],after["order"],late["order"])
            assert any(x["n"]=="pointerdown" and x["strip"] for x in inputs) and not any(x["hold"] for x in inputs),inputs
            # Genuine adjacent H tap still executes its native hold command.
            for _ in range(40):
                if snap()["player"]["alive"]:break
                tick(snap()["tick"]+30)
            assert snap()["player"]["alive"],"actual player never respawned for adjacent-H check"
            p.get_by_test_id("hold-position").tap();assert snap()["order"]["type"]=="hold"
            assert any(x["n"]=="pointerdown" and x["hold"] for x in p.evaluate("window.r65input"))
            print(json.dumps({"PASSIVE_STRIP_TRUSTED_TAP":True,"viewport":[w,h],"smooth":smooth,"input":inputs,"orderUnchanged":True,"realAdjacentHStillWorks":True}),flush=True)
        assert not errors,errors
        print(json.dumps({"viewport":[w,h],"baseline":baseline,"smooth":smooth,"partialExperience":partial,"actualLevelUps":up,"lastLevel":own(snap())["level"],"currentBarPercent":preDisplay[1],"nativeDeath":first_death,"pauseAndSpeedPreserved":True,"readOnly":True,"pageErrors":errors},ensure_ascii=False),flush=True)
    finally:ctx.close()
if __name__=="__main__":
    ap=argparse.ArgumentParser();ap.add_argument("--url",required=True);ap.add_argument("--chromium",required=True);ap.add_argument("--baseline",action="store_true");ap.add_argument("--smooth",action="store_true");a=ap.parse_args()
    with sync_playwright() as pl:
        b=pl.chromium.launch(executable_path=a.chromium,headless=True,args=["--no-sandbox","--disable-dev-shm-usage"])
        try:
            for w,h in [(1368,912),(1024,768),(390,844)]:scenario(b,a.url,w,h,a.baseline,a.smooth)
        finally:b.close()
