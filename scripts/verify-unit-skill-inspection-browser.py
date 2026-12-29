"""Fixed-seed real mouse input: selected spell target is not the ordinary attack hover."""
import argparse,json,math
from playwright.sync_api import sync_playwright,expect

def scenario(browser,url,w,h,baseline):
    page=browser.new_page(viewport={"width":1368,"height":912});errors=[]
    page.on("pageerror",lambda e:errors.append(str(e)))
    try:
        page.goto(url,wait_until="networkidle");page.get_by_test_id("hero-arcanist").click();page.get_by_test_id("start-game").click()
        page.wait_for_function("window.__TRILANE_TEST__.snapshot()?.pointerLocked")
        page.keyboard.press("p");expect(page.get_by_test_id("pause-toggle")).to_contain_text("继续")
        page.keyboard.press("Escape");page.wait_for_function("document.pointerLockElement===null && !window.__TRILANE_TEST__.snapshot().pointerLocked")
        canvas=page.get_by_test_id("battle-canvas");mm=page.get_by_test_id("minimap");panel=page.get_by_test_id("target-inspection")
        def snap():return page.evaluate("window.__TRILANE_TEST__.snapshot(true)")
        def advance_to(tick):
            before=snap()["tick"];assert before<=tick,(before,tick)
            if before<tick:page.evaluate("n=>window.__TRILANE_TEST__.advanceSeconds(n/30)",tick-before)
            assert snap()["tick"]==tick,snap()["tick"]
        def mapclick(x,y,button="left",integer=False):
            box=mm.bounding_box();assert box
            px=x/3200*box["width"];py=y/2200*box["height"]
            if integer:px=math.floor(px+.5);py=math.floor(py+.5)
            page.mouse.click(box["x"]+px,box["y"]+py,button=button)
            page.wait_for_timeout(120)
        def focus_point(x,y):mapclick(x,y)
        def hover(x,y):
            c=snap()["camera"];r=canvas.bounding_box()
            xy=(r["x"]+r["width"]/2+x-c["x"],r["y"]+r["height"]/2+y-c["y"])
            assert canvas.evaluate("(e,p)=>document.elementFromPoint(p[0],p[1])===e",xy),(xy,c)
            page.mouse.move(*xy);page.wait_for_timeout(160)
            return xy
        def aim():
            canvas.focus();page.keyboard.press("q")
            expect(page.get_by_test_id("targeting-status")).to_contain_text("奥术弹")
            page.wait_for_timeout(160)
        def same_target(id):
            expect(panel).to_have_attribute("data-target-id",id)
        def aim_panel(id,valid):
            same_target(id)
            expect(panel).to_contain_text("技能目标")
            expect(panel).to_contain_text("奥术弹")
            expect(panel).to_contain_text("施法距离")
            expect(panel).not_to_contain_text("你的普攻")
            expect(page.get_by_test_id("unit-skill-target-readiness")).to_contain_text("可施放" if valid else "目标超出施法距离")
            assert panel.evaluate("e=>getComputedStyle(e).pointerEvents")=="none"
        advance_to(30)
        box=mm.bounding_box();assert (box["width"],box["height"])==(204,142),box
        mapclick(1460,1160,button="right",integer=True)
        order=snap()["order"];assert order["type"]=="move"
        assert abs(order["destination"]["x"]-1458.8235294117646)<1e-6 and abs(order["destination"]["y"]-1161.9718309859154)<1e-6,order
        advance_to(45)
        page.set_viewport_size({"width":w,"height":h});page.wait_for_timeout(120)
        # Exact native seed20260728 audit: the point is inside tower attack
        # selection but also inside the larger unit-only spell halo of a creep.
        focus_point(2588,397);xy=hover(2588,397)
        same_target("tower-ember-top-t2-19");aim()
        v=snap()["abilityAim"];assert v["targetId"]=="creep-ember-top-melee-37" and not v["valid"] and v["reason"]=="目标超出施法距离",v
        if baseline:same_target("tower-ember-top-t2-19")
        else:aim_panel(v["targetId"],False)
        old=snap();page.mouse.click(*xy);page.wait_for_timeout(160)
        assert snap()["player"]["mana"]==old["player"]["mana"] and snap()["order"]==old["order"]
        expect(page.get_by_test_id("targeting-status")).to_have_count(1)
        # Tower center cannot be selected by unit spell; no stale fallback.
        hover(2570,345);v=snap()["abilityAim"]
        assert not v["valid"] and v.get("targetId") is None and v["reason"]=="需要选择一个敌方单位",v
        if baseline:same_target("tower-ember-top-t2-19")
        else:expect(panel).to_have_count(0)
        page.mouse.click(*hover(2570,345),button="right");expect(page.get_by_test_id("targeting-status")).to_have_count(0)
        same_target("tower-ember-top-t2-19")
        # Ground-target W keeps ordinary hover information, not a false unit.
        page.keyboard.press("w");expect(page.get_by_test_id("targeting-status")).to_contain_text("霜冻领域")
        same_target("tower-ember-top-t2-19");assert not snap()["abilityAim"].get("targetId")
        page.mouse.click(*hover(2570,345),button="right");expect(page.get_by_test_id("targeting-status")).to_have_count(0)
        advance_to(255);focus_point(1956,953);xy=hover(1956,953)
        # This fixed natural point lies 59 units from radius16 melee creep;
        # ordinary attack does not pick any target, Q's halo legally does.
        expect(panel).to_have_count(0)
        aim();v=snap()["abilityAim"]
        assert v["valid"] and v["targetId"]=="creep-ember-mid-melee-41",v
        target=next(c for c in snap()["creepTactics"] if c["id"]==v["targetId"])
        assert math.hypot(1956-target["position"]["x"],953-target["position"]["y"])>target["radius"]+32
        assert math.hypot(1956-target["position"]["x"],953-target["position"]["y"])<=target["radius"]+55
        if baseline:expect(panel).to_have_count(0)
        else:aim_panel(v["targetId"],True)
        prior=snap();page.mouse.click(*xy);page.wait_for_timeout(180);after=snap()
        assert prior["player"]["mana"]-after["player"]["mana"]==65,(prior["player"],after["player"])
        expect(page.get_by_test_id("targeting-status")).to_have_count(0)
        expect(page.get_by_test_id("ability-Q")).to_be_disabled()
        hits=[d for d in after["damagePopups"] if d["targetId"]==target["id"] and d["direction"]=="outgoing"]
        assert hits and hits[-1]["amount"]>0,hits
        orbs=[a for a in after["visuals"] if a["kind"]=="orb" and a["from"]==prior["player"]["position"] and a["to"]==target["position"]]
        assert orbs,after["visuals"]
        page.keyboard.press("q");expect(page.get_by_test_id("targeting-status")).to_have_count(0)
        expect(panel).to_have_count(0)
        assert after["tick"]==prior["tick"] and after["order"]==prior["order"] and not errors,errors
        return {"viewport":[w,h],"baseline":baseline,"overlapOrdinary":"tower-ember-top-t2-19","overlapSpell":"creep-ember-top-melee-37","overlapInspectionMatchesSpell":not baseline,"validHaloInspectionMatchesSpell":not baseline,"outOfRangeRejected":True,"towerOnlyExcluded":not baseline,"validHaloTarget":target["id"],"actualMana":65,"actualDamage":hits[-1]["amount"],"orbActualEndpoint":orbs[-1]["to"],"groundHoverUnchanged":True,"cooldownCannotArm":True,"orderAndTickUnchanged":True,"pageErrors":errors}
    finally:page.close()

def main():
    p=argparse.ArgumentParser();p.add_argument("--url",required=True);p.add_argument("--chromium",required=True);p.add_argument("--baseline",action="store_true");a=p.parse_args()
    with sync_playwright() as pl:
        b=pl.chromium.launch(executable_path=a.chromium,headless=True,args=["--no-sandbox","--disable-dev-shm-usage"])
        try:
            for w,h in [(1368,912),(1024,768),(390,844)]:
                print(json.dumps(scenario(b,a.url,w,h,a.baseline),ensure_ascii=False),flush=True)
        finally:b.close()
if __name__=="__main__":main()
