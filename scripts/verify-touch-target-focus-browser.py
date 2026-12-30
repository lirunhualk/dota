"""Actual direct-attack target camera focus by touch versus the native F key."""
import argparse,json,math
from playwright.sync_api import sync_playwright,expect

def scenario(browser,url,w,h,baseline):
    page=browser.new_page(viewport={"width":w,"height":h},has_touch=True);errors=[];page.on("pageerror",lambda e:errors.append(str(e)))
    try:
        page.goto(url,wait_until="networkidle");page.get_by_test_id("hero-ranger").tap();page.get_by_test_id("start-game").tap();page.wait_for_function("window.__TRILANE_TEST__.snapshot()?.player");assert page.evaluate("document.pointerLockElement===null")
        pause=page.get_by_test_id("pause-toggle");pause.tap();expect(pause).to_contain_text("继续")
        canvas=page.get_by_test_id("battle-canvas");mm=page.get_by_test_id("minimap");focus=page.get_by_test_id("focus-attack-target");center=page.get_by_test_id("recenter-hero");banner=page.get_by_test_id("targeting-status");q=page.get_by_test_id("ability-Q");a=page.get_by_test_id("attack-move-toggle");m=page.get_by_test_id("move-target-toggle");stop=page.get_by_test_id("stop-command");hold=page.get_by_test_id("hold-position")
        target=(2080,815)
        def snap():return page.evaluate("window.__TRILANE_TEST__.snapshot(true)")
        def dist(p,q):return math.hypot(p["x"]-q["x"],p["y"]-q["y"])
        def clamp(p):return {"x":max(w/2,min(3200-w/2,p["x"])),"y":max(h/2,min(2200-h/2,p["y"]))}
        def maptap(p):
            box=mm.bounding_box();xy=(box["x"]+box["width"]*p[0]/3200,box["y"]+box["height"]*p[1]/2200)
            assert mm.evaluate("(e,p)=>document.elementFromPoint(p[0],p[1])===e",xy),(xy,box)
            page.touchscreen.tap(*xy);page.wait_for_timeout(150)
        def screen(p):
            s=snap();b=canvas.bounding_box();xy=(b["x"]+b["width"]/2+p[0]-s["camera"]["x"],b["y"]+b["height"]/2+p[1]-s["camera"]["y"])
            assert canvas.evaluate("(e,p)=>document.elementFromPoint(p[0],p[1])===e",xy),(xy,s["camera"]);return xy
        def advance(seconds):page.evaluate("s=>window.__TRILANE_TEST__.advanceSeconds(s)",seconds);page.wait_for_timeout(140)
        def unchanged(prior):
            s=snap();assert prior["tick"]==s["tick"] and prior["order"]==s["order"] and prior["player"]==s["player"] and prior["timeScale"]==s["timeScale"]==.5
            expect(banner).to_contain_text("贯风箭");return s
        def at_target():
            page.wait_for_timeout(150);s=snap();err=dist(s["camera"],clamp({"x":target[0],"y":target[1]}));assert err<2,(s["camera"],err);return s,err
        def at_hero():
            page.wait_for_timeout(150);s=snap();assert dist(s["camera"],clamp(s["player"]["position"]))<2,(s["camera"],s["player"]["position"]);return s
        if baseline:expect(focus).to_have_count(0)
        else:expect(focus).to_be_visible();expect(focus).to_be_disabled()
        # Real touch A target selection issues a direct attack, no injected order.
        maptap(target);xy=screen(target);a.tap();page.touchscreen.tap(*xy);page.wait_for_timeout(140);direct=snap()
        assert direct["order"]=={"type":"attack","targetId":"tower-ember-mid-t1-20"},direct["order"]
        assert dist(direct["player"]["position"],{"x":target[0],"y":target[1]})>700
        q.tap();expect(banner).to_contain_text("贯风箭");maptap((500,1830));far=snap();assert abs(far["camera"]["x"]-target[0])>w/2 and far["order"]==direct["order"]
        page.evaluate("window.focusInputs=[];for(const name of ['pointerdown','click','keydown'])document.addEventListener(name,e=>{if(e.isTrusted)window.focusInputs.push([name,e.pointerType||'',e.target?.closest?.('[data-testid]')?.dataset?.testid||'',e.key||'']);},true)")
        if baseline:
            canvas.focus();page.keyboard.press("f");s,err=at_target();unchanged(far)
            assert any(e[0]=="keydown" and e[3].lower()=="f" for e in page.evaluate("window.focusInputs"))
            return {"viewport":[w,h],"baseline":True,"touchFocusAbsent":True,"actualKeyboardTargetFocusError":err,"orderAndAimPreserved":True,"pageErrors":errors}
        expect(focus).to_be_enabled();controls=[pause,page.get_by_test_id("speed-toggle"),page.get_by_test_id("pointer-lock-toggle"),center,focus,page.get_by_role("button",name="打开操作说明"),page.get_by_test_id("scoreboard-toggle")]
        boxes=[e.bounding_box() for e in controls];assert boxes[4]["width"]>=32 and boxes[4]["height"]>=32
        for e,b in zip(controls,boxes):
            assert b and 0<=b["x"] and b["x"]+b["width"]<=w+1 and 0<=b["y"] and b["y"]+b["height"]<=h+1,b
            assert e.evaluate("e=>{const b=e.getBoundingClientRect();return document.elementFromPoint(b.x+b.width/2,b.y+b.height/2)?.closest('button')===e}")
        for i,b in enumerate(boxes):
            for aa in boxes[:i]:assert not(min(b["x"]+b["width"],aa["x"]+aa["width"])-max(b["x"],aa["x"])>1 and min(b["y"]+b["height"],aa["y"]+aa["height"])-max(b["y"],aa["y"])>1),(b,aa)
        badge=page.locator(".pause-banner").bounding_box();assert badge
        for b in boxes+[mm.bounding_box(),*[page.get_by_test_id("ability-"+k).bounding_box() for k in "QWER"]]:
            assert b and not(min(badge["x"]+badge["width"],b["x"]+b["width"])-max(badge["x"],b["x"])>1 and min(badge["y"]+badge["height"],b["y"]+b["height"])-max(badge["y"],b["y"])>1),(badge,b)
        focus.tap();s,err=at_target();unchanged(far)
        assert any(e[:3]==["pointerdown","touch","focus-attack-target"] for e in page.evaluate("window.focusInputs"))
        center.tap();at_hero();unchanged(far)
        focus.click();at_target();unchanged(far)
        # Preserve original keyboard F and existing independent hero follow.
        center.tap();at_hero();canvas.focus();page.keyboard.press("f");at_target();unchanged(far)
        canvas.focus();page.keyboard.down("Space");advance(.5);follow=at_hero();assert follow["order"]==far["order"] and dist(follow["player"]["position"],far["player"]["position"])>40
        focus.tap();at_target();advance(.3);after,_=at_target();assert after["order"]==follow["order"] and dist(after["player"]["position"],follow["player"]["position"])>30
        page.keyboard.up("Space");expect(banner).to_contain_text("贯风箭")
        # Stop cancels aim and actual order; no fake target from idle/H/A/M.
        stop.tap();expect(banner).to_have_count(0);expect(focus).to_be_disabled();saved=snap()
        b=focus.bounding_box();page.touchscreen.tap(b["x"]+b["width"]/2,b["y"]+b["height"]/2);page.wait_for_timeout(150);assert dist(snap()["camera"],saved["camera"])<2
        hold.tap();expect(focus).to_be_disabled()
        a.tap();maptap((800,1600));assert snap()["order"]["type"]=="attackMove";expect(focus).to_be_disabled()
        m.tap();maptap((1000,1450));assert snap()["order"]["type"]=="move";expect(focus).to_be_disabled()
        # Layout remains stable when actionable state changes.
        assert focus.bounding_box()==boxes[4];assert not errors,errors
        return {"viewport":[w,h],"baseline":False,"touchTargetFocusError":err,"actualMouseAndKeyboardFocus":True,"heroRecenterDistinct":True,"realSpaceFollowReleasedByFocus":True,"nativeAttackAndAimPreserved":True,"disabledOtherOrders":True,"stableButtonDimensions":[boxes[4]["width"],boxes[4]["height"]],"pauseBadgeNoOverlap":True,"pageErrors":errors}
    finally:page.close()

def main():
    p=argparse.ArgumentParser();p.add_argument("--url",required=True);p.add_argument("--chromium",required=True);p.add_argument("--baseline",action="store_true");a=p.parse_args()
    with sync_playwright() as pl:
        b=pl.chromium.launch(executable_path=a.chromium,headless=True,args=["--no-sandbox","--disable-dev-shm-usage"])
        try:
            for w,h in [(1368,912),(1024,768),(390,844)]:print(json.dumps(scenario(b,a.url,w,h,a.baseline),ensure_ascii=False),flush=True)
        finally:b.close()
if __name__=="__main__":main()
