"""Native A aim geometry, painted range circle, and unchanged attack commands."""
import argparse
import json
from playwright.sync_api import sync_playwright,expect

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
            def settle():page.wait_for_timeout(150)
            def guide():
                settle()
                s=snap();g=s["attackAim"]
                assert g,s
                expect(page.get_by_test_id("attack-aim-readiness")).to_have_attribute("data-status",g["status"])
                return g
            def ring_pixels(g,rgb):
                cam=snap()["camera"]
                x=g["center"]["x"]-cam["x"]+width/2
                y=g["center"]["y"]-cam["y"]+height/2
                return page.get_by_test_id("battle-canvas").evaluate("""(canvas,[cx,cy,r,rgb])=>{
                  const box=canvas.getBoundingClientRect(),sx=canvas.width/box.width,sy=canvas.height/box.height;
                  const d=canvas.getContext('2d').getImageData(0,0,canvas.width,canvas.height).data;
                  let marked=0;
                  for(let i=0;i<180;i++){
                    const angle=i*Math.PI*2/180,x=cx+Math.cos(angle)*r,y=cy+Math.sin(angle)*r;
                    if(x<3||y<3||x>box.width-3||y>box.height-3||document.elementFromPoint(box.left+x,box.top+y)!==canvas)continue;
                    let match=false;
                    for(let u=-2;u<=2;u++)for(let v=-2;v<=2;v++){
                      const px=Math.round((x+u)*sx),py=Math.round((y+v)*sy),index=(py*canvas.width+px)*4;
                      if(rgb.every((c,j)=>Math.abs(d[index+j]-c)<=7))match=true;
                    }
                    if(match)marked++;
                  }
                  return marked;
                }""",[x,y,g["centerRange"],rgb])
            def tower_point():
                cam=snap()["camera"]
                return 2080-cam["x"]+width/2,815-cam["y"]+height/2
            page.mouse.move(width/2,height/2)
            page.get_by_test_id("battle-canvas").focus()
            page.keyboard.press("a")
            g=guide()
            assert g["status"]=="ground" and g["centerRange"]==g["bodyRange"] and g["target"] is None
            expect(page.get_by_test_id("attack-aim-readiness")).to_contain_text("普攻射程")
            pixels=ring_pixels(g,[121,231,240])
            assert pixels>=8,pixels
            old_order=snap()["order"]
            page.mouse.click(width/2,height/2,button="right")
            expect(page.get_by_test_id("targeting-status")).to_have_count(0)
            assert snap()["attackAim"] is None and snap()["order"]==old_order
            mm=page.get_by_test_id("minimap").bounding_box()
            assert mm
            page.mouse.click(mm["x"]+mm["width"]*2080/3200,mm["y"]+mm["height"]*815/2200)
            settle()
            page.mouse.move(*tower_point())
            expect(page.get_by_test_id("target-inspection")).to_contain_text("中路外塔")
            expect(page.get_by_test_id("target-readiness")).to_contain_text("需接近")
            page.get_by_test_id("battle-canvas").focus()
            page.keyboard.press("a")
            g=guide()
            assert g["status"]=="approach" and not g["preview"]["inRange"] and not g["preview"]["canAttackNow"],g
            assert g["centerRange"]==g["bodyRange"]+g["target"]["radius"]
            expect(page.get_by_test_id("attack-aim-readiness")).to_contain_text("点击后接近")
            tower_id=g["target"]["id"]
            assert snap()["inspection"]["id"]==tower_id
            page.mouse.click(*tower_point())
            page.wait_for_function("window.__TRILANE_TEST__.snapshot().order.type==='attack'")
            assert snap()["order"]["targetId"]==tower_id and snap()["attackAim"] is None
            # The far enemy click is accepted as pursuit, not rejected as a skill would be.
            page.mouse.move(width/2,height/2)
            for _ in range(100):
                page.evaluate("window.__TRILANE_TEST__.advanceSeconds(.3)")
                s=snap()
                i=s["inspection"]
                if i and i["id"]==tower_id and i["preview"]["inRange"]:break
                if not s["player"]["alive"]:break
            assert snap()["player"]["alive"],"player died before reaching tower"
            page.keyboard.press("Space")
            settle()
            page.mouse.move(*tower_point())
            expect(page.get_by_test_id("target-inspection")).to_contain_text("中路外塔")
            page.keyboard.press("a")
            g=guide()
            assert g["target"]["id"]==tower_id and g["preview"]["inRange"] and g["status"] in ("ready","cooldown"),g
            expected="ready" if g["preview"]["canAttackNow"] else "cooldown"
            assert g["status"]==expected
            expect(page.get_by_test_id("attack-aim-readiness")).to_contain_text("射程内")
            in_range_pixels=ring_pixels(g,[168,237,191] if expected=="ready" else [255,212,149])
            assert in_range_pixels>=8,in_range_pixels
            # A ground/minimap order remains unconstrained by the attack radius.
            page.mouse.click(mm["x"]+mm["width"]*.15,mm["y"]+mm["height"]*.20)
            page.wait_for_function("window.__TRILANE_TEST__.snapshot().order.type==='attackMove'")
            assert snap()["attackAim"] is None
            expect(page.get_by_test_id("targeting-status")).to_have_count(0)
            assert not errors,errors
            report.append({"viewport":[width,height],"groundRingSamples":pixels,"inRangeRingSamples":in_range_pixels,
                "outOfRangeAttackAccepted":True,"nativeInRangeStatus":expected,"minimapAttackMoveAccepted":True,"pageErrors":errors})
            page.close()
        print(json.dumps({"chromium":b.version,"results":report},ensure_ascii=False,indent=2));b.close()
if __name__=="__main__":main()
