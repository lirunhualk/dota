"""Real direct attack on distant tower, camera navigation and minimap marker."""
import argparse,json,math
from playwright.sync_api import sync_playwright,expect

def scenario(browser,url,w,h,dpr,baseline):
    page=browser.new_page(viewport={"width":w,"height":h},device_scale_factor=dpr)
    errors=[];page.on("pageerror",lambda e:errors.append(str(e)))
    try:
        page.goto(url,wait_until="networkidle");page.get_by_test_id("hero-ranger").click();page.get_by_test_id("start-game").click()
        page.wait_for_function("window.__TRILANE_TEST__.snapshot()?.pointerLocked")
        page.keyboard.press("p");expect(page.get_by_test_id("pause-toggle")).to_contain_text("继续")
        page.keyboard.press("Escape");page.wait_for_function("document.pointerLockElement===null")
        page.mouse.move(2,2);page.mouse.move(w/2,h/2)
        page.get_by_test_id("battle-canvas").focus()
        mm=page.get_by_test_id("minimap");box=mm.bounding_box();assert box
        target=(2080,815);fx,fy=target[0]/3200,target[1]/2200
        def snap():return page.evaluate("window.__TRILANE_TEST__.snapshot()")
        def map_click(fx,fy,button="left"):
            page.mouse.click(box["x"]+box["width"]*fx,box["y"]+box["height"]*fy,button=button);page.wait_for_timeout(170)
        def pixels():
            return mm.evaluate("""(canvas,[fx,fy])=>{
              const r=canvas.getBoundingClientRect(),sx=canvas.width/r.width,sy=canvas.height/r.height;
              const x=Math.round(canvas.width*fx),y=Math.round(canvas.height*fy),w=Math.ceil(10*sx),h=Math.ceil(10*sy);
              const {data}=canvas.getContext('2d').getImageData(x-w,y-h,2*w+1,2*h+1);
              let red=0;for(let i=0;i<data.length;i+=4){if(data[i]>210&&data[i+1]<135&&data[i+2]>115&&data[i+2]<190)red++;}
              return red;
            }""",[fx,fy])
        map_click(fx,fy)
        view=snap();x=target[0]-view["camera"]["x"]+w/2;y=target[1]-view["camera"]["y"]+h/2
        assert page.evaluate("([x,y])=>document.elementFromPoint(x,y)?.dataset.testid==='battle-canvas'",[x,y]),(x,y)
        page.mouse.click(x,y,button="right")
        page.wait_for_function("window.__TRILANE_TEST__.snapshot().order.type==='attack'")
        chase=snap();assert chase["order"]["targetId"].startswith("tower-"),chase["order"]
        assert math.dist(tuple(chase["player"]["position"].values()),target)>700
        # Pan away using the real map; retain target ID and player position.
        map_click(.23,.76);far=snap()
        assert far["order"]==chase["order"] and far["player"]["position"]==chase["player"]["position"]
        assert abs(target[0]-far["camera"]["x"])>w/2
        marker=pixels();tick=far["tick"]
        page.keyboard.press("f");page.wait_for_timeout(180);focus=snap()
        assert focus["order"]==chase["order"] and focus["tick"]==tick and focus["player"]["position"]==far["player"]["position"]
        if baseline:
            assert focus["camera"]==far["camera"],focus["camera"]
        else:
            assert math.dist(tuple(focus["camera"].values()),target)<3,focus["camera"]
        # Return to hero, then stop; compare the same offscreen pixels in the
        # same viewport, with equal paused tick and no camera rectangle change.
        map_click(.23,.76);assert snap()["order"]==chase["order"]
        page.keyboard.press("s");page.wait_for_timeout(180);stopped=snap();base=pixels()
        assert stopped["order"]["type"]=="idle" and stopped["tick"]==tick
        if baseline:assert marker==base,(marker,base)
        else:assert marker>=base+8,(marker,base)
        page.keyboard.press("f");page.wait_for_timeout(120);assert snap()["camera"]==stopped["camera"]
        page.keyboard.press("Space");page.wait_for_timeout(150)
        hero=snap();assert abs(hero["camera"]["x"]-hero["player"]["position"]["x"])<w/2
        assert hero["order"]["type"]=="idle" and hero["tick"]==tick
        assert not errors,errors
        return {"viewport":[w,h],"dpr":dpr,"baseline":baseline,"attackTarget":chase["order"]["targetId"],"markerPixels":marker,"afterStopPixels":base,
                "focusJump":not baseline,"focusPreservesOrderTickAndPosition":True,"noTargetNoJump":True,"pageErrors":errors}
    finally:page.close()

def main():
    p=argparse.ArgumentParser();p.add_argument("--url",required=True);p.add_argument("--chromium",required=True);p.add_argument("--baseline",action="store_true");a=p.parse_args()
    with sync_playwright() as pl:
        b=pl.chromium.launch(executable_path=a.chromium,headless=True,args=["--no-sandbox","--disable-dev-shm-usage"])
        try:
            for w,h,dpr in [(1368,912,1),(1024,768,2),(390,844,1)]:
                print(json.dumps(scenario(b,a.url,w,h,dpr,a.baseline),ensure_ascii=False),flush=True)
        finally:b.close()
if __name__=="__main__":main()
