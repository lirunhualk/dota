"""Actual fixed browser-start natural midgame tower lock handoff; no state injection."""
import argparse,json,math
from playwright.sync_api import sync_playwright,expect

def scenario(browser,url,w,h):
    page=browser.new_page(viewport={"width":w,"height":h});errors=[];page.on("pageerror",lambda e:errors.append(str(e)))
    try:
        page.goto(url,wait_until="networkidle");page.get_by_test_id("hero-ranger").click();page.get_by_test_id("start-game").click()
        page.wait_for_function("window.__TRILANE_TEST__.snapshot()?.pointerLocked")
        page.keyboard.press("p");expect(page.get_by_test_id("pause-toggle")).to_contain_text("继续")
        page.keyboard.press("Escape");page.wait_for_function("document.pointerLockElement===null")
        page.evaluate("window.__TRILANE_TEST__.advanceSeconds(Math.max(0,539.8-window.__TRILANE_TEST__.snapshot().time))")
        scan="""()=>{
          const bridge=window.__TRILANE_TEST__;
          const dist=(a,b)=>Math.hypot(a.position.x-b.position.x,a.position.y-b.position.y);
          function eligible(s){
            return s.aiTactics.flatMap(hero=>{
              if(!hero.alive||hero.health/hero.maxHealth<.3||hero.health/hero.maxHealth>.55)return [];
              const tower=s.towerTactics.find(t=>t.alive&&t.team!==hero.team&&t.lane===hero.lane&&t.targetId===hero.id&&dist(t,hero)<=t.attackRange+hero.radius);
              if(!tower||!s.creepTactics.some(c=>c.alive&&c.team===hero.team&&dist(c,tower)<=tower.attackRange+c.radius))return [];
              return [{hero,tower}];
            });
          }
          for(let i=0;i<100;i++){
            const before=bridge.snapshot(true);
            if(before.status!=='playing'||before.time>=720)return {finished:true,time:before.time};
            const due=eligible(before);
            bridge.advanceSeconds(due.length?1/30:.2);
            const after=bridge.snapshot(true);
            if(after.tick!==before.tick+1)continue;
            for(const pair of due){
              const {hero,tower}=pair,now=after.aiTactics.find(h=>h.id===hero.id);
              if(!now?.alive||now.state!=='push'||now.order.type!=='move'||!now.order.destination||
                 Math.hypot(now.order.destination.x-tower.position.x,now.order.destination.y-tower.position.y)<=tower.attackRange+hero.radius||dist(now,tower)<=dist(hero,tower))continue;
              const start={hero,tower,now,tick:after.tick,time:after.time,playerOrder:after.order};
              for(let j=0;j<150;j++){
                bridge.advanceSeconds(1/30);const current=bridge.snapshot(true);
                const t=current.towerTactics.find(t=>t.id===tower.id);
                const h=current.aiTactics.find(h=>h.id===hero.id);
                const creep=current.creepTactics.find(c=>c.id===t?.targetId&&c.alive&&c.team===hero.team);
                if(t?.alive&&creep&&h?.alive&&dist(t,h)>t.attackRange+h.radius){
                  return {found:true,start,tower:t,hero:h,creep,time:current.time,tick:current.tick,order:current.order,timeScale:current.timeScale};
                }
              }
              // An attempted peel is not a successful transfer. Resume from
              // actual current state, never reset or inject a desired target.
            }
          }
          return {finished:false,time:bridge.snapshot().time};
        }"""
        found=None
        for _ in range(160):
            result=page.evaluate(scan)
            if result.get("found"):found=result;break
            if result.get("finished"):break
        assert found,("no actual successful tower handoff between 540 and 720",result)
        before=found["start"];tower=before["tower"];hero=before["hero"]
        assert tower["targetId"]==hero["id"] and before["now"]["order"]["type"]=="move"
        assert found["tower"]["targetId"]==found["creep"]["id"] and found["creep"]["team"]==hero["team"]
        assert found["hero"]["id"]==hero["id"] and found["hero"]["alive"]
        assert math.hypot(found["hero"]["position"]["x"]-tower["position"]["x"],found["hero"]["position"]["y"]-tower["position"]["y"])>tower["attackRange"]+hero["radius"]
        assert found["order"]==before["playerOrder"] and found["timeScale"]==.5 and 540<=before["time"]<720 and not errors
        return {"viewport":[w,h],"hero":hero["id"],"tower":tower["id"],"creep":found["creep"]["id"],"started":before["time"],"handoff":found["time"],"playerOrderUnchanged":True,"pageErrors":errors}
    finally:page.close()

def main():
    p=argparse.ArgumentParser();p.add_argument("--url",required=True);p.add_argument("--chromium",required=True);a=p.parse_args()
    with sync_playwright() as pl:
        b=pl.chromium.launch(executable_path=a.chromium,headless=True,args=["--no-sandbox","--disable-dev-shm-usage"])
        try:
            for w,h in [(1368,912),(1024,768)]:
                print(json.dumps(scenario(b,a.url,w,h),ensure_ascii=False),flush=True)
        finally:b.close()
if __name__=="__main__":main()
