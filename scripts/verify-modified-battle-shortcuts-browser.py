"""Trusted physical keyboard combinations must not issue ordinary game orders."""
import argparse,json,math
from playwright.sync_api import sync_playwright,expect

def scenario(browser,url,w,h,smooth,baseline):
    ctx=browser.new_context(viewport={"width":w,"height":h},device_scale_factor=2 if smooth else 1);page=ctx.new_page()
    errors=[];page.on("pageerror",lambda e:errors.append(str(e)))
    try:
        page.goto(url,wait_until="networkidle")
        if smooth:
            page.get_by_test_id("display-quality-menu").click()
            expect(page.get_by_test_id("display-quality-menu")).to_have_attribute("aria-pressed","true")
        page.get_by_test_id("hero-ranger").click();page.get_by_test_id("start-game").click()
        page.wait_for_function("window.__TRILANE_TEST__?.snapshot()?.status==='playing'")
        page.keyboard.press("p");expect(page.get_by_test_id("pause-toggle")).to_contain_text("继续")
        if page.evaluate("!!document.pointerLockElement"):
            page.keyboard.press("Escape");page.wait_for_function("document.pointerLockElement===null && !window.__TRILANE_TEST__.snapshot().pointerLocked")
        canvas=page.get_by_test_id("battle-canvas")
        if smooth:assert canvas.evaluate("e=>e.width===Math.round(e.getBoundingClientRect().width*1.35)")
        def snap():return page.evaluate("window.__TRILANE_TEST__.snapshot()")
        def dist(a,b):return math.hypot(a["x"]-b["x"],a["y"]-b["y"])
        def center():
            x,y=int(w*.46),int(h*.42);page.mouse.move(w*.40,h*.41);page.mouse.move(x,y);page.wait_for_timeout(100)
            assert canvas.evaluate("(e,p)=>document.elementFromPoint(p[0],p[1])===e",[x,y]);canvas.focus();return x,y
        def move():
            x,y=center();page.mouse.click(x,y,button="right");page.wait_for_timeout(110)
            assert snap()["order"]["type"]=="move",snap()["order"]
            canvas.focus()
        def aim():return page.get_by_test_id("targeting-status").text_content() if page.get_by_test_id("targeting-status").count() else ""
        def game_native(s):return {k:s[k] for k in ("player","order","tick","timeScale")}
        def inputs():return page.evaluate("window.r80Keys")
        def clear():page.evaluate("window.r80Keys=[]")
        def check_event(key,modifier,expected_prevented):
            got=[e for e in inputs() if e["key"].lower()==key.lower() and e[modifier]]
            assert got and all(e["trusted"] for e in got),inputs()
            assert all(e["prevented"]==expected_prevented for e in got),got
            return got
        page.evaluate("""window.r80Keys=[];window.addEventListener('keydown',e=>window.r80Keys.push({key:e.key,ctrl:e.ctrlKey,alt:e.altKey,meta:e.metaKey,shift:e.shiftKey,composing:e.isComposing,repeat:e.repeat,prevented:e.defaultPrevented,trusted:e.isTrusted,target:e.target?.getAttribute?.('data-testid')}))""")
        move();old=snap();clear();page.keyboard.press("Control+a");page.wait_for_timeout(120)
        resultA=aim();eventsA=check_event("a","ctrl",baseline)
        if baseline:assert "攻击移动" in resultA,resultA
        else:assert resultA=="",resultA
        assert game_native(snap())==game_native(old)
        page.keyboard.press("Escape");expect(page.get_by_test_id("targeting-status")).to_have_count(0)
        move();old=snap();clear();page.keyboard.press("Alt+q");page.wait_for_timeout(120)
        resultQ=aim();eventsQ=check_event("q","alt",baseline)
        if baseline:assert "贯风箭" in resultQ,resultQ
        else:assert resultQ=="",resultQ
        assert game_native(snap())==game_native(old)
        page.keyboard.press("Escape");expect(page.get_by_test_id("targeting-status")).to_have_count(0)
        move();old=snap();clear();page.keyboard.press("Meta+h");page.wait_for_timeout(120)
        resultH=snap()["order"];eventsH=check_event("h","meta",baseline)
        if baseline:assert resultH["type"]=="hold",resultH
        else:assert resultH==old["order"],resultH
        assert snap()["player"]==old["player"] and snap()["tick"]==old["tick"]
        # Move camera to the interior via actual minimap, then use a real
        # modified arrow hold, not synthetic DOM events.
        mm=page.get_by_test_id("minimap");b=mm.bounding_box()
        page.mouse.click(b["x"]+b["width"]*.5,b["y"]+b["height"]*.5);center();page.wait_for_timeout(100)
        old=snap();clear();page.keyboard.down("Control");page.keyboard.down("ArrowRight");page.wait_for_timeout(350);page.keyboard.up("ArrowRight");page.keyboard.up("Control");page.wait_for_timeout(100)
        after=snap();motion=dist(old["camera"],after["camera"]);eventsArrow=check_event("ArrowRight","ctrl",baseline)
        if baseline:assert motion>30,(old["camera"],after["camera"])
        else:assert motion<2,(old["camera"],after["camera"])
        assert game_native(after)==game_native(old)
        # Existing plain/Shift/Space/Escape continue working, same paused
        # game and original rules; genuine plain arrow motion recovered.
        center();page.keyboard.press("Shift+a");expect(page.get_by_test_id("targeting-status")).to_contain_text("攻击移动");page.keyboard.press("Escape")
        page.keyboard.press("q");expect(page.get_by_test_id("targeting-status")).to_contain_text("贯风箭");page.keyboard.press("Escape")
        page.keyboard.press("m");expect(page.get_by_test_id("targeting-status")).to_contain_text("强制移动");page.keyboard.press("Escape")
        page.keyboard.press("h");assert snap()["order"]["type"]=="hold"
        page.keyboard.press("s");assert snap()["order"]["type"]=="idle"
        old=snap();page.keyboard.down("ArrowLeft");page.wait_for_timeout(350);page.keyboard.up("ArrowLeft");page.wait_for_timeout(100);plainMotion=dist(old["camera"],snap()["camera"]);assert plainMotion>30
        page.keyboard.press("Space");page.wait_for_timeout(100);player=snap()["player"]["position"]
        desired={"x":max(w/2,min(3200-w/2,player["x"])),"y":max(h/2,min(2200-h/2,player["y"]))};assert dist(snap()["camera"],desired)<2,(snap()["camera"],desired)
        page.keyboard.press("p");expect(page.get_by_test_id("pause-toggle")).to_contain_text("暂停");page.keyboard.press("p");expect(page.get_by_test_id("pause-toggle")).to_contain_text("继续")
        assert not errors,errors
        return {"viewport":[w,h],"smooth":smooth,"baseline":baseline,"ctrlA":resultA,"altQ":resultQ,"metaH":resultH,"modifiedArrowTravel":motion,"plainArrowTravel":plainMotion,"trusted":[eventsA,eventsQ,eventsH,eventsArrow],"plainShiftAndSpacePreserved":True,"pageErrors":errors}
    finally:ctx.close()
def main():
    p=argparse.ArgumentParser();p.add_argument("--url",required=True);p.add_argument("--chromium",required=True);p.add_argument("--baseline",action="store_true");p.add_argument("--smooth",action="store_true");a=p.parse_args()
    with sync_playwright() as pl:
        browser=pl.chromium.launch(executable_path=a.chromium,headless=True,args=["--no-sandbox","--disable-dev-shm-usage"])
        try:
            for w,h in [(1368,912),(1024,768),(390,844)]:
                print(json.dumps(scenario(browser,a.url,w,h,a.smooth,a.baseline),ensure_ascii=False),flush=True)
        finally:browser.close()
if __name__=="__main__":main()
