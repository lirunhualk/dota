"""Actual natural combat: stopping is neither hold nor a new move. Touch-only S after fixture setup."""
import argparse,json,math
from playwright.sync_api import sync_playwright,expect

def scenario(browser,url,w,h,baseline):
    page=browser.new_page(viewport={'width':1368,'height':912},has_touch=True);errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
    try:
        page.goto(url,wait_until='networkidle');page.get_by_test_id('hero-ranger').tap();page.get_by_test_id('start-game').tap();page.wait_for_function('window.__TRILANE_TEST__.snapshot()?.player');assert page.evaluate('document.pointerLockElement===null')
        page.get_by_test_id('pause-toggle').tap();expect(page.get_by_test_id('pause-toggle')).to_contain_text('继续')
        cam=page.get_by_test_id('battle-canvas');mm=page.get_by_test_id('minimap');hold=page.get_by_test_id('hold-position');stop=page.get_by_test_id('stop-command');attack=page.get_by_test_id('attack-move-toggle');move=page.get_by_test_id('move-target-toggle');banner=page.get_by_test_id('targeting-status');q=page.get_by_test_id('ability-Q')
        def snap():return page.evaluate('window.__TRILANE_TEST__.snapshot(true)')
        human='hero-verdant-1-1'
        def advance(tick):
            n=tick-snap()['tick'];assert n>=0
            events=page.evaluate('n=>n?window.__TRILANE_TEST__.advanceSeconds(n/30,true):[]',n);assert snap()['tick']==tick;page.wait_for_timeout(130);return events
        def mapxy(x,y):
            box=mm.bounding_box();assert box;return (box['x']+math.floor(x/3200*box['width']+.5),box['y']+math.floor(y/2200*box['height']+.5))
        def maptap(x,y):page.touchscreen.tap(*mapxy(x,y));page.wait_for_timeout(140)
        def screen(x,y):
            s=snap();r=cam.bounding_box();p=(r['x']+r['width']/2+x-s['camera']['x'],r['y']+r['height']/2+y-s['camera']['y']);assert cam.evaluate('(e,p)=>document.elementFromPoint(p[0],p[1])===e',p),(p,s['camera']);return p
        def dist(a,b):return math.hypot(a['x']-b['x'],a['y']-b['y'])
        def same_camera(a):assert dist(snap()['camera'],a)<2,(snap()['camera'],a)
        def attacks(events):return [x for x in events if x['type']=='attack' and x.get('sourceId')==human]
        # Frozen R38 natural encounter: use real hybrid mouse setup then touch
        # H and subsequent commands. No engine state injection.
        advance(30);page.mouse.click(*mapxy(1460,1160),button='right');page.wait_for_timeout(100);d=snap()['order']['destination'];assert abs(d['x']-1458.8235294117646)<1e-6 and abs(d['y']-1161.9718309859154)<1e-6,d
        advance(255);hold.tap();page.wait_for_function("window.__TRILANE_TEST__.snapshot().order.type==='hold'");pos0=snap()['player']['position'];shots=attacks(advance(294));assert shots, 'H must actually attack in the natural encounter';assert snap()['player']['position']==pos0
        page.set_viewport_size({'width':w,'height':h});page.wait_for_timeout(150);maptap(1726,989)
        s=snap();target=next(x for x in s['aiTactics'] if x['id']=='hero-ember-3-8');assert target['alive'];range_=s['player']['stats']['attackRange']+25+target['radius'];assert dist(s['player']['position'],target['position'])<=range_,(s['player']['position'],target,range_)
        # A touch target selection issues actual attack, then Q arms without
        # casting. The independent S action must stop both pursuit and aim.
        point=screen(1726,989);attack.tap();expect(banner).to_contain_text('攻击移动 A');page.touchscreen.tap(*point);page.wait_for_timeout(140);assert snap()['order']['type']=='attack' and snap()['order']['targetId']==target['id'];expect(banner).to_have_count(0)
        q.tap();expect(banner).to_contain_text('贯风箭');before=snap();page.evaluate("window.stopInputs=[];for(const name of ['pointerdown','touchstart','click','keydown'])document.addEventListener(name,e=>{if(e.isTrusted)window.stopInputs.push([name,e.pointerType||'',e.target?.closest?.('[data-testid]')?.dataset?.testid||'',e.key||'']);},true)")
        if baseline:
            expect(stop).to_have_count(0)
            # A tap on the old desktop S hint or mobile command area cannot
            # stop the hero; only the existing physical keyboard S can.
            hint=page.locator('.command-hint > span').filter(has_text='停止')
            if hint.is_visible():hint.tap();page.wait_for_timeout(140);assert snap()['order']==before['order'];expect(banner).to_contain_text('贯风箭')
            canvas=cam;canvas.focus();page.keyboard.press('s')
        else:
            expect(stop).to_be_visible();expect(stop).to_be_enabled();buttons=[attack,move,hold,stop,*[page.get_by_test_id('ability-'+k) for k in 'QWER']];boxes=[e.bounding_box() for e in buttons]
            for button,b in zip(buttons,boxes):
                assert b and b['x']>=0 and b['y']>=0 and b['x']+b['width']<=w+1 and b['y']+b['height']<=h+1,b
                assert button.evaluate('e=>{const r=e.getBoundingClientRect();return document.elementFromPoint(r.x+r.width/2,r.y+r.height/2)?.closest("button")===e}')
            for i,a in enumerate(boxes):
                for b in boxes[:i]:assert not(min(a['x']+a['width'],b['x']+b['width'])-max(a['x'],b['x'])>1 and min(a['y']+a['height'],b['y']+b['height'])-max(a['y'],b['y'])>1),(a,b)
            if w<=600:assert boxes[3]['height']>=30 and boxes[3]['width']>=40,boxes[3]
            stop.tap()
        expect(banner).to_have_count(0);after=snap();assert after['order']=={'type':'idle'} and after['tick']==before['tick'] and after['player']['mana']==before['player']['mana'] and after['player']['position']==before['player']['position'];same_camera(before['camera']);assert after['abilityAim'] is None and after['attackAim'] is None
        # Observe two full game seconds at actual native simulation rate: the
        # player remains idle, with enemies within its ordinary reach.
        stopped=attacks(advance(354));later=snap();assert not stopped and later['player']['alive'] and later['player']['position']==before['player']['position'];assert later['order']=={'type':'idle'}
        enemies=[x for x in later['aiTactics']+later['creepTactics'] if x['team']=='ember' and x['alive'] and dist(later['player']['position'],x['position'])<=later['player']['stats']['attackRange']+25+x['radius']];assert enemies,'stop fixture no legal reachable enemies'
        ev=page.evaluate('window.stopInputs');assert not errors,errors
        if baseline:
            assert any(x[0]=='keydown' and x[3].lower()=='s' for x in ev)
            return {'viewport':[w,h],'baseline':True,'nativeHoldAttacks':len(shots),'touchStopAbsent':True,'keyboardStopped':True,'reachableEnemiesAfterStop':len(enemies),'noAttackOrTravel':True,'pageErrors':errors}
        assert any(x[:3]==['pointerdown','touch','stop-command'] for x in ev),ev
        # Real touch M movement starts, then a touch S arrests it at its
        # present location, rather than replacing it with an approximate move.
        move.tap();maptap(245,1970);moving=snap();assert moving['order']['type']=='move';advance(360);travel=snap();assert dist(travel['player']['position'],moving['player']['position'])>20
        # Arm A while moving; touch stop cancels that pending aim as well.
        attack.tap();expect(banner).to_contain_text('攻击移动 A');old=snap();stop.tap();expect(banner).to_have_count(0);assert snap()['order']=={'type':'idle'};advance(370);assert snap()['player']['position']==old['player']['position']
        # Hybrid mouse click and original keyboard S both reuse this command.
        move.tap();maptap(700,1600);assert snap()['order']['type']=='move';stop.click();assert snap()['order']=={'type':'idle'}
        move.tap();maptap(600,1500);assert snap()['order']['type']=='move';cam.focus();page.keyboard.press('s');assert snap()['order']=={'type':'idle'}
        assert not errors,errors
        return {'viewport':[w,h],'baseline':False,'nativeHoldAttacks':len(shots),'touchStoppedAttackAndQ':True,'reachableEnemiesAfterStop':len(enemies),'noAttackOrTravel':True,'touchStoppedMoveAndA':True,'mouseAndKeyboardStop':True,'stopButtonDimensions':[boxes[3]['width'],boxes[3]['height']],'pageErrors':errors}
    finally:page.close()

def main():
    p=argparse.ArgumentParser();p.add_argument('--url',required=True);p.add_argument('--chromium',required=True);p.add_argument('--baseline',action='store_true');a=p.parse_args()
    with sync_playwright() as pl:
        b=pl.chromium.launch(executable_path=a.chromium,headless=True,args=['--no-sandbox','--disable-dev-shm-usage'])
        try:
            for w,h in [(1368,912),(1024,768),(390,844)]:print(json.dumps(scenario(b,a.url,w,h,a.baseline),ensure_ascii=False),flush=True)
        finally:b.close()
if __name__=='__main__':main()
