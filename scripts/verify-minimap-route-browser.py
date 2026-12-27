"""Actual rendered minimap route: color/shape pixels and order lifecycle."""
import argparse,json
from pathlib import Path
from playwright.sync_api import sync_playwright,expect

def main():
    p=argparse.ArgumentParser();p.add_argument("--url",required=True);p.add_argument("--chromium",required=True);p.add_argument("--artifacts",type=Path);a=p.parse_args()
    if a.artifacts:a.artifacts.mkdir(parents=True,exist_ok=True)
    report=[]
    with sync_playwright() as pl:
        b=pl.chromium.launch(executable_path=a.chromium,headless=True,args=["--no-sandbox","--disable-dev-shm-usage"])
        for width,height,dpr in [(1368,912,1),(1024,768,1),(1024,768,2)]:
            page=b.new_page(viewport={"width":width,"height":height},device_scale_factor=dpr);errors=[];page.on("pageerror",lambda e:errors.append(str(e)))
            page.goto(a.url,wait_until="networkidle");page.get_by_test_id("hero-ranger").click();page.get_by_test_id("start-game").click()
            page.wait_for_function("window.__TRILANE_TEST__.snapshot()?.pointerLocked");page.keyboard.press("p");expect(page.get_by_test_id("pause-toggle")).to_contain_text("继续")
            page.keyboard.press("Escape");page.wait_for_function("document.pointerLockElement===null")
            mm=page.get_by_test_id("minimap");box=mm.bounding_box();assert box
            # A clear offscreen destination far from current player, map edge,
            # lane structures and starting camera. Measure real canvas pixels.
            fx,fy=.8,.65
            point={"x":box["x"]+box["width"]*fx,"y":box["y"]+box["height"]*fy}
            def snap():return page.evaluate("window.__TRILANE_TEST__.snapshot()")
            def pixels():
                return mm.evaluate("""(canvas,[fx,fy])=>{
                  const r=canvas.getBoundingClientRect(),sx=canvas.width/r.width,sy=canvas.height/r.height;
                  const x=Math.round(canvas.width*fx),y=Math.round(canvas.height*fy),w=Math.ceil(8*sx),h=Math.ceil(8*sy);
                  const {data}=canvas.getContext('2d').getImageData(x-w,y-h,2*w+1,2*h+1);
                  let cyan=0,orange=0;
                  for(let i=0;i<data.length;i+=4){const a=data[i],b=data[i+1],c=data[i+2];if(a<145&&b>175&&c>175)cyan++;if(a>210&&b>125&&b<215&&c<145)orange++;}
                  return {cyan,orange};
                }""",[fx,fy])
            page.get_by_test_id("battle-canvas").focus();page.keyboard.press("s");page.wait_for_timeout(180);base=pixels()
            page.mouse.click(point["x"],point["y"],button="right");page.wait_for_timeout(200)
            assert snap()["order"]["type"]=="move";move=pixels()
            assert move["cyan"]>=base["cyan"]+8,(base,move,"movement endpoint not rendered")
            if a.artifacts:page.screenshot(path=str(a.artifacts/f"minimap-move-{width}-dpr{dpr}.png"))
            page.keyboard.press("a");page.mouse.click(point["x"],point["y"]);page.wait_for_timeout(200)
            assert snap()["order"]["type"]=="attackMove";attack=pixels()
            assert attack["orange"]>=base["orange"]+8 and attack["cyan"]<=base["cyan"]+2,(base,move,attack)
            if a.artifacts:page.screenshot(path=str(a.artifacts/f"minimap-attack-{width}-dpr{dpr}.png"))
            page.keyboard.press("h");page.wait_for_timeout(180);hold=pixels()
            assert snap()["order"]["type"]=="hold" and hold==base,(base,hold)
            page.mouse.click(point["x"],point["y"],button="right");page.wait_for_timeout(180);assert pixels()["cyan"]>=base["cyan"]+8
            page.keyboard.press("s");page.wait_for_timeout(180);stop=pixels()
            assert snap()["order"]["type"]=="idle" and stop==base,(base,stop)
            assert not errors,errors
            report.append({"viewport":[width,height],"dpr":dpr,"initial":base,"move":move,"attackMove":attack,"holdCleared":hold==base,"stopCleared":stop==base,"errors":errors});page.close()
        print(json.dumps({"chromium":b.version,"results":report},indent=2));b.close()
if __name__=="__main__":main()
