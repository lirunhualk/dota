"""Actual minimap hero mark visibility on fixed lane travel, no state injection."""
import argparse,json,math
from playwright.sync_api import sync_playwright,expect

SIZES=[(1368,912),(1024,768),(390,844)]
TICKS=[30,60,90,120,150,180,240,300,360,420,480,540,600]

def scenario(browser,url,w,h,smooth,baseline):
    page=browser.new_page(viewport={"width":w,"height":h},device_scale_factor=2 if smooth else 1)
    errors=[];page.on("pageerror",lambda e:errors.append(str(e)))
    page.goto(url,wait_until="networkidle",timeout=20000)
    if smooth:page.get_by_test_id("display-quality-menu").click()
    page.get_by_test_id("hero-ranger").click();page.get_by_test_id("start-game").click()
    page.wait_for_function("window.__TRILANE_TEST__.snapshot()?.pointerLocked")
    page.keyboard.press("p");expect(page.get_by_test_id("pause-toggle")).to_contain_text("继续")
    page.keyboard.press("Escape");page.wait_for_function("document.pointerLockElement===null && !window.__TRILANE_TEST__.snapshot().pointerLocked")
    canvas=page.get_by_test_id("battle-canvas");mm=page.get_by_test_id("minimap");canvas.focus()
    def snap():return page.evaluate("window.__TRILANE_TEST__.snapshot(true)")
    def step(target):
        old=snap()["tick"];assert old<=target
        if old<target:page.evaluate("n=>window.__TRILANE_TEST__.advanceSeconds(n/30,true)",target-old)
        page.wait_for_timeout(170);assert snap()["tick"]==target,(snap()["tick"],target)
    def sample():
        s=snap();assert s["timeScale"]==.5
        point=s["player"]["position"]
        rec=mm.evaluate("""async (e,{p,others})=>{
          const r=e.getBoundingClientRect(),d=e.getContext('2d'),sx=e.width/r.width,sy=e.height/r.height;
          const x=p.x/3200*r.width,y=p.y/2200*r.height;
          const {data}=d.getImageData(0,0,e.width,e.height);
          let n=0,gold=0,green=0,red=0,inner=0,innerGold=0,ringGold=0;
          for(let j=Math.max(0,Math.floor((y-4)*sy));j<Math.min(e.height,Math.ceil((y+4)*sy));j++)
          for(let i=Math.max(0,Math.floor((x-4)*sx));i<Math.min(e.width,Math.ceil((x+4)*sx));i++){
            const dist=Math.hypot((i+.5)/sx-x,(j+.5)/sy-y);if(dist>3.2)continue;
            const k=(j*e.width+i)*4,a=data[k],b=data[k+1],c=data[k+2];
            const own=Math.abs(a-242)<=10&&Math.abs(b-214)<=10&&Math.abs(c-125)<=10;
            n++;if(own)gold++;if(a<130&&b>170&&c>110)green++;if(a>220&&b<150&&c<120)red++;
            if(dist<=1){inner++;if(own)innerGold++;}
          }
          for(let j=Math.max(0,Math.floor((y-6.3)*sy));j<Math.min(e.height,Math.ceil((y+6.3)*sy));j++)
          for(let i=Math.max(0,Math.floor((x-6.3)*sx));i<Math.min(e.width,Math.ceil((x+6.3)*sx));i++){
            const dist=Math.hypot((i+.5)/sx-x,(j+.5)/sy-y);if(dist<4.8||dist>6.3)continue;
            const k=(j*e.width+i)*4;if(Math.abs(data[k]-242)<=10&&Math.abs(data[k+1]-214)<=10&&Math.abs(data[k+2]-125)<=10)ringGold++;
          }
          const centers=others.map(a=>{const i=Math.min(e.width-1,Math.max(0,Math.floor(a.position.x/3200*e.width))),j=Math.min(e.height-1,Math.max(0,Math.floor(a.position.y/2200*e.height))),k=(j*e.width+i)*4;return [a.id,Array.from(data.slice(k,k+3))]});
          const hash=Array.from(new Uint8Array(await crypto.subtle.digest("SHA-256",data))).map(x=>x.toString(16).padStart(2,"0")).join("");
          const masked=new Uint8Array(data);
          for(let j=Math.max(0,Math.floor((y-7.2)*sy));j<Math.min(e.height,Math.ceil((y+7.2)*sy));j++)
          for(let i=Math.max(0,Math.floor((x-7.2)*sx));i<Math.min(e.width,Math.ceil((x+7.2)*sx));i++){if(Math.hypot((i+.5)/sx-x,(j+.5)/sy-y)<=7.2)masked.fill(0,(j*e.width+i)*4,(j*e.width+i)*4+4);}
          const maskedHash=Array.from(new Uint8Array(await crypto.subtle.digest("SHA-256",masked))).map(x=>x.toString(16).padStart(2,"0")).join("");
          const tx=Math.min(e.width-1,Math.max(0,Math.floor(x*sx))),ty=Math.min(e.height-1,Math.max(0,Math.floor(y*sy))),k=(ty*e.width+tx)*4;
          return {map:[r.width,r.height],backing:[e.width,e.height],point:[x,y],n,gold,green,red,inner,innerGold,ringGold,centers,hash,maskedHash,center:Array.from(data.slice(k,k+3))};
        }""",{"p":point,"others":[a for a in s["aiTactics"] if a["alive"]]})
        near=[{"id":a["id"],"team":a["team"],"distance":math.hypot((a["position"]["x"]-point["x"])/3200*rec["map"][0],(a["position"]["y"]-point["y"])/2200*rec["map"][1]),"worldDistance":math.hypot(a["position"]["x"]-point["x"],a["position"]["y"]-point["y"])} for a in s["aiTactics"] if a["alive"]]
        near.sort(key=lambda a:a["distance"])
        # Original camera rectangle may overlap even in the absence of another hero.
        rx=(s["camera"]["x"]-w/2)/3200*rec["map"][0];ry=(s["camera"]["y"]-h/2)/2200*rec["map"][1]
        rw=w/3200*rec["map"][0];rh=h/2200*rec["map"][1]
        x,y=rec["point"]
        rectEdge=min(abs(x-rx),abs(x-rx-rw),abs(y-ry),abs(y-ry-rh))
        rec.update({"tick":s["tick"],"alive":s["player"]["alive"],"player":point,"order":s["order"],"near":near[:3],"rectEdge":rectEdge})
        return rec
    assert snap()["seed"]==20260728
    step(30);start=sample()
    b=mm.bounding_box();assert b
    # One real click to camera at mid-map and real Space recenter. Native order/player/time do not change.
    x=b["x"]+b["width"]*.5;y=b["y"]+b["height"]*.5
    assert mm.evaluate("(e,p)=>document.elementFromPoint(...p)===e",[x,y])
    before=snap();page.mouse.click(x,y);page.wait_for_timeout(170);pan=snap()
    assert all(pan[k]==before[k] for k in ("tick","player","order","timeScale"))
    assert math.hypot(pan["camera"]["x"]-1600,pan["camera"]["y"]-1100)<45,pan["camera"]
    canvas.focus();page.keyboard.press("Space");page.wait_for_timeout(170);recenter=snap()
    expected={"x":max(w/2,min(3200-w/2,recenter["player"]["position"]["x"])),"y":max(h/2,min(2200-h/2,recenter["player"]["position"]["y"]))}
    assert math.hypot(recenter["camera"]["x"]-expected["x"],recenter["camera"]["y"]-expected["y"])<3
    assert all(recenter[k]==before[k] for k in ("tick","player","order","timeScale"))
    # Actual movement toward middle lane, one fixed target not chosen to maximize overlap.
    page.mouse.click(x,y,button="right");page.wait_for_timeout(170)
    assert snap()["order"]["type"]=="move" and math.hypot(snap()["order"]["destination"]["x"]-1600,snap()["order"]["destination"]["y"]-1100)<45
    rows=[start,sample()]
    for t in TICKS[1:]:
        step(t)
        rows.append(sample())
        if not snap()["player"]["alive"]:break
    assert len(rows)>=9 and rows[-1]["alive"] is False,rows[-1]
    assert all(r["ringGold"]==0 for r in rows if not r["alive"]),rows[-1]
    if w==390:
        # Two observed impairments frozen from exact R113 parent: true nearby
        # ally occlusion at tick30, viewport border at tick60. Both must retain
        # original center/inner data but gain a distinct surrounding cue.
        affected=rows[:3]
        assert [r["tick"] for r in affected]==[30,30,60]
        assert all(r["near"][0]["team"]=="verdant" for r in affected)
        assert affected[0]["near"][0]["distance"]<3.0 and affected[0]["rectEdge"]>5
        assert affected[2]["rectEdge"]<.3
        old=[(37,61,3,7,[230,213,127]),(37,61,3,7,[230,213,127]),(31,60,0,6,[242,225,171])] if smooth else [(19,31,1,3,[143,211,144]),(19,31,1,3,[143,211,144]),(15,32,0,4,[241,221,155])]
        assert [(r["gold"],r["n"],r["innerGold"],r["inner"],r["center"]) for r in affected]==old,affected
        if baseline:assert all(r["ringGold"]==0 for r in affected),affected
        else:assert all(r["ringGold"]>=(14 if smooth else 8) for r in affected),affected
    else:assert all(r["ringGold"]==0 for r in rows),rows
    assert not errors,errors
    result={"viewport":[w,h],"smooth":smooth,"baseline":baseline,"rows":rows,"cameraClick":pan["camera"],"spaceRecenter":recenter["camera"],"errors":errors}
    page.close();return result

def main():
    p=argparse.ArgumentParser();p.add_argument("--url",required=True);p.add_argument("--chromium",required=True);p.add_argument("--baseline",action="store_true");p.add_argument("--smooth",action="store_true");a=p.parse_args()
    with sync_playwright() as pl:
        b=pl.chromium.launch(executable_path=a.chromium,headless=True,args=["--no-sandbox","--disable-dev-shm-usage"],timeout=20000)
        for w,h in SIZES:print(json.dumps(scenario(b,a.url,w,h,a.smooth,a.baseline),ensure_ascii=False),flush=True)
        b.close()
if __name__=="__main__":main()
