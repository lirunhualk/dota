"""Real self-cast buff readouts, inactive countdown/pause, and offscreen HUD."""
import argparse,json,math
from playwright.sync_api import sync_playwright,expect

def scenario(browser,url,w,h,baseline):
    page=browser.new_page(viewport={"width":w,"height":h});errors=[];page.on("pageerror",lambda e:errors.append(str(e)))
    try:
        page.goto(url,wait_until="networkidle");page.get_by_test_id("hero-guardian").click();page.get_by_test_id("start-game").click()
        page.wait_for_function("window.__TRILANE_TEST__.snapshot()?.pointerLocked")
        page.keyboard.press("p");expect(page.get_by_test_id("pause-toggle")).to_contain_text("继续")
        page.keyboard.press("Escape");page.wait_for_function("document.pointerLockElement===null")
        def snap():return page.evaluate("window.__TRILANE_TEST__.snapshot()")
        def advance(n):return page.evaluate("seconds=>{window.__TRILANE_TEST__.advanceSeconds(seconds);return window.__TRILANE_TEST__.snapshot()}",n)
        strip=page.get_by_test_id("player-effects");shield=page.get_by_test_id("player-effect-shield");speed=page.get_by_test_id("player-effect-move-speed")
        expect(strip).to_have_count(0);before=snap();wbox=page.get_by_test_id("ability-W").bounding_box();ebox=page.get_by_test_id("ability-E").bounding_box()
        page.get_by_test_id("ability-W").click();expect(page.get_by_test_id("ability-W")).to_be_disabled()
        page.get_by_test_id("ability-E").click();expect(page.get_by_test_id("ability-E")).to_be_disabled()
        cast=snap();assert before["player"]["mana"]-cast["player"]["mana"]==145,(before["player"],cast["player"])
        if baseline:
            expect(strip).to_have_count(0);assert not errors,errors
            return {"viewport":[w,h],"baseline":True,"actualCastManaCost":145,"statusReadoutAbsent":True,"pageErrors":errors}
        actual={s["type"]:s for s in cast["player"]["statuses"]}
        assert actual["shield"]["remaining"]==5 and actual["move-speed"]["remaining"]==4,actual
        expect(shield).to_contain_text("护盾 "+str(round(actual["shield"]["magnitude"],1)).removesuffix(".0")+" · 5.0s")
        expect(speed).to_contain_text("加速 · 4.0s")
        assert page.get_by_test_id("ability-W").bounding_box()==wbox and page.get_by_test_id("ability-E").bounding_box()==ebox
        box=strip.bounding_box();assert box and wbox and box["y"]+box["height"]<=wbox["y"]+1,(box,wbox)
        assert strip.evaluate("e=>getComputedStyle(e).pointerEvents")=="none"
        # The paused game clock and actual statuses do not advance on wall time.
        page.wait_for_timeout(200);assert snap()["time"]==cast["time"]
        expect(shield).to_contain_text("5.0s");expect(speed).to_contain_text("4.0s")
        mm=page.get_by_test_id("minimap").bounding_box();assert mm
        page.mouse.click(mm["x"]+.85*mm["width"],mm["y"]+.1*mm["height"])
        p=snap()["player"]["position"];c=snap()["camera"]
        assert abs(p["x"]-c["x"])>w/2 or abs(p["y"]-c["y"])>h/2,(p,c)
        expect(shield).to_be_visible();expect(speed).to_be_visible()
        after=advance(1);actualAfter={s["type"]:s for s in after["player"]["statuses"]}
        assert math.isclose(actualAfter["shield"]["remaining"],4,abs_tol=1e-7)
        expect(shield).to_contain_text("4.0s");expect(speed).to_contain_text("3.0s")
        advance(3.1);expect(speed).to_have_count(0);expect(shield).to_be_visible()
        advance(1);expect(strip).to_have_count(0)
        assert not errors,errors
        return {"viewport":[w,h],"baseline":False,"actualCastManaCost":145,"shield":actual["shield"]["magnitude"],"shieldSeconds":5,"speedSeconds":4,"offscreenVisible":True,"pauseUnchanged":True,"expiryCleared":True,"skillButtonBoundsUnchanged":True,"pageErrors":errors}
    finally:page.close()

def main():
    p=argparse.ArgumentParser();p.add_argument("--url",required=True);p.add_argument("--chromium",required=True);p.add_argument("--baseline",action="store_true");a=p.parse_args()
    with sync_playwright() as pl:
        b=pl.chromium.launch(executable_path=a.chromium,headless=True,args=["--no-sandbox","--disable-dev-shm-usage"])
        try:
            sizes=[(1368,912)] if a.baseline else [(1368,912),(1024,768),(390,844)]
            print(json.dumps({"chromium":b.version,"results":[scenario(b,a.url,w,h,a.baseline) for w,h in sizes]},ensure_ascii=False,indent=2))
        finally:b.close()
if __name__=="__main__":main()
