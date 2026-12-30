"""Real touch target cancellation, independent of stopping or spending an ability."""
import argparse,json,math
from pathlib import Path
from playwright.sync_api import sync_playwright,expect

def scenario(browser,url,w,h,baseline):
    page=browser.new_page(viewport={"width":1368,"height":912},has_touch=True);errors=[];page.on("pageerror",lambda e:errors.append(str(e)))
    try:
        page.goto(url,wait_until="networkidle");page.get_by_test_id("hero-arcanist").tap();page.get_by_test_id("start-game").tap();page.wait_for_function("window.__TRILANE_TEST__.snapshot()?.player");assert page.evaluate("document.pointerLockElement===null")
        page.get_by_test_id("pause-toggle").tap();expect(page.get_by_test_id("pause-toggle")).to_contain_text("继续")
        canvas=page.get_by_test_id("battle-canvas");mm=page.get_by_test_id("minimap");banner=page.get_by_test_id("targeting-status");q=page.get_by_test_id("ability-Q");wbtn=page.get_by_test_id("ability-W");a=page.get_by_test_id("attack-move-toggle");m=page.get_by_test_id("move-target-toggle");stop=page.get_by_test_id("stop-command")
        def snap():return page.evaluate("window.__TRILANE_TEST__.snapshot(true)")
        def tick(n):
            old=snap()["tick"];assert old<=n
            if old<n:page.evaluate("n=>window.__TRILANE_TEST__.advanceSeconds(n/30)",n-old)
            assert snap()["tick"]==n;page.wait_for_timeout(140)
        def mapxy(x,y,integer=False):
            b=mm.bounding_box();assert b
            px=x/3200*b["width"];py=y/2200*b["height"]
            if integer:px=math.floor(px+.5);py=math.floor(py+.5)
            return (b["x"]+px,b["y"]+py)
        def mapright(x,y):page.mouse.click(*mapxy(x,y,True),button="right");page.wait_for_timeout(120)
        def pan(x,y):
            p=mapxy(x,y);assert mm.evaluate("(e,p)=>document.elementFromPoint(p[0],p[1])===e",p);page.touchscreen.tap(*p);page.wait_for_timeout(150)
        def screen(x,y):
            s=snap();b=canvas.bounding_box();p=(b["x"]+b["width"]/2+x-s["camera"]["x"],b["y"]+b["height"]/2+y-s["camera"]["y"])
            assert canvas.evaluate("(e,p)=>document.elementFromPoint(p[0],p[1])===e",p),(p,s["camera"]);return p
        def no_change(before):
            after=snap();assert before["player"]==after["player"] and before["order"]==after["order"] and before["tick"]==after["tick"] and before["timeScale"]==after["timeScale"]==.5
        def cleared():
            expect(banner).to_have_count(0);assert all(snap()[k] is None for k in ("abilityAim","attackAim","moveAim"))
        def key_cancel():
            canvas.focus();page.keyboard.press("Escape");cleared()
        def verify_toggle(button,label):
            button.tap();expect(banner).to_contain_text(label);before=snap()
            if not baseline:
                expect(button).to_have_attribute("aria-pressed","true");expect(banner).to_contain_text("再点")
                assert banner.evaluate("e=>getComputedStyle(e).pointerEvents")== "none"
                b=banner.bounding_box();assert b and b["x"]>=0 and b["x"]+b["width"]<=w+1
                assert button.evaluate("e=>{const b=e.getBoundingClientRect();return document.elementFromPoint(b.x+b.width/2,b.y+b.height/2)?.closest('button')===e}")
            button.tap()
            if baseline:expect(banner).to_contain_text(label);key_cancel()
            else:cleared();expect(button).to_have_attribute("aria-pressed","false")
            no_change(before)
            return True
        tick(30);assert mm.bounding_box()["width"]==204
        mapright(1460,1160);dest=snap()["order"]["destination"];assert abs(dest["x"]-1458.8235294117646)<1e-6 and abs(dest["y"]-1161.9718309859154)<1e-6,dest
        tick(45);page.set_viewport_size({"width":w,"height":h});page.wait_for_timeout(150)
        page.evaluate("window.cancelInputs=[];for(const name of ['pointerdown','touchstart','click','keydown'])document.addEventListener(name,e=>{if(e.isTrusted)window.cancelInputs.push([name,e.pointerType||'',e.target?.closest?.('[data-testid]')?.dataset?.testid||'',e.key||'']);},true)")
        for button,label in [(q,"奥术弹"),(wbtn,"霜冻领域"),(a,"攻击移动 A")]:verify_toggle(button,label)
        # Existing M already toggles without stopping; physical Q/A still
        # re-arm, not toggle, and actual right click/Esc cancels without order.
        m.tap();expect(banner).to_contain_text("强制移动 M");prior=snap();m.tap();cleared();no_change(prior)
        for key,label in [("q","奥术弹"),("a","攻击移动 A")]:
            canvas.focus();page.keyboard.press(key);page.keyboard.press(key);expect(banner).to_contain_text(label);prior=snap();key_cancel();no_change(prior)
        if not baseline:
            q.click();expect(banner).to_contain_text("奥术弹");prior=snap();q.click();cleared();no_change(prior)
            a.click();expect(banner).to_contain_text("攻击移动 A");prior=snap();a.click();cleared();no_change(prior)
        before=snap();tick(51);after=snap();assert math.hypot(after["player"]["position"]["x"]-before["player"]["position"]["x"],after["player"]["position"]["y"]-before["player"]["position"]["y"])>20 and before["order"]==after["order"]
        # Independent Stop clears aim but changes the native movement order.
        a.tap();expect(banner).to_contain_text("攻击移动 A");old=snap();stop.tap();cleared();assert snap()["order"]=={"type":"idle"} and snap()["player"]==old["player"]
        # Re-issue the exact same route at same paused tick. No world injection.
        page.set_viewport_size({"width":1368,"height":912});page.wait_for_timeout(150);mapright(1460,1160);assert snap()["order"]["destination"]==dest
        tick(255);page.set_viewport_size({"width":w,"height":h});page.wait_for_timeout(150);pan(1956,953);xy=screen(1956,953)
        q.tap();expect(banner).to_contain_text("奥术弹");prior=snap();page.mouse.move(*xy);page.wait_for_timeout(150);v=snap()["abilityAim"];assert v["valid"] and v["targetId"]=="creep-ember-mid-melee-41",v
        page.mouse.click(*xy,button="right");cleared();no_change(prior)
        q.tap();expect(banner).to_contain_text("奥术弹")
        # Cancel at a genuinely legal unit, then a real battlefield tap must
        # leave resources and original movement unchanged, not cast stale aim.
        if baseline:
            page.mouse.click(*xy,button="right");cleared()
        else:
            q.tap();cleared()
        no_change(prior);page.touchscreen.tap(*xy);page.wait_for_timeout(130);no_change(prior)
        q.tap();expect(banner).to_contain_text("奥术弹");page.touchscreen.tap(*xy);page.wait_for_timeout(180);cleared();after=snap()
        assert prior["player"]["mana"]-after["player"]["mana"]==65 and prior["order"]==after["order"] and prior["tick"]==after["tick"]
        expect(q).to_be_disabled();expect(q).to_have_attribute("data-readiness","cooldown")
        hits=[d for d in after["damagePopups"] if d["targetId"]==v["targetId"] and d["direction"]=="outgoing"]
        assert hits and hits[-1]["amount"]>0,hits
        inputs=page.evaluate("window.cancelInputs");assert all(any(x[:3]==["pointerdown","touch",name] for x in inputs) for name in ("ability-Q","ability-W","attack-move-toggle","move-target-toggle","stop-command"))
        assert not errors,errors
        return {"viewport":[w,h],"baseline":baseline,"repeatQWARearmed":baseline,"sameAimCancel":not baseline,"movementContinued":True,"stopDistinct":True,"physicalQARearmed":True,"nativeMUnchanged":True,"cancelledValidUnitNoStaleCast":True,"freshLegalQCost":65,"freshActualDamage":hits[-1]["amount"],"pageErrors":errors}
    finally:page.close()

def self_cast(browser,url,w,h):
    page=browser.new_page(viewport={"width":w,"height":h},has_touch=True)
    try:
        page.goto(url,wait_until="networkidle");page.get_by_test_id("hero-ranger").tap();page.get_by_test_id("start-game").tap();page.wait_for_function("window.__TRILANE_TEST__.snapshot()?.player");page.get_by_test_id("pause-toggle").tap();expect(page.get_by_test_id("pause-toggle")).to_contain_text("继续")
        def snap():return page.evaluate("window.__TRILANE_TEST__.snapshot()")
        r=page.get_by_test_id("ability-R");before=snap();r.tap();after=snap();assert before["player"]["mana"]-after["player"]["mana"]==110 and after["tick"]==before["tick"] and after["order"]==before["order"];expect(r).to_be_disabled();expect(page.get_by_test_id("targeting-status")).to_have_count(0);assert any(v["type"]=="attack-speed" for v in after["player"]["statuses"])
        return {"viewport":[w,h],"selfCastMana":110,"actualAttackSpeedStatus":True}
    finally:page.close()

def stunned(browser,url,baseline):
    # Reuse the exact already-verified R35 real route and known natural cast;
    # no generated pointer event and no injected native status.
    route=json.loads((Path.cwd()/"scripts"/"r35-meteor-route.json").read_text())
    page=browser.new_page(viewport={"width":1368,"height":912},has_touch=True);errors=[];page.on("pageerror",lambda e:errors.append(str(e)))
    try:
        page.goto(url,wait_until="networkidle");page.get_by_test_id("hero-ranger").tap();page.get_by_test_id("start-game").tap();page.wait_for_function("window.__TRILANE_TEST__.snapshot()?.player");page.get_by_test_id("pause-toggle").tap();expect(page.get_by_test_id("pause-toggle")).to_contain_text("继续")
        canvas=page.get_by_test_id("battle-canvas");mm=page.get_by_test_id("minimap");box=mm.bounding_box();assert (box["width"],box["height"])==(204,142)
        def snap():return page.evaluate("window.__TRILANE_TEST__.snapshot()")
        def tick(n):
            k=snap()["tick"];assert k<=n
            if k<n:events=page.evaluate("n=>window.__TRILANE_TEST__.advanceSeconds(n/30,true)",n-k)
            else:events=[]
            assert snap()["tick"]==n
            return events
        for cmd in route["route"]:
            tick(cmd["tick"]);page.mouse.click(box["x"]+cmd["x"],box["y"]+cmd["y"],button="right")
            actual=snap()["order"];assert actual["type"]=="move",actual
            d=actual["destination"];expected=cmd["dest"];assert abs(d["x"]-max(24,min(3176,expected["x"])))<1e-5 and abs(d["y"]-max(24,min(2176,expected["y"])))<1e-5,(cmd,actual)
        obs=route["nativeObservation"];events=tick(obs["tick"]);cast=next(e for e in events if e["type"]=="cast" and e["tick"]==obs["tick"] and e["heroId"]==obs["event"]["heroId"] and e["slot"]=="R")
        assert cast["position"]==obs["event"]["position"] and snap()["player"]["position"]==obs["player"]["position"]
        page.set_viewport_size({"width":390,"height":844});page.wait_for_timeout(180);page.get_by_test_id("stop-command").tap();assert snap()["order"]=={"type":"idle"}
        q=page.get_by_test_id("ability-Q");banner=page.get_by_test_id("targeting-status");q.tap();expect(banner).to_contain_text("贯风箭")
        impact=None;damage=None
        for _ in range(40):
            events=tick(snap()["tick"]+1)
            if any(e["type"]=="abilityImpact" and e["sourceId"]==cast["heroId"] and e["position"]==cast["position"] for e in events):
                impact=snap();playerId=next(r["id"] for t in impact["scoreboard"] for r in t["rows"] if r["isPlayer"])
                damage=next(e["amount"] for e in events if e["type"]=="damage" and e["sourceId"]==cast["heroId"] and e["targetId"]==playerId);break
        assert impact and damage>0 and impact["player"]["alive"] and any(x["type"]=="stun" for x in impact["player"]["statuses"])
        expect(q).to_have_attribute("data-readiness","stunned");expect(banner).to_contain_text("贯风箭");wbtn=page.get_by_test_id("ability-W");expect(wbtn).to_be_disabled()
        prior=snap();coords=q.bounding_box();assert coords
        if baseline:
            expect(q).to_be_disabled();page.touchscreen.tap(coords["x"]+coords["width"]/2,coords["y"]+coords["height"]/2);expect(banner).to_contain_text("贯风箭");canvas.focus();page.keyboard.press("Escape")
        else:
            expect(q).to_be_enabled();expect(q).to_have_attribute("aria-pressed","true");expect(page.get_by_test_id("ability-readiness-Q")).to_have_text("眩晕");assert "再次点击取消瞄准" in q.get_attribute("aria-label");q.tap()
        expect(banner).to_have_count(0);after=snap();assert prior["player"]==after["player"] and prior["order"]==after["order"] and prior["tick"]==after["tick"];expect(q).to_be_disabled();assert not errors,errors
        return {"viewport":[390,844],"baseline":baseline,"naturalStun":True,"actualMeteorDamage":damage,"blockedActiveSkillCancelable":not baseline,"noResourceOrOrderChange":True}
    finally:page.close()

def main():
    p=argparse.ArgumentParser();p.add_argument("--url",required=True);p.add_argument("--chromium",required=True);p.add_argument("--baseline",action="store_true");a=p.parse_args()
    with sync_playwright() as pl:
        b=pl.chromium.launch(executable_path=a.chromium,headless=True,args=["--no-sandbox","--disable-dev-shm-usage"])
        try:
            for w,h in [(1368,912),(1024,768),(390,844)]:
                print(json.dumps(scenario(b,a.url,w,h,a.baseline),ensure_ascii=False),flush=True);print(json.dumps(self_cast(b,a.url,w,h),ensure_ascii=False),flush=True)
            print(json.dumps(stunned(b,a.url,a.baseline),ensure_ascii=False),flush=True)
        finally:b.close()
if __name__=="__main__":main()
