"""Native player death clears pending Q/A gestures, not AI deaths or input lock."""
import argparse
import json
from playwright.sync_api import sync_playwright,expect

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--url",required=True)
    p.add_argument("--chromium",required=True)
    p.add_argument("--swap-modes",action="store_true",help="Swap Q/A across the two viewport fixtures")
    a=p.parse_args()
    report=[]
    with sync_playwright() as pl:
        cases=[((1368,912),"a" if a.swap_modes else "q"),((1024,768),"q" if a.swap_modes else "a")]
        for (width,height),mode in cases:
            b=pl.chromium.launch(executable_path=a.chromium,headless=True,args=["--no-sandbox","--disable-dev-shm-usage"])
            try:
                page=b.new_page(viewport={"width":width,"height":height})
                errors=[]
                page.on("pageerror",lambda e:errors.append(str(e)))
                page.goto(a.url,wait_until="networkidle")
                page.get_by_test_id("hero-ranger").click()
                page.get_by_test_id("start-game").click()
                page.wait_for_function("window.__TRILANE_TEST__.snapshot()?.pointerLocked")
                page.keyboard.press("p")
                expect(page.get_by_test_id("pause-toggle")).to_contain_text("继续")
                page.keyboard.press("Escape")
                page.wait_for_function("document.pointerLockElement===null && !window.__TRILANE_TEST__.snapshot().pointerLocked")
                def snap():return page.evaluate("window.__TRILANE_TEST__.snapshot()")
                def advance(seconds):return page.evaluate("s=>{window.__TRILANE_TEST__.advanceSeconds(s);return window.__TRILANE_TEST__.snapshot()}",seconds)
                def aim():return snap()["abilityAim" if mode=="q" else "attackAim"]
                # Native lock release precedes the asynchronous game cache
                # clear; real movement after both agree establishes a fresh
                # cursor, not a synthetic position or a stale center event.
                page.mouse.move(width*.42,height*.44)
                page.mouse.move(width/2,height/2)
                page.wait_for_function("window.__TRILANE_TEST__.snapshot().cursor!==null")
                page.get_by_test_id("battle-canvas").focus()
                page.keyboard.press(mode)
                expect(page.get_by_test_id("targeting-status")).to_be_visible()
                page.wait_for_function("window.__TRILANE_TEST__.snapshot().abilityAim!==null || window.__TRILANE_TEST__.snapshot().attackAim!==null")
                # Observe an actual AI hero death while the human is safe at base.
                ai_death=False
                for _ in range(60):
                    s=advance(1)
                    if any(row["deaths"]>0 and not row["isPlayer"] for team in s["scoreboard"] for row in team["rows"]):
                        ai_death=True
                        break
                    assert s["player"]["alive"]
                assert ai_death,"no native AI death observed"
                expect(page.get_by_test_id("targeting-status")).to_be_visible()
                assert aim() is not None and snap()["player"]["alive"],"AI death incorrectly cancelled player aim"
                page.keyboard.press("Escape")
                expect(page.get_by_test_id("targeting-status")).to_have_count(0)
                mm=page.get_by_test_id("minimap").bounding_box()
                assert mm
                # Move the real hero toward an enemy tower; input is not injected.
                page.mouse.click(mm["x"]+mm["width"]*2080/3200,mm["y"]+mm["height"]*815/2200,button="right")
                page.wait_for_function("window.__TRILANE_TEST__.snapshot().order.type==='move'")
                page.mouse.move(width/2,height/2)
                if mode=="q":
                    page.get_by_test_id("pointer-lock-toggle").click()
                    page.wait_for_function("window.__TRILANE_TEST__.snapshot()?.pointerLocked")
                else:
                    page.get_by_test_id("battle-canvas").focus()
                page.keyboard.press(mode)
                expect(page.get_by_test_id("targeting-status")).to_be_visible()
                locked=snap()["pointerLocked"]
                for _ in range(90):
                    if not advance(1)["player"]["alive"]:break
                s=snap()
                assert not s["player"]["alive"],s["player"]
                source=s["playerDeathSource"]
                assert source
                expect(page.get_by_test_id("respawn-status")).to_be_visible()
                expect(page.get_by_test_id("targeting-status")).to_have_count(0)
                assert s["abilityAim"] is None and s["attackAim"] is None
                assert s["pointerLocked"]==locked,"death unexpectedly changed pointer lock"
                for _ in range(25):
                    if advance(1)["player"]["alive"]:break
                assert snap()["player"]["alive"]
                expect(page.get_by_test_id("respawn-status")).to_have_count(0)
                expect(page.get_by_test_id("targeting-status")).to_have_count(0)
                before=snap()
                assert before["attackAim"] is None and before["abilityAim"] is None and before["order"]["type"]=="idle"
                assert before["pointerLocked"]==locked
                if locked:
                    # Keep native lock until after verifying the first actual click.
                    page.mouse.down();page.mouse.up()
                else:
                    page.mouse.click(width/2,height/2)
                page.wait_for_timeout(120)
                after=snap()
                assert after["order"]==before["order"] and after["player"]["mana"]==before["player"]["mana"],"stale aim altered the first click"
                if locked:
                    page.keyboard.press("Escape")
                    page.wait_for_function("document.pointerLockElement===null && !window.__TRILANE_TEST__.snapshot().pointerLocked")
                # A new deliberate gesture after revival remains valid.
                # Native lock release precedes the asynchronous game cache
                # clear; real movement after both agree establishes a fresh
                # cursor, not a synthetic position or a stale center event.
                page.mouse.move(width*.42,height*.44)
                page.mouse.move(width/2,height/2)
                page.wait_for_function("window.__TRILANE_TEST__.snapshot().cursor!==null")
                page.get_by_test_id("battle-canvas").focus()
                page.keyboard.press("Space")
                page.wait_for_timeout(130)
                page.keyboard.press(mode)
                expect(page.get_by_test_id("targeting-status")).to_be_visible()
                page.mouse.click(width*.56,height*.48)
                expect(page.get_by_test_id("targeting-status")).to_have_count(0)
                new=snap()
                if mode=="q":
                    assert new["player"]["mana"]<after["player"]["mana"],"fresh Q did not spend mana"
                else:
                    assert new["order"]["type"] in ("attack","attackMove"),"fresh A did not issue order"
                assert not errors,errors
                report.append({"viewport":[width,height],"aim":mode,"nativeDeathSource":source,
                    "aiDeathPreservedAim":True,"playerDeathClearedAim":True,"nativeRespawn":True,
                    "firstClickSafe":True,"freshAimSucceeded":True,"pointerLockPreserved":True,"pageErrors":errors})
                page.close()
                print("PASS",width,height,mode,flush=True)
            finally:b.close()
        print(json.dumps({"chromium":b.version,"results":report},ensure_ascii=False,indent=2))
if __name__=="__main__":main()
