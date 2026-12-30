"""Same fixed natural mid-lane fight: real player, allied and incoming arrows."""
import argparse,json,math
from playwright.sync_api import sync_playwright,expect

def scenario(browser,url,w,h,baseline):
    page=browser.new_page(viewport={"width":1368,"height":912});errors=[]
    page.on("pageerror",lambda e:errors.append(str(e)))
    try:
        page.goto(url,wait_until="networkidle");page.get_by_test_id("hero-ranger").click();page.get_by_test_id("start-game").click()
        page.wait_for_function("window.__TRILANE_TEST__.snapshot()?.pointerLocked")
        page.keyboard.press("p");expect(page.get_by_test_id("pause-toggle")).to_contain_text("继续")
        page.keyboard.press("Escape");page.wait_for_function("document.pointerLockElement===null && !window.__TRILANE_TEST__.snapshot().pointerLocked")
        mm=page.get_by_test_id("minimap");canvas=page.get_by_test_id("battle-canvas")
        def snap():return page.evaluate("window.__TRILANE_TEST__.snapshot()")
        def advance(tick):
            old=snap()["tick"];assert old<=tick,(old,tick)
            events=page.evaluate("n=>n?window.__TRILANE_TEST__.advanceSeconds(n/30,true):[]",tick-old)
            assert snap()["tick"]==tick,snap()["tick"]
            return events
        def mapclick(x,y,button="left",integer=False):
            box=mm.bounding_box();assert box
            px=x/3200*box["width"];py=y/2200*box["height"]
            if integer:px=math.floor(px+.5);py=math.floor(py+.5)
            page.mouse.click(box["x"]+px,box["y"]+py,button=button);page.wait_for_timeout(120)
        def authoritative(events,source,target,tick):
            attack=next(e for e in events if e["type"]=="attack" and e["sourceId"]==source and e["targetId"]==target and e["tick"]==tick)
            assert attack["attackStyle"]=="arrow",attack
            hit=next(e for e in events if e["type"]=="damage" and e.get("sourceId")==source and e["targetId"]==target and e["tick"]==tick)
            assert hit["amount"]>0 and hit["targetPosition"]==attack["targetPosition"],(attack,hit)
            visual=next(v for v in snap()["visuals"] if v["kind"]=="arrow" and v["from"]==attack["sourcePosition"] and v["to"]==attack["targetPosition"] and abs(v["start"]-attack["at"])<1e-7)
            assert visual["settledHead"]==attack["targetPosition"] and abs(visual["duration"]-.32)<1e-7,visual
            return visual,hit["amount"]
        def strip(v):
            cam=snap()["camera"];page.wait_for_timeout(120)
            return canvas.evaluate("""(e,[v,cam])=>{
              const box=e.getBoundingClientRect(),sx=e.width/box.width,sy=e.height/box.height;
              const d=e.getContext('2d').getImageData(0,0,e.width,e.height).data;
              const dx=v.to.x-v.from.x,dy=v.to.y-v.from.y,len=Math.hypot(dx,dy),nx=-dy/len,ny=dx/len;
              const rgb=(x,y)=>{const px=Math.round(x*sx),py=Math.round(y*sy),i=(py*e.width+px)*4;return [d[i],d[i+1],d[i+2]]};
              const lum=c=>.2126*c[0]+.7152*c[1]+.0722*c[2];
              const rows=[];
              for(let i=0;i<28;i++){
                const f=.55+i*.27/27,x=v.from.x+dx*f-cam.x+box.width/2,y=v.from.y+dy*f-cam.y+box.height/2;
                if(x<12||x>box.width-12||y<12||y>box.height-12||document.elementFromPoint(box.left+x,box.top+y)!==e)continue;
                for(const sign of [-1,1]){
                  const center=rgb(x,y),side=rgb(x+nx*3*sign,y+ny*3*sign),outside=rgb(x+nx*7*sign,y+ny*7*sign);
                  rows.push({center,side,outside,delta:lum(side)-lum(outside)});
                }
              }
              return {samples:rows.length,brightSides:rows.filter(r=>r.delta>30).length,
                meanContrast:rows.reduce((a,r)=>a+r.delta,0)/rows.length,rows};
            }""",[v,cam])
        advance(30)
        box=mm.bounding_box();assert (box["width"],box["height"])==(204,142),box
        mapclick(1460,1160,"right",True);d=snap()["order"]["destination"]
        assert abs(d["x"]-1458.8235294117646)<1e-6 and abs(d["y"]-1161.9718309859154)<1e-6,d
        advance(255);canvas.focus();page.keyboard.press("h")
        page.wait_for_function("window.__TRILANE_TEST__.snapshot().order.type==='hold'")
        page.set_viewport_size({"width":w,"height":h});page.wait_for_timeout(120);mapclick(1600,1080)
        first=advance(294)
        incoming,in_damage=authoritative(first,"hero-ember-3-8","hero-verdant-1-1",294)
        assert snap()["player"]["alive"]
        in_strip=strip(incoming);assert in_strip["samples"]>=45,in_strip
        second=advance(331)
        own,own_damage=authoritative(second,"hero-verdant-1-1","hero-ember-3-8",327)
        ally,ally_damage=authoritative(second,"creep-verdant-mid-ranged-32","creep-ember-mid-melee-41",331)
        own_strip=strip(own);ally_strip=strip(ally)
        assert own_strip["samples"]>=45 and ally_strip["samples"]>=45,(own_strip,ally_strip)
        if not baseline:
            assert own["playerRelation"]=="outgoing" and incoming["playerRelation"]=="incoming", (own,incoming)
            assert ally.get("playerRelation") is None,(ally,)
            assert own["color"]==ally["color"]=="#69e5a7" and incoming["color"]=="#ff886f"
            # Predeclared against the actual frozen parent in three viewports:
            # own bright sides 12–13/56, contrast10.72–11.06; incoming0/56,
            # 2.63–2.73. Require substantial lift, not just a new metadata tag.
            assert own_strip["brightSides"]>=25 and own_strip["meanContrast"]>=22,own_strip
            assert in_strip["brightSides"]>=30 and in_strip["meanContrast"]>=35,in_strip
            # The ally line uses the original renderer. These samples are
            # away from the source/endpoints; near-crossing human line overlap
            # may legitimately cover only a few pixels, not recolor the ally.
            _,parent_ally,parent_mean={1368:(13,10,8.966746428571424),1024:(13,10,8.998664285714282),390:(12,9,8.007721428571427)}[w]
            assert abs(ally_strip["brightSides"]-parent_ally)<=3 and abs(ally_strip["meanContrast"]-parent_mean)<=3,ally_strip
        assert snap()["tick"]==331 and snap()["order"]["type"]=="hold" and not errors,errors
        def condensed(v):return {k:v[k] for k in ("samples","brightSides","meanContrast")}
        return {"viewport":[w,h],"baseline":baseline,"ownDamage":own_damage,"incomingDamage":in_damage,"allyDamage":ally_damage,
                "ownTick":327,"incomingTick":294,"allyTick":331,"own":condensed(own_strip),"incoming":condensed(in_strip),"ally":condensed(ally_strip),
                "actualEndpointsAndDuration":True,"unchangedPlayerOrderAndTick":True,"pageErrors":errors}
    finally:page.close()

def main():
    p=argparse.ArgumentParser();p.add_argument("--url",required=True);p.add_argument("--chromium",required=True);p.add_argument("--baseline",action="store_true");a=p.parse_args()
    with sync_playwright() as pl:
        b=pl.chromium.launch(executable_path=a.chromium,headless=True,args=["--no-sandbox","--disable-dev-shm-usage"])
        try:
            for w,h in [(1368,912),(1024,768),(390,844)]:
                print(json.dumps(scenario(b,a.url,w,h,a.baseline),ensure_ascii=False),flush=True)
        finally:b.close()
if __name__=="__main__":main()
