"""Actual natural native actions and camera inputs; never inspect future AI orders."""
import argparse,json,math
from playwright.sync_api import sync_playwright,expect

def scenario(browser,url,w,h,baseline):
    page=browser.new_page(viewport={'width':w,'height':h});errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
    try:
        page.goto(url,wait_until='networkidle');page.get_by_test_id('hero-ranger').click();page.get_by_test_id('start-game').click();page.wait_for_function('window.__TRILANE_TEST__.snapshot()?.pointerLocked')
        page.keyboard.press('p');expect(page.get_by_test_id('pause-toggle')).to_contain_text('继续');page.keyboard.press('Escape');page.wait_for_function('document.pointerLockElement===null && !window.__TRILANE_TEST__.snapshot().pointerLocked')
        canvas=page.get_by_test_id('battle-canvas');mm=page.get_by_test_id('minimap');panel=page.get_by_test_id('target-inspection');row=page.get_by_test_id('observed-enemy-action')
        def snap():return page.evaluate('window.__TRILANE_TEST__.snapshot(true)')
        def advance(tick):
            n=tick-snap()['tick'];assert n>=0
            events=page.evaluate('n=>n?window.__TRILANE_TEST__.advanceSeconds(n/30,true):[]',n);assert snap()['tick']==tick
            page.wait_for_timeout(140);return events
        def camera(x,y):
            box=mm.bounding_box();assert box
            page.mouse.click(box['x']+x/3200*box['width'],box['y']+y/2200*box['height']);page.wait_for_timeout(160)
        def screen(world):
            cam=snap()['camera'];r=canvas.bounding_box();p=(r['x']+r['width']/2+world['x']-cam['x'],r['y']+r['height']/2+world['y']-cam['y'])
            assert 0<=p[0]<w and 0<=p[1]<h and canvas.evaluate('(e,p)=>document.elementFromPoint(p[0],p[1])===e',p),(p,cam,world)
            return p
        def inspect(hero_id):
            hero=next(q for q in snap()['aiTactics'] if q['id']==hero_id);assert hero['alive']
            page.mouse.move(*screen(hero['position']));expect(panel).to_have_attribute('data-target-id',hero_id);return hero
        def event(events,typ,source,target):
            match=[e for e in events if e['type']==typ and e.get('sourceId',e.get('heroId'))==source and e.get('targetId')==target];assert len(match)==1,(typ,source,target,events)
            e=match[0];to=e['targetPosition'] if typ=='attack' else e['position'];screen(e['sourcePosition']);screen(to)
            settled=[x for x in events if x['type']=='damage' and x.get('sourceId')==source and x.get('targetId')==target and x['amount']>0]
            assert settled,(e,events);return e,settled[0]['amount']
        def check(e,label):
            if baseline:expect(row).to_have_count(0);return
            expect(row).to_have_attribute('data-action-source',e.get('sourceId',e.get('heroId')));expect(row).to_have_attribute('data-action-target',e['targetId'])
            expect(row).to_have_attribute('data-action-kind','attack' if e['type']=='attack' else 'cast');expect(row).to_contain_text(label)
            bbox=row.bounding_box();assert bbox and bbox['x']>=0 and bbox['y']>=0 and bbox['x']+bbox['width']<=w+1 and bbox['y']+bbox['height']<=h+1,bbox
            assert row.evaluate("e=>getComputedStyle(e).pointerEvents")=='none'
        # Natural idle-player fixture uses original native game seed 20260728.
        camera(2265,1785);advance(485);hero='hero-ember-4-9';inspect(hero)
        expect(row).to_have_count(0) # no future order prediction
        e,amount=event(advance(486),'attack',hero,'hero-verdant-4-4');inspect(hero);check(e,'最近普攻 → 灵杉')
        t=snap()['tick'];page.wait_for_timeout(1600);assert snap()['tick']==t;check(e,'最近普攻 → 灵杉')
        # Keep the same current source in view: first receipt expires after 1.2
        # native seconds, not wall clock, before the next natural attack.
        advance(523);inspect(hero);expect(row).to_have_count(0)
        new,amt2=event(advance(524),'attack',hero,'creep-verdant-bottom-melee-33');inspect(hero);check(new,'最近普攻 → 下路近战兵')
        # Store the same inspected hero via real direct order before camera pan;
        # the inspection can persist, but the recent action must disappear.
        page.mouse.click(*screen(next(q for q in snap()['aiTactics'] if q['id']==hero)['position']),button='right');page.wait_for_function("window.__TRILANE_TEST__.snapshot().order.targetId==='hero-ember-4-9'")
        camera(245,1970);expect(row).to_have_count(0);camera(2265,1785);inspect(hero);expect(row).to_have_count(0)
        canvas.focus();page.keyboard.press('s');page.wait_for_function("window.__TRILANE_TEST__.snapshot().order.type==='idle'")
        # A real offscreen arrow fires while camera stays in bottom lane.
        off=advance(550);assert any(x['type']=='attack' and x.get('sourceId')=='hero-ember-3-8' and x.get('targetId')=='creep-verdant-mid-melee-30' for x in off)
        camera(1682,1036);inspect('hero-ember-3-8');expect(row).to_have_count(0)
        # Actual native unit-target cast has source/target IDs unlike AoE.
        camera(1400,365);advance(1265);source='hero-ember-2-7';cast,amt3=event(advance(1266),'cast',source,'hero-verdant-2-2');assert cast['slot']=='Q';inspect(source);check(cast,'奥术弹 → 岩卫')
        # Inspect another actual target without transferring the old source's record.
        camera(245,1970);expect(row).to_have_count(0)
        # No native player command or HP/mana changes from the readout itself.
        assert snap()['order']['type']=='idle' and not errors,errors
        return {'viewport':[w,h],'baseline':baseline,'actualAttack':{'tick':e['tick'],'target':e['targetId'],'damage':amount},'actualRetarget':{'tick':new['tick'],'target':new['targetId'],'damage':amt2},'actualUnitCast':{'tick':cast['tick'],'target':cast['targetId'],'damage':amt3},'pauseStable':True,'expiredAtTick523':True,'panCleared':True,'offscreenNotRevealed':True,'playerOrderUnchanged':True,'pageErrors':errors}
    finally:page.close()

def main():
    p=argparse.ArgumentParser();p.add_argument('--url',required=True);p.add_argument('--chromium',required=True);p.add_argument('--baseline',action='store_true');a=p.parse_args()
    with sync_playwright() as pl:
        b=pl.chromium.launch(executable_path=a.chromium,headless=True,args=['--no-sandbox','--disable-dev-shm-usage'])
        try:
            for w,h in [(1368,912),(1024,768),(390,844)]:print(json.dumps(scenario(b,a.url,w,h,a.baseline),ensure_ascii=False),flush=True)
        finally:b.close()
if __name__=='__main__':main()
