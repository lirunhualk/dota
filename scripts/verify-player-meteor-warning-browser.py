"""Actual naturally cast hostile meteor: offscreen warning, stay vs native dodge."""
import argparse,json,math
from pathlib import Path
from playwright.sync_api import sync_playwright,expect

def scenario(browser,url,w,h,dodge,baseline):
    # Establish one deterministic real input trajectory on the same actual
    # desktop minimap. Only after a real hostile cast, resize this same
    # paused game to the requested viewport, as a player could do.
    route=json.loads(Path(__file__).with_name("r35-meteor-route.json").read_text())
    page=browser.new_page(viewport={"width":1368,"height":912});errors=[];page.on("pageerror",lambda e:errors.append(str(e)))
    try:
        page.goto(url,wait_until="networkidle");page.get_by_test_id("hero-ranger").click();page.get_by_test_id("start-game").click()
        page.wait_for_function("window.__TRILANE_TEST__.snapshot()?.pointerLocked")
        page.keyboard.press("p");expect(page.get_by_test_id("pause-toggle")).to_contain_text("继续")
        page.keyboard.press("Escape");page.wait_for_function("document.pointerLockElement===null && !window.__TRILANE_TEST__.snapshot().pointerLocked")
        page.mouse.move(1368*.4,912*.45);page.get_by_test_id("battle-canvas").focus()
        mm=page.get_by_test_id("minimap");box=mm.bounding_box();assert box
        assert box["width"]==route["mapWidth"] and box["height"]==route["mapHeight"],box
        warning=page.get_by_test_id("player-meteor-warning");expect(warning).to_have_count(0)
        def snap():return page.evaluate("window.__TRILANE_TEST__.snapshot()")
        initial=snap()["tick"];assert initial<=route["initialTick"],initial
        if initial<route["initialTick"]:page.evaluate("n=>window.__TRILANE_TEST__.advanceSeconds(n/30)",route["initialTick"]-initial)
        assert snap()["tick"]==route["initialTick"]
        def mapclick(x,y,button="left"):
            mx=box["x"]+box["width"]*x/3200;my=box["y"]+box["height"]*y/2200
            page.mouse.move(mx,my);page.mouse.click(mx,my,button=button)
        def move_to(x,y):
            mapclick(x,y,"right")
            order=snap()["order"]
            assert order["type"]=="move",order
            d=order["destination"]
            assert abs(d["x"]-x)<55 and abs(d["y"]-y)<55,(d,x,y)
        # Frozen native audit determines an exact same-seed user route,
        # verified from actual UI ally coordinates and ordinary map clicks.
        next_tick=route["initialTick"];commands=0;found=None
        scan="""([nextTick])=>{
          const b=window.__TRILANE_TEST__;
          for(let i=0;i<500;i++){
            const s=b.snapshot(),ally=s.aiTactics.find(h=>h.id==='hero-verdant-2-2');
            if(s.status!=='playing'||s.tick>=18000)return {done:true,time:s.time};
            if(s.player.alive&&ally?.alive&&s.tick>=nextTick)return {command:true,tick:s.tick,position:ally.position};
            const es=b.advanceSeconds(1/30,true)||[],now=b.snapshot();
            if(now.tick!==s.tick+1)throw Error('native tick mismatch');
            for(const e of es){
              if(e.type!=='cast'||e.heroClass!=='arcanist'||e.slot!=='R'||e.sourceTeam!=='ember'||!now.player.alive)continue;
              const distance=Math.hypot(now.player.position.x-e.position.x,now.player.position.y-e.position.y);
              const exit=270-distance,remaining=e.at+1-now.time;
              if(exit>=0&&remaining>.85&&exit+20<225*remaining&&!now.player.statuses.some(x=>['slow','stun'].includes(x.type)))
                return {found:true,event:e,player:now.player,remaining,exit,time:now.time,tick:now.tick};
            }
          }
          return {time:b.snapshot().time};
        }"""
        for _ in range(150):
            result=page.evaluate(scan,[next_tick])
            if result.get("command"):
                expected=route["route"][commands];p=result["position"]
                px=math.floor(p["x"]/3200*box["width"]+.5);py=math.floor(p["y"]/2200*box["height"]+.5)
                assert (result["tick"],px,py)==(expected["tick"],expected["x"],expected["y"]),(result,expected)
                page.mouse.move(box["x"]+px,box["y"]+py)
                page.mouse.click(box["x"]+px,box["y"]+py,button="right")
                d=snap()["order"]["destination"]
                assert abs(d["x"]-max(24,min(3176,expected["dest"]["x"])))<1e-5 and abs(d["y"]-max(24,min(2176,expected["dest"]["y"])))<1e-5,(d,expected)
                commands+=1;next_tick=result["tick"]+route["intervalTicks"]
            elif result.get("found"):found=result;break
            elif result.get("done"):break
        assert found,("fixed UI support route failed to expose real escapable hostile meteor",result,commands)
        assert commands==route["nativeObservation"]["commands"] and found["tick"]==route["nativeObservation"]["tick"],(commands,found)
        ev=found["event"];source=ev["heroId"];center=ev["position"]
        # Resizing the actual page does not change the paused native game.
        if (w,h)!=(1368,912):
            page.set_viewport_size({"width":w,"height":h});page.wait_for_timeout(180)
            assert snap()["tick"]==found["tick"]
            box=mm.bounding_box();assert box
        # Stop the support route and view the opposite map corner; pending
        # native impact and player's position remain, camera alone moves.
        page.keyboard.press("s");page.wait_for_function("window.__TRILANE_TEST__.snapshot().order.type==='idle'")
        p=snap()["player"]["position"]
        remote=(2800,1900) if p["x"]<1600 else (400,1900 if p["y"]<1100 else 250)
        mapclick(*remote);page.wait_for_timeout(120);view=snap()
        assert abs(p["x"]-view["camera"]["x"])>w/2 or abs(p["y"]-view["camera"]["y"])>h/2,(p,view["camera"])
        assert view["tick"]==found["tick"] and view["timeScale"]==.5
        if baseline:
            expect(warning).to_have_count(0);assert not errors,errors
            return {"viewport":[w,h],"baseline":True,"castTick":ev["tick"],"source":source,"remaining":found["remaining"],"exitDistance":found["exit"],"actualPendingOffscreen":True,"warningAbsent":True,"supportCommands":commands,"pageErrors":errors}
        expect(warning).to_be_visible()
        expect(warning).to_contain_text("敌星陨")
        expected=math.ceil(found["remaining"]*10-1e-7)/10
        expect(warning).to_contain_text(f"{expected:.1f}s")
        expect(warning).to_contain_text(f"出圈≥{math.floor(found['exit'])+1}")
        assert warning.evaluate("e=>getComputedStyle(e).pointerEvents")=="none"
        wb=warning.bounding_box();skills=page.get_by_test_id("ability-W").bounding_box()
        assert wb and skills and wb["y"]+wb["height"]<=skills["y"]+1,(wb,skills)
        assert wb["x"]>=0 and wb["x"]+wb["width"]<=w,(wb,w)
        def pixels():
            return mm.evaluate("""(c,[wx,wy])=>{
              const r=c.getBoundingClientRect(),sx=c.width/r.width,sy=c.height/r.height;
              const x=Math.round(wx/3200*c.width),y=Math.round(wy/2200*c.height),rx=Math.ceil(270/3200*c.width+3*sx),ry=Math.ceil(270/2200*c.height+3*sy);
              const left=Math.max(0,x-rx),top=Math.max(0,y-ry),ww=Math.min(c.width-left,2*rx+1),hh=Math.min(c.height-top,2*ry+1);
              const {data}=c.getContext('2d').getImageData(left,top,ww,hh);let n=0;
              for(let i=0;i<data.length;i+=4)if(data[i]>210&&data[i+1]<100&&data[i+2]>120&&data[i+2]<190)n++;
              return n;
            }""",[center["x"],center["y"]])
        marker=pixels();assert marker>=4,marker
        page.wait_for_timeout(250);assert snap()["tick"]==view["tick"]
        expect(warning).to_contain_text(f"{expected:.1f}s")
        if not dodge:
            # Real wall-clock half speed advances only a fraction of a second.
            page.keyboard.press("p");expect(page.get_by_test_id("pause-toggle")).to_contain_text("暂停");page.wait_for_timeout(380)
            page.keyboard.press("p");expect(page.get_by_test_id("pause-toggle")).to_contain_text("继续")
            elapsed=snap()["time"]-view["time"]
            assert .08<elapsed<.5,(elapsed,view["time"])
            remain=ev["at"]+1-snap()["time"]
            assert remain>0
            expect(warning).to_contain_text(f"{max(.1,math.ceil(remain*10-1e-7)/10):.1f}s")
        else:
            # Actual ordinary right click towards an outward point, not a
            # simulated teleport. The dangerous circle has a true safe edge.
            dx=p["x"]-center["x"];dy=p["y"]-center["y"];length=math.hypot(dx,dy) or 1
            if math.hypot(dx,dy)<1:dx=1;dy=0
            target=(max(24,min(3176,p["x"]+dx/length*600)),max(24,min(2176,p["y"]+dy/length*600)))
            move_to(*target)
        escaped_before=False;impact=None;damage=None;preimpact_tick=None
        # Actual fixed simulation ticks; distinguish meteor impact tick from
        # unrelated regular attacks or spells from the same caster.
        for _ in range(40):
            row=page.evaluate("()=>{const b=window.__TRILANE_TEST__;const events=b.advanceSeconds(1/30,true)||[];return {events,s:b.snapshot()}}")
            s=row["s"];events=row["events"]
            outside=math.hypot(s["player"]["position"]["x"]-center["x"],s["player"]["position"]["y"]-center["y"])>270
            if outside and s["time"]<ev["at"]+1-1e-8 and dodge and not escaped_before:
                escaped_before=True;preimpact_tick=s["tick"]
                expect(warning).to_have_count(0)
            hit=next((e for e in events if e["type"]=="abilityImpact" and e["sourceId"]==source and abs(e["position"]["x"]-center["x"])<1 and abs(e["position"]["y"]-center["y"])<1),None)
            if hit:
                impact=hit
                # Native player ID is the scoreboard's sole human row.
                own_id=next(r["id"] for team in s["scoreboard"] for r in team["rows"] if r["isPlayer"])
                damage=next((e for e in events if e["type"]=="damage" and e["sourceId"]==source and e["targetId"]==own_id and e["tick"]==hit["tick"] and e["amount"]>0),None)
                break
        assert impact,("no actual impact",found)
        assert escaped_before and damage is None if dodge else damage and damage["amount"]>0,(escaped_before,damage,found)
        expect(warning).to_have_count(0);page.wait_for_timeout(180);after_pixels=pixels();assert after_pixels<marker,(marker,after_pixels)
        if not dodge:
            # Actual native hostile meteor stun, not an injected status.
            assert s["player"]["alive"] and any(v["type"]=="stun" and v["remaining"]>0 for v in s["player"]["statuses"])
            for slot in ("Q","W","E","R"):
                button=page.get_by_test_id("ability-"+slot)
                expect(button).to_be_disabled();expect(button).to_have_attribute("data-readiness","stunned")
                expect(page.get_by_test_id("ability-readiness-"+slot)).to_have_text("眩晕")
                expect(page.get_by_test_id("ability-mana-cost-"+slot)).to_be_visible()
        assert not errors,errors
        return {"viewport":[w,h],"dodge":dodge,"baseline":False,"source":source,"castTick":ev["tick"],"remaining":found["remaining"],
                "exitDistance":found["exit"],"supportCommands":commands,"markerPixels":marker,"afterPixels":after_pixels,"escapedBeforeImpact":escaped_before,
                "actualImpactTick":impact["tick"],"actualMeteorDamage":damage["amount"] if damage else 0,"pauseStable":True,"offscreen":True,"pageErrors":errors}
    finally:page.close()
def main():
    p=argparse.ArgumentParser();p.add_argument("--url",required=True);p.add_argument("--chromium",required=True);p.add_argument("--baseline",action="store_true");a=p.parse_args()
    with sync_playwright() as pl:
        b=pl.chromium.launch(executable_path=a.chromium,headless=True,args=["--no-sandbox","--disable-dev-shm-usage"])
        try:
            for w,h in [(1368,912),(1024,768),(390,844)]:
                for dodge in ([False] if a.baseline else [False,True]):
                    print(json.dumps(scenario(b,a.url,w,h,dodge,a.baseline),ensure_ascii=False),flush=True)
        finally:b.close()
if __name__=="__main__":main()
