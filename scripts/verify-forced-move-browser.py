"""Real fixed natural enemy-halo click: explicit M must only move, never attack."""
import argparse,json,math
from playwright.sync_api import sync_playwright,expect

def scenario(browser,url,w,h,locked,baseline):
    page=browser.new_page(viewport={"width":1368,"height":912});errors=[]
    page.on("pageerror",lambda e:errors.append(str(e)))
    try:
        page.goto(url,wait_until="networkidle");page.get_by_test_id("hero-ranger").click();page.get_by_test_id("start-game").click()
        page.wait_for_function("window.__TRILANE_TEST__.snapshot()?.pointerLocked")
        page.keyboard.press("p");expect(page.get_by_test_id("pause-toggle")).to_contain_text("继续")
        page.keyboard.press("Escape");page.wait_for_function("document.pointerLockElement===null && !window.__TRILANE_TEST__.snapshot().pointerLocked")
        canvas=page.get_by_test_id("battle-canvas");mm=page.get_by_test_id("minimap");banner=page.get_by_test_id("targeting-status")
        def snap():return page.evaluate("window.__TRILANE_TEST__.snapshot(true)")
        def advance(tick):
            old=snap()["tick"];assert old<=tick
            ev=page.evaluate("n=>n?window.__TRILANE_TEST__.advanceSeconds(n/30,true):[]",tick-old)
            assert snap()["tick"]==tick
            return ev
        def mapxy(x,y,integer=False):
            box=mm.bounding_box();assert box
            px=x/3200*box["width"];py=y/2200*box["height"]
            if integer:px=math.floor(px+.5);py=math.floor(py+.5)
            return box["x"]+px,box["y"]+py
        def mapclick(x,y,button="left",integer=False):
            page.mouse.click(*mapxy(x,y,integer),button=button);page.wait_for_timeout(140)
        def pos(x,y):
            cam=snap()["camera"];r=canvas.bounding_box()
            xy=(r["x"]+r["width"]/2+x-cam["x"],r["y"]+r["height"]/2+y-cam["y"])
            assert canvas.evaluate("(e,p)=>document.elementFromPoint(p[0],p[1])===e",xy),(xy,cam)
            return xy
        def click(button="left"):
            if locked:page.mouse.down(button=button);page.mouse.up(button=button)
            else:page.mouse.click(*point,button=button)
            page.wait_for_timeout(150)
        def arm():
            canvas.focus();page.keyboard.press("m");page.wait_for_timeout(140)
            if baseline:expect(banner).to_have_count(0)
            else:expect(banner).to_contain_text("强制移动 M")
        def command_dst():
            s=snap();c=s["camera"];p=s["cursor"];assert p and s["pointerLocked"]==locked
            return {"x":c["x"]+p["x"]-w/2,"y":c["y"]+p["y"]-h/2}
        def assert_move(expected):
            s=snap();o=s["order"];assert o["type"]=="move" and not o.get("targetId"),o
            assert math.hypot(o["destination"]["x"]-expected["x"],o["destination"]["y"]-expected["y"])<2,(o,expected)
            assert s["attackAim"] is None and s["abilityAim"] is None
        advance(30)
        box=mm.bounding_box();assert (box["width"],box["height"])==(204,142),box
        mapclick(1460,1160,"right",True);d=snap()["order"]["destination"]
        assert abs(d["x"]-1458.8235294117646)<1e-6 and abs(d["y"]-1161.9718309859154)<1e-6
        advance(255);canvas.focus();page.keyboard.press("h");page.wait_for_function("window.__TRILANE_TEST__.snapshot().order.type==='hold'")
        advance(294)
        page.set_viewport_size({"width":w,"height":h});page.wait_for_timeout(120)
        mapclick(1726,989,integer=True)
        if locked:
            page.get_by_test_id("pointer-lock-toggle").click()
            page.wait_for_function("document.pointerLockElement!==null && window.__TRILANE_TEST__.snapshot().pointerLocked")
            page.wait_for_timeout(150)
            point=None
        else:
            point=pos(1726,989);page.mouse.move(*point);page.wait_for_timeout(150)
        expected=command_dst()
        h0=next(q for q in snap()["aiTactics"] if q["id"]=="hero-ember-3-8");dist=math.hypot(expected["x"]-h0["position"]["x"],expected["y"]-h0["position"]["y"])
        assert h0["radius"]<dist<h0["radius"]+32,(expected,h0,dist)
        expect(page.get_by_test_id("target-inspection")).to_have_attribute("data-target-id",h0["id"])
        click("right");assert snap()["order"]["type"]=="attack" and snap()["order"]["targetId"]==h0["id"]
        ordinary=snap()
        # Existing A selection at the identical halo still locks the enemy;
        # M changes only the explicit move gesture, not the attack rule.
        canvas.focus();page.keyboard.press("a");expect(banner).to_contain_text("攻击移动 A");click()
        assert snap()["order"]==ordinary["order"];expect(banner).to_have_count(0)
        arm()
        assert snap()["order"]==ordinary["order"]
        if baseline:
            click();assert snap()["order"]==ordinary["order"]
            return {"viewport":[w,h],"locked":locked,"baseline":True,"actualGround":expected,"enemyBodyRadius":h0["radius"],"groundDistance":dist,"ordinaryRightClick":"attack","mLeftClick":"noMove","actualOrder":snap()["order"],"pageErrors":errors}
        expect(page.get_by_test_id("target-inspection")).to_have_count(0)
        bannerbox=banner.bounding_box();assert bannerbox
        assert 0<=bannerbox["x"] and bannerbox["x"]+bannerbox["width"]<=w+1 and bannerbox["y"]+bannerbox["height"]<h
        assert banner.evaluate("e=>getComputedStyle(e).pointerEvents")=="none"
        preview=snap()["moveAim"];assert math.hypot(preview["x"]-expected["x"],preview["y"]-expected["y"])<2
        # Actual paint at ground destination, outside enemy body. Sample
        # the cyan move marker circle (not ordinary enemy targeting).
        pixels=canvas.evaluate("""(e,[p,c])=>{
          const r=e.getBoundingClientRect(),sx=e.width/r.width,sy=e.height/r.height;
          const x=p.x-c.x+r.width/2,y=p.y-c.y+r.height/2,d=e.getContext('2d').getImageData(0,0,e.width,e.height).data;
          let count=0;for(let i=0;i<36;i++){const a=i*Math.PI*2/36;let ok=false;
            for(let k=-2;k<=2;k++){const xx=Math.round((x+Math.cos(a)*(12+k))*sx),yy=Math.round((y+Math.sin(a)*(12+k))*sy),j=(yy*e.width+xx)*4;
            if(d[j+1]>185&&d[j+2]>170&&d[j+1]>d[j]+50)ok=true;}
            if(ok)count++;
          }return count;
        }""",[preview,snap()["camera"]])
        assert pixels>=12,pixels
        before=snap();click("right");expect(banner).to_have_count(0)
        assert snap()["order"]==before["order"] and snap()["moveAim"] is None
        arm();page.keyboard.press("Escape");expect(banner).to_have_count(0)
        assert snap()["order"]==before["order"]
        if locked:
            page.wait_for_function("document.pointerLockElement===null")
            page.get_by_test_id("pointer-lock-toggle").click()
            page.wait_for_function("document.pointerLockElement!==null && window.__TRILANE_TEST__.snapshot().pointerLocked")
            page.wait_for_timeout(140)
        else:page.mouse.move(*point)
        arm();expected=command_dst();old=snap()
        click();assert_move(expected);expect(banner).to_have_count(0)
        moved=snap();assert moved["player"]["mana"]==old["player"]["mana"] and moved["tick"]==old["tick"]
        # Real native movement in the following ticks, despite enemy in
        # ordinary attack reach; not merely a different UI label.
        p0=moved["player"]["position"];events=advance(300);p1=snap()["player"]["position"]
        assert math.hypot(p1["x"]-expected["x"],p1["y"]-expected["y"])<math.hypot(p0["x"]-expected["x"],p0["y"]-expected["y"])-20
        assert not any(e["type"]=="attack" and e.get("sourceId")=="hero-verdant-1-1" for e in events)
        if not locked:
            # A minimap M gesture commits only on release, does not pan.
            arm();old=snap();a=mapxy(1250,1250);b=mapxy(1230,1290)
            page.mouse.move(*a);page.mouse.down();page.mouse.move(*b);page.wait_for_timeout(140)
            assert snap()["order"]==old["order"] and math.hypot(snap()["camera"]["x"]-old["camera"]["x"],snap()["camera"]["y"]-old["camera"]["y"])<2
            box=mm.bounding_box();page.mouse.up();page.wait_for_timeout(140)
            # Native CSS pixel mouse coordinate quantization can round once.
            new=snap()["order"];assert new["type"]=="move" and not new.get("targetId")
            assert abs(new["destination"]["x"]-1230)<40 and abs(new["destination"]["y"]-1290)<40
            expect(banner).to_have_count(0)
            # Re-arming during an already held camera drag cannot turn the
            # former gesture into a movement order at its release point.
            page.mouse.move(*mapxy(1400,1000));page.mouse.down();page.mouse.move(*mapxy(1500,1000));page.wait_for_timeout(140)
            prior=snap()["order"];canvas.focus();page.keyboard.press("m")
            page.mouse.move(*mapxy(1600,1000));page.mouse.up();page.wait_for_timeout(140)
            assert snap()["order"]==prior
            page.keyboard.press("Escape");expect(banner).to_have_count(0)
        if not locked:
            page.get_by_role("button",name="打开操作说明").click()
            expect(page.get_by_text("M 后左键强制移动",exact=False)).to_be_visible()
            page.keyboard.press("Escape")
        assert not errors,errors
        return {"viewport":[w,h],"locked":locked,"baseline":False,"ordinaryRightClick":"attack","mLeftClick":"moveOnly","actualGround":expected,"enemyBodyRadius":h0["radius"],"groundDistance":dist,"markerPixels":pixels,"nativeMoved":math.hypot(p1["x"]-p0["x"],p1["y"]-p0["y"]),"noAttackWhileMoving":True,"rightEscapeCancel":True,"ordinaryAUnchanged":True,"bannerNoClickCapture":True,"helpVisible":not locked,"minimapReleaseOnly":not locked,"pageErrors":errors}
    finally:page.close()

def main():
    p=argparse.ArgumentParser();p.add_argument("--url",required=True);p.add_argument("--chromium",required=True);p.add_argument("--baseline",action="store_true");a=p.parse_args()
    with sync_playwright() as pl:
        b=pl.chromium.launch(executable_path=a.chromium,headless=True,args=["--no-sandbox","--disable-dev-shm-usage"])
        try:
            for w,h in [(1368,912),(1024,768),(390,844)]:
                for locked in (False,True):
                    print(json.dumps(scenario(b,a.url,w,h,locked,a.baseline),ensure_ascii=False),flush=True)
        finally:b.close()
if __name__=="__main__":main()
