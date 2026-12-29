"""Real keyboard camera follow with native movement, release and modal handling."""
import argparse
import json
import math
from playwright.sync_api import sync_playwright, expect

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--url",required=True)
    p.add_argument("--chromium",required=True)
    a=p.parse_args()
    report=[]
    with sync_playwright() as pl:
        b=pl.chromium.launch(executable_path=a.chromium,headless=True,args=["--no-sandbox","--disable-dev-shm-usage"])
        for width,height in [(1368,912),(1024,768)]:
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
            page.wait_for_function("document.pointerLockElement===null")
            def snap():return page.evaluate("window.__TRILANE_TEST__.snapshot()")
            def settle():page.wait_for_timeout(130)
            def clamp(pos):
                return {"x":max(width/2,min(3200-width/2,pos["x"])),
                        "y":max(height/2,min(2200-height/2,pos["y"]))}
            def close(a,b):
                return math.hypot(a["x"]-b["x"],a["y"]-b["y"])<3
            def assert_follow():
                settle()
                s=snap()
                assert close(s["camera"],clamp(s["player"]["position"])),{"camera":s["camera"],"hero":s["player"]["position"]}
            def advance(seconds):
                page.evaluate("s=>window.__TRILANE_TEST__.advanceSeconds(s)",seconds)
                settle()
            mm=page.get_by_test_id("minimap").bounding_box()
            assert mm
            # Move via the actual minimap and leave the physical pointer away from edges.
            page.mouse.click(mm["x"]+mm["width"]*.62,mm["y"]+mm["height"]*.50,button="right")
            page.wait_for_function("window.__TRILANE_TEST__.snapshot().order.type==='move'")
            page.mouse.move(width/2,height/2)
            page.get_by_test_id("battle-canvas").focus()
            page.keyboard.down("Space")
            assert_follow()
            start=snap()
            advance(3)
            moved=snap()
            assert math.hypot(moved["player"]["position"]["x"]-start["player"]["position"]["x"],moved["player"]["position"]["y"]-start["player"]["position"]["y"])>300
            assert_follow()
            # Follow overrides screen-edge panning, but never changes the hero order.
            order=snap()["order"]
            page.mouse.move(width-1,height/2)
            page.keyboard.down("ArrowRight")
            page.wait_for_timeout(300)
            assert_follow()
            assert snap()["order"]==order
            page.keyboard.up("ArrowRight")
            page.mouse.move(width/2,height/2)
            page.keyboard.up("Space")
            settle()
            before=snap()["camera"]
            advance(1)
            assert close(snap()["camera"],before),"camera still follows after release"
            page.keyboard.press("Space")
            assert_follow()
            # A deliberate minimap camera click cancels follow until a fresh key press.
            page.keyboard.down("Space")
            page.mouse.click(mm["x"]+mm["width"]*.82,mm["y"]+mm["height"]*.32)
            page.mouse.move(width/2,height/2)
            settle()
            switched=snap()["camera"]
            assert not close(switched,clamp(snap()["player"]["position"]))
            advance(.5)
            assert close(snap()["camera"],switched)
            page.keyboard.up("Space")
            page.get_by_test_id("battle-canvas").focus()
            page.keyboard.down("Space")
            assert_follow()
            page.keyboard.press("t")
            expect(page.get_by_role("dialog",name="对局战绩")).to_be_visible()
            before=snap()["camera"]
            advance(.5)
            assert close(snap()["camera"],before)
            page.keyboard.up("Space")
            page.keyboard.press("Escape")
            expect(page.get_by_role("dialog",name="对局战绩")).to_have_count(0)
            advance(.5)
            assert close(snap()["camera"],before),"camera followed after modal closed"
            # Re-lock the browser pointer and follow while issuing a real
            # native movement order; Escape must release both lock and hold.
            page.mouse.click(mm["x"]+mm["width"]*.85,mm["y"]+mm["height"]*.58,button="right")
            page.get_by_test_id("pointer-lock-toggle").click()
            page.wait_for_function("window.__TRILANE_TEST__.snapshot()?.pointerLocked")
            page.keyboard.down("Space")
            assert_follow()
            advance(.5)
            assert_follow()
            page.evaluate("document.pointerLockElement.dispatchEvent(new MouseEvent('mousemove',{bubbles:true,movementX:50000,movementY:0}))")
            page.wait_for_timeout(220)
            assert snap()["pointerLocked"] and snap()["cursor"]["x"]==width-1
            assert_follow()
            page.keyboard.press("Escape")
            page.wait_for_function("document.pointerLockElement===null")
            # Unlock restores the physical pointer (possibly at an edge).
            # Put it in a neutral area so normal edge-panning is not mistaken for follow.
            page.mouse.move(width/2,height/2)
            settle()
            before=snap()["camera"]
            advance(.5)
            assert close(snap()["camera"],before),{"before":before,"after":snap()["camera"],"hero":snap()["player"]["position"]}
            page.keyboard.up("Space")
            assert not errors,errors
            report.append({"viewport":[width,height],"nativeMovementFollow":True,"edgeAndArrowOverride":True,"releaseAndTap":True,"minimapOverride":True,"modalClearsHold":True,"lockedFollowAndEscape":True,"pageErrors":errors})
            page.close()
        print(json.dumps({"chromium":b.version,"results":report},ensure_ascii=False,indent=2));b.close()
if __name__=="__main__":main()
