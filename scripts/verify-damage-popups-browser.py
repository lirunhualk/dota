"""Read actual settled player/tower damage and rendered number pixels."""
import argparse,json,math
from pathlib import Path
from playwright.sync_api import sync_playwright,expect

def main():
    p=argparse.ArgumentParser();p.add_argument("--url",required=True);p.add_argument("--chromium",required=True);p.add_argument("--artifacts",type=Path);a=p.parse_args()
    if a.artifacts:a.artifacts.mkdir(parents=True,exist_ok=True)
    report=[]
    with sync_playwright() as pl:
        b=pl.chromium.launch(executable_path=a.chromium,headless=True,args=["--no-sandbox","--disable-dev-shm-usage"])
        for width,height in [(1368,912),(1024,768)]:
            page=b.new_page(viewport={"width":width,"height":height});errors=[];page.on("pageerror",lambda e:errors.append(str(e)))
            page.goto(a.url,wait_until="networkidle");page.get_by_test_id("hero-ranger").click();page.get_by_test_id("start-game").click()
            page.wait_for_function("window.__TRILANE_TEST__.snapshot()?.pointerLocked")
            page.keyboard.press("p");expect(page.get_by_test_id("pause-toggle")).to_contain_text("继续")
            page.keyboard.press("Escape");page.wait_for_function("document.pointerLockElement===null")
            def snap():return page.evaluate("window.__TRILANE_TEST__.snapshot()")
            mm=page.get_by_test_id("minimap").bounding_box();assert mm
            page.mouse.click(mm["x"]+mm["width"]*2080/3200,mm["y"]+mm["height"]*815/2200);page.wait_for_timeout(140)
            cam=snap()["camera"];x=2080-cam["x"]+width/2;y=815-cam["y"]+height/2
            page.mouse.move(x,y);expect(page.get_by_test_id("target-inspection")).to_contain_text("中路外塔")
            page.mouse.click(x,y,button="right");page.wait_for_function("window.__TRILANE_TEST__.snapshot().order.type==='attack'")
            tower_id=snap()["order"]["targetId"]
            seen={}
            for _ in range(105):
                page.evaluate("window.__TRILANE_TEST__.advanceSeconds(.12)")
                page.wait_for_timeout(35);s=snap()
                for dp in s["damagePopups"]:
                    direction=dp["direction"]
                    if direction in seen or dp["amount"]<=0:continue
                    if direction=="outgoing" and dp["targetId"]!=tower_id:continue
                    label=dp["label"];assert label==("−" if direction=="incoming" else "")+str(math.floor(dp["amount"]+.5)),dp
                    # The canvas label geometry is anchored to the hit position
                    # rather than a new target coordinate. Count real painted
                    # pixels of the direction-specific fill color nearby.
                    # Center on the moving hero before sampling, just as a
                    # player would with Space. Hidden canvas pixels beneath
                    # minimap / HUD are not visible feedback.
                    if direction=="incoming":page.keyboard.press("Space")
                    else:page.mouse.click(mm["x"]+mm["width"]*2080/3200,mm["y"]+mm["height"]*815/2200)
                    page.wait_for_timeout(90);s=snap()
                    lane_x=[0,-24,24,-42,42,0][dp["lane"]]
                    progress=max(0,min(1,(s["time"]-dp["start"])/.65))
                    px=dp["position"]["x"]-s["camera"]["x"]+width/2+lane_x
                    py=dp["position"]["y"]-s["camera"]["y"]+height/2-dp["targetRadius"]-38-progress*24-(16 if dp["lane"]==5 else 0)
                    if px<65 or px>width-65 or py<75 or py>height-30:continue
                    if not page.get_by_test_id("battle-canvas").evaluate("(canvas,[x,y])=>document.elementFromPoint(x,y)===canvas",[px,py]):continue
                    rgb=[255,138,138] if direction=="incoming" else [255,230,160]
                    count=page.get_by_test_id("battle-canvas").evaluate("""(c,[x,y,rgb])=>{
                      const box=c.getBoundingClientRect(),sx=c.width/box.width,sy=c.height/box.height;
                      const left=Math.max(0,Math.floor((x-60)*sx)),top=Math.max(0,Math.floor((y-55)*sy));
                      const w=Math.min(c.width-left,Math.ceil(120*sx)),h=Math.min(c.height-top,Math.ceil(65*sy));
                      const d=c.getContext('2d').getImageData(left,top,w,h).data;let n=0;
                      for(let i=0;i<d.length;i+=4)if(Math.abs(d[i]-rgb[0])<=3&&Math.abs(d[i+1]-rgb[1])<=3&&Math.abs(d[i+2]-rgb[2])<=3)n++;
                      return n;
                    }""",[px,py,rgb])
                    if count>=5:
                        seen[direction]={"amount":dp["amount"],"label":label,"targetId":dp["targetId"],"coloredPixels":count}
                        if a.artifacts:page.screenshot(path=str(a.artifacts/f"damage-{direction}-{width}.png"))
                if len(seen)==2:break
                if not s["player"]["alive"]:break
            assert set(seen)=={"incoming","outgoing"},(seen,snap())
            assert not errors,errors
            report.append({"viewport":[width,height],"actual":seen,"pageErrors":errors});page.close()
        print(json.dumps({"chromium":b.version,"result":report},ensure_ascii=False,indent=2));b.close()
if __name__=="__main__":main()
